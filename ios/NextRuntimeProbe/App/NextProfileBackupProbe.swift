// SPDX-License-Identifier: 0BSD
#if DEBUG
import Darwin
import Foundation

/// Explicit developer-device diagnosis only. No live restore, network transmission,
/// saved password or retained backup. Release packages contain no launch hook.
@MainActor enum NextProfileBackupProbe {
    private static var checked = false
    static func runIfRequested() async {
        guard !checked else { return }
        checked = true
        if ProcessInfo.processInfo.arguments.contains("--check-disposable-restore") {
            guard Bundle.main.bundleIdentifier?.hasPrefix("org.meshchat.next.ios.runtimeprobe.") == true else { return }
            await Task.detached(priority: .userInitiated) {
                let passed: Bool
                do {
                    try NextDisposableRestore.check()
                    passed = true
                } catch { passed = false }
                if let cache = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask).first {
                    try? write(["syntheticEncryptedRestoreAndRollback": passed], in: cache,
                               prefix: "next-disposable-restore-")
                }
            }.value
            return
        }
        let passwordCheck = ProcessInfo.processInfo.arguments.contains("--check-backup-passwords")
        guard (ProcessInfo.processInfo.arguments.contains("--check-private-backup") || passwordCheck),
              Bundle.main.bundleIdentifier?.hasPrefix("org.meshchat.next.ios.runtimeprobe.") == true else { return }
        let preferences = ["tcpHost", "tcpPort", "testAddress", "tcpPeers"].reduce(into: [String: String]()) { values, key in
            if let value = UserDefaults.standard.string(forKey: key) { values[key] = value }
        }
        let version = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "0.0.0"
        await Task.detached(priority: .userInitiated) {
            let trace = NextProfileBackupTrace()
            do {
                let cache = try FileManager.default.url(for: .cachesDirectory, in: .userDomainMask, appropriateFor: nil, create: true)
                if passwordCheck {
                    try passwordChecks(cache)
                    return
                }
                let result: NextProfileBackupTrace.Report
                do {
                    let value = try NextProfileBackupOperations.export(support: NextIdentityRecovery.support(), cache: cache,
                        preferences: preferences, appVersion: version, password: UUID().uuidString + UUID().uuidString,
                        identityDirectory: NextIdentityRecovery.identityDirectoryName, trace: trace)
                    try FileManager.default.removeItem(at: value.folder)
                    result = trace.report()
                } catch { result = trace.report(error) }
                // The report has fixed stages/codes and counts only; no paths,
                // owner content, password, identity bytes or NSError.userInfo.
                try write(result, in: cache, prefix: "next-backup-diagnostic-")
            } catch {
                NSLog("NEXT_BACKUP_DIAGNOSTIC report unavailable")
            }
        }.value
    }
    private struct PasswordResult: Encodable {
        let label: String
        let status: NextProfileBackupTrace.Report
    }
    nonisolated private static func passwordChecks(_ cache: URL) throws {
        let folder = cache.appendingPathComponent("next-encryption-check-" + UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false,
            attributes: [.posixPermissions: 0o700, .protectionKey: FileProtectionType.completeUntilFirstUserAuthentication])
        defer { try? FileManager.default.removeItem(at: folder) }
        let input = folder.appendingPathComponent("synthetic-input")
        try Data((0..<65_537).map { UInt8(truncatingIfNeeded: $0 * 37) }).write(to: input, options: .withoutOverwriting)
        let cases = [("minimumNumeric", "12345678901234567890"), ("minimumASCII", "abcdefghijklmnopqrst"),
                     ("unsupportedNineteen", String(repeating: "x", count: 19)), ("spaces", "a private test password 542"),
                     ("unicode", "twelve-safe-🔐-家族"), ("maximumASCII", String(repeating: "x", count: 256)), ("unsupported257", String(repeating: "x", count: 257))]
        var results: [PasswordResult] = []
        for (label, secret) in cases {
            let trace = NextProfileBackupTrace()
            do {
                try NextEncryptedArchive.encrypt(input, to: folder.appendingPathComponent(label), password: secret, trace: trace)
                trace.update(.ready); results.append(PasswordResult(label: label, status: trace.report()))
            } catch { results.append(PasswordResult(label: label, status: trace.report(error))) }
        }
        try write(results, in: cache, prefix: "next-password-diagnostic-")
    }
    nonisolated private static func write<T: Encodable>(_ value: T, in cache: URL, prefix: String) throws {
        let root = try NextProfilePackage.Directory(cache)
        let fd = try root.file(prefix + UUID().uuidString + ".json", create: true)
        defer { Darwin.close(fd) }
        let bytes = try JSONEncoder().encode(value)
        try bytes.withUnsafeBytes { raw in
            var offset = 0
            while offset < raw.count {
                let count = Darwin.write(fd, raw.baseAddress!.advanced(by: offset), raw.count - offset)
                if count < 0 && errno == EINTR { continue }
                guard count > 0 else { throw NextProfileBackupOperations.Failure.unavailable }
                offset += count
            }
        }
        guard fsync(fd) == 0 else { throw NextProfileBackupOperations.Failure.unavailable }
    }
}
#endif
