// SPDX-License-Identifier: 0BSD
#if DEBUG
import Darwin
import Foundation

/// Explicit developer-device diagnosis only. No restore, network transmission,
/// saved password or retained backup. Release packages contain no launch hook.
@MainActor enum NextProfileBackupProbe {
    private static var checked = false
    static func runIfRequested() async {
        guard !checked else { return }
        checked = true
        guard ProcessInfo.processInfo.arguments.contains("--check-private-backup"),
              Bundle.main.bundleIdentifier?.hasPrefix("org.meshchat.next.ios.runtimeprobe.") == true else { return }
        let preferences = ["tcpHost", "tcpPort", "testAddress", "tcpPeers"].reduce(into: [String: String]()) { values, key in
            if let value = UserDefaults.standard.string(forKey: key) { values[key] = value }
        }
        let version = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "0.0.0"
        await Task.detached(priority: .userInitiated) {
            let trace = NextProfileBackupTrace()
            do {
                let cache = try FileManager.default.url(for: .cachesDirectory, in: .userDomainMask, appropriateFor: nil, create: true)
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
                let root = try NextProfilePackage.Directory(cache)
                let name = "next-backup-diagnostic-" + UUID().uuidString + ".json"
                let fd = try root.file(name, create: true)
                defer { Darwin.close(fd) }
                let bytes = try JSONEncoder().encode(result)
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
            } catch {
                NSLog("NEXT_BACKUP_DIAGNOSTIC report unavailable")
            }
        }.value
    }
}
#endif
