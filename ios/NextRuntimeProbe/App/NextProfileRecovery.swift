// SPDX-License-Identifier: 0BSD
import CryptoKit
import Darwin
import Foundation

/// A cold-start transaction. Old profiles are moved aside, never overwritten or
/// deleted. An interrupted, uncommitted swap rolls back before Python starts.
final class NextProfileRecovery {
    enum Failure: Error, Equatable { case invalid, unavailable, pendingExists, changed }
    enum Outcome: Equatable, Sendable { case none, applied, rolledBack }
    enum Checkpoint: Equatable { case originalMoved, replacementMoved, committed }
    struct Pending: Codable, Sendable {
        let format: Int
        let candidate: String
        let previous: String
        let originalIdentity: String?
        let manifest: NextProfilePackage.Manifest
    }
    struct Retained: Identifiable, Sendable {
        let id: String
        let saved: Date
    }
    private struct Journal: Codable {
        var committed: Bool
        let pending: Pending
        let preferences: [String: String]
    }
    private static let lock = NSLock()
    private static let preferenceKeys = ["tcpHost", "tcpPort", "testAddress", "tcpPeers"]
    private let support: URL
    private let root: URL
    private let defaults: UserDefaults
    private let identityDirectory: String

    init(support: URL, defaults: UserDefaults = .standard, identityDirectory: String = "reticulum") throws {
        guard ["reticulum", "reticulum-simulator"].contains(identityDirectory) else { throw Failure.invalid }
        self.identityDirectory = identityDirectory
        self.support = support; self.defaults = defaults
        root = support.deletingLastPathComponent().appendingPathComponent("neXt Profile Recovery", isDirectory: true)
        if mkdir(root.path, 0o700) != 0 && errno != EEXIST { throw Failure.unavailable }
        let folder = try NextProfilePackage.Directory(root)
        var info = stat()
        guard fstat(folder.descriptor, &info) == 0, info.st_uid == getuid(), info.st_mode & 0o077 == 0 else { throw Failure.unavailable }
        try FileManager.default.setAttributes([.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication], ofItemAtPath: root.path)
    }
    func pending() throws -> Pending? {
        Self.lock.lock(); defer { Self.lock.unlock() }
        return try loadPending()
    }
    /// candidate is an already-unpacked private directory, not an external file.
    /// It is moved into the recovery area only after all its digests verify.
    func stage(_ candidate: URL, manifest: NextProfilePackage.Manifest) throws {
        Self.lock.lock(); defer { Self.lock.unlock() }
        guard try read("pending.json") == nil, try read("journal.json") == nil else { throw Failure.pendingExists }
        try NextProfilePackage.validate(manifest)
        try verify(candidate, manifest: manifest)
        guard try identity(candidate, local: false) != nil else { throw Failure.invalid }
        let next = Pending(format: 1, candidate: "candidate-" + UUID().uuidString,
                           previous: "previous-" + UUID().uuidString,
                           originalIdentity: try identity(support), manifest: manifest)
        try move(candidate, to: root.appendingPathComponent(next.candidate))
        try write("pending.json", JSONEncoder().encode(next))
    }
    /// Only complete previous setups with their native-preference sidecar are
    /// offered. Unknown files and interrupted imports remain untouched.
    func retained() throws -> [Retained] {
        Self.lock.lock(); defer { Self.lock.unlock() }
        let directory = try NextProfilePackage.Directory(root)
        _ = directory
        var result: [Retained] = []
        for name in try FileManager.default.contentsOfDirectory(atPath: root.path) {
            guard validRetainedName(name) else { continue }
            let profile = root.appendingPathComponent(name)
            _ = try NextProfilePackage.Directory(profile)
            guard try identity(profile) != nil, try read(name + ".preferences.json") != nil else { continue }
            let values = try profile.resourceValues(forKeys: [.contentModificationDateKey])
            result.append(Retained(id: name, saved: values.contentModificationDate ?? .distantPast))
        }
        return result.sorted { $0.saved > $1.saved }
    }
    /// Make a fresh verified candidate. The retained original itself is never
    /// moved, overwritten or used as the live database.
    func prepareRetained(_ identifier: String, cache: URL, appVersion: String) throws -> NextProfileBackupOperations.Import {
        Self.lock.lock(); defer { Self.lock.unlock() }
        guard validRetainedName(identifier), let raw = try read(identifier + ".preferences.json") else { throw Failure.invalid }
        let preferences = try JSONDecoder().decode([String: String].self, from: raw)
        let source = root.appendingPathComponent(identifier)
        guard try identity(source) != nil else { throw Failure.invalid }
        let cacheDirectory = try NextProfilePackage.Directory(cache)
        let name = "next-retained-" + UUID().uuidString
        guard mkdirat(cacheDirectory.descriptor, name, 0o700) == 0 else { throw Failure.unavailable }
        let folder = cache.appendingPathComponent(name), profile = folder.appendingPathComponent("profile")
        var complete = false
        defer { if !complete { try? FileManager.default.removeItem(at: folder) } }
        try FileManager.default.setAttributes([.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication], ofItemAtPath: folder.path)
        try NextProfileSnapshot.create(from: source, to: profile)
        if identityDirectory != "reticulum" {
            try move(profile.appendingPathComponent(identityDirectory), to: profile.appendingPathComponent("reticulum"))
        }
        let manifest = try NextProfilePackage.describe(profile, preferences: preferences, appVersion: appVersion)
        guard try identity(profile, local: false) != nil else { throw Failure.invalid }
        try Task<Never, Never>.checkCancellation()
        complete = true
        return NextProfileBackupOperations.Import(folder: folder, profile: profile, manifest: manifest)
    }
    private func validRetainedName(_ value: String) -> Bool {
        value.hasPrefix("previous-") && UUID(uuidString: String(value.dropFirst(9))) != nil
    }

    /// Cancellation preserves the imported candidate as a retained copy.
    func cancel() throws {
        Self.lock.lock(); defer { Self.lock.unlock() }
        guard try read("journal.json") == nil else { throw Failure.unavailable }
        try remove("pending.json")
    }
    /// The callback permits deterministic interruption tests. Production callers
    /// use the default. Errors leave the durable journal for the next cold start.
    func applyPending(checkpoint: (Checkpoint) throws -> Void = { _ in }) throws -> Outcome {
        Self.lock.lock(); defer { Self.lock.unlock() }
        if let raw = try read("journal.json") {
            let journal = try JSONDecoder().decode(Journal.self, from: raw)
            try validate(journal.pending)
            if journal.committed {
                try verify(support, manifest: installed(journal.pending.manifest))
                try applyPreferences(journal.pending.manifest.preferences)
                try clearMetadata()
                return .applied
            }
            let previous = root.appendingPathComponent(journal.pending.previous)
            if exists(previous) {
                guard try identity(previous) == journal.pending.originalIdentity else { throw Failure.invalid }
                if exists(support) { try move(support, to: root.appendingPathComponent("interrupted-" + UUID().uuidString)) }
                try move(previous, to: support)
                try applyPreferences(journal.preferences)
            } else {
                guard exists(support), try identity(support) == journal.pending.originalIdentity else { throw Failure.unavailable }
            }
            try clearMetadata()
            return .rolledBack
        }
        guard let pending = try loadPending() else { return .none }
        let candidate = root.appendingPathComponent(pending.candidate)
        try verify(candidate, manifest: pending.manifest)
        guard try identity(support) == pending.originalIdentity else { throw Failure.changed }
        let previous = root.appendingPathComponent(pending.previous)
        guard !exists(previous) else { throw Failure.invalid }
        let preferences = try currentPreferences()
        var journal = Journal(committed: false, pending: pending, preferences: preferences)
        // The preference sidecar stays beside the retained original profile.
        try write(pending.previous + ".preferences.json", JSONEncoder().encode(preferences))
        try write("journal.json", JSONEncoder().encode(journal))
        try move(support, to: previous)
        try checkpoint(.originalMoved)
        try move(candidate, to: support)
        if identityDirectory != "reticulum" {
            try move(support.appendingPathComponent("reticulum"), to: support.appendingPathComponent(identityDirectory))
        }
        try checkpoint(.replacementMoved)
        try applyPreferences(pending.manifest.preferences)
        journal.committed = true
        try write("journal.json", JSONEncoder().encode(journal))
        try checkpoint(.committed)
        try clearMetadata()
        return .applied
    }
    private func applyPreferences(_ preferences: [String: String]) throws {
        try NextProfileNotificationBaselines.seed(support, defaults: defaults)
        for key in Self.preferenceKeys {
            if let value = preferences[key] { defaults.set(value, forKey: key) }
            else { defaults.removeObject(forKey: key) }
        }
        // An old backup must never silently reactivate location recipients.
        // This is the existing NextLocationGrants native consent key.
        defaults.set([String](), forKey: "next.location.authorized-revisions.v1")
        defaults.synchronize()
    }
    private func currentPreferences() throws -> [String: String] {
        var result: [String: String] = [:]
        for key in Self.preferenceKeys {
            if let value = defaults.object(forKey: key) {
                guard let text = value as? String else { throw Failure.invalid }
                result[key] = text
            }
        }
        return result
    }
    private func loadPending() throws -> Pending? {
        guard let raw = try read("pending.json") else { return nil }
        let pending = try JSONDecoder().decode(Pending.self, from: raw)
        try validate(pending)
        return pending
    }
    private func validate(_ pending: Pending) throws {
        guard pending.format == 1,
              pending.candidate.hasPrefix("candidate-"), UUID(uuidString: String(pending.candidate.dropFirst(10))) != nil,
              pending.previous.hasPrefix("previous-"), UUID(uuidString: String(pending.previous.dropFirst(9))) != nil,
              pending.originalIdentity == nil || pending.originalIdentity?.range(of: "^[a-f0-9]{64}$", options: .regularExpression) != nil else { throw Failure.invalid }
        try NextProfilePackage.validate(pending.manifest)
    }
    private func verify(_ url: URL, manifest: NextProfilePackage.Manifest) throws {
        let actual = try NextProfilePackage.describe(url, preferences: manifest.preferences, appVersion: manifest.appVersion)
        guard actual.files == manifest.files.sorted(by: { $0.path < $1.path }), actual.directories == manifest.directories.sorted() else { throw Failure.changed }
    }
    private func installed(_ manifest: NextProfilePackage.Manifest) -> NextProfilePackage.Manifest {
        guard identityDirectory != "reticulum" else { return manifest }
        func path(_ value: String) -> String {
            if value == "reticulum" { return identityDirectory }
            return value.hasPrefix("reticulum/") ? identityDirectory + String(value.dropFirst(9)) : value
        }
        return NextProfilePackage.Manifest(format: manifest.format, application: manifest.application,
            appVersion: manifest.appVersion, created: manifest.created, preferences: manifest.preferences,
            directories: manifest.directories.map(path).sorted(),
            files: manifest.files.map { NextProfilePackage.Entry(path: path($0.path), bytes: $0.bytes, sha256: $0.sha256) }.sorted { $0.path < $1.path })
    }
    private func identity(_ url: URL, local: Bool = true) throws -> String? {
        let folder = try NextProfilePackage.Directory(url)
        let directory = openat(folder.descriptor, local ? identityDirectory : "reticulum", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC)
        if directory < 0 { if errno == ENOENT { return nil }; throw Failure.invalid }
        defer { Darwin.close(directory) }
        let file = openat(directory, "identity", O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC)
        if file < 0 { if errno == ENOENT { return nil }; throw Failure.invalid }
        defer { Darwin.close(file) }
        var info = stat(), bytes = [UInt8](repeating: 0, count: 65)
        guard fstat(file, &info) == 0, (info.st_mode & mode_t(S_IFMT)) == mode_t(S_IFREG), info.st_size == 64 else { throw Failure.invalid }
        let count = bytes.withUnsafeMutableBytes { Darwin.read(file, $0.baseAddress, $0.count) }
        guard count == 64 else { throw Failure.invalid }
        return SHA256.hash(data: Data(bytes.prefix(64))).map { String(format: "%02x", $0) }.joined()
    }
    private func read(_ name: String) throws -> Data? {
        let folder = try NextProfilePackage.Directory(root)
        let file = openat(folder.descriptor, name, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC)
        if file < 0 { if errno == ENOENT { return nil }; throw Failure.unavailable }
        defer { Darwin.close(file) }
        var info = stat()
        guard fstat(file, &info) == 0, (info.st_mode & mode_t(S_IFMT)) == mode_t(S_IFREG), info.st_size >= 0, info.st_size <= 8 * 1024 * 1024 else { throw Failure.invalid }
        var result = Data(), buffer = [UInt8](repeating: 0, count: 65_536)
        while true {
            let count = buffer.withUnsafeMutableBytes { Darwin.read(file, $0.baseAddress, $0.count) }
            if count < 0 && errno == EINTR { continue }
            guard count >= 0 else { throw Failure.unavailable }
            if count == 0 { return result }
            guard count <= 8 * 1024 * 1024 - result.count else { throw Failure.invalid }
            result.append(contentsOf: buffer.prefix(count))
        }
    }
    private func write(_ name: String, _ data: Data) throws {
        let folder = try NextProfilePackage.Directory(root), temporary = ".write-" + UUID().uuidString
        let file = openat(folder.descriptor, temporary, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0o600)
        guard file >= 0 else { throw Failure.unavailable }
        defer { Darwin.close(file); unlinkat(folder.descriptor, temporary, 0) }
        let handle = FileHandle(fileDescriptor: file, closeOnDealloc: false)
        try handle.write(contentsOf: data)
        guard fsync(file) == 0, renameat(folder.descriptor, temporary, folder.descriptor, name) == 0,
              fsync(folder.descriptor) == 0 else { throw Failure.unavailable }
    }
    private func remove(_ name: String) throws {
        let folder = try NextProfilePackage.Directory(root)
        if unlinkat(folder.descriptor, name, 0) != 0 && errno != ENOENT { throw Failure.unavailable }
        guard fsync(folder.descriptor) == 0 else { throw Failure.unavailable }
    }
    private func clearMetadata() throws { try remove("pending.json"); try remove("journal.json") }
    private func exists(_ url: URL) -> Bool { var info = stat(); return lstat(url.path, &info) == 0 }
    private func move(_ from: URL, to: URL) throws {
        guard !exists(to), rename(from.path, to.path) == 0 else { throw Failure.unavailable }
        for parent in Set([from.deletingLastPathComponent(), to.deletingLastPathComponent()]) {
            let folder = try NextProfilePackage.Directory(parent)
            guard fsync(folder.descriptor) == 0 else { throw Failure.unavailable }
        }
    }
}
