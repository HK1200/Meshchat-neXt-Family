// SPDX-License-Identifier: 0BSD
#if DEBUG
import Foundation
import SQLite3

/// Exercises the same encrypted import and cold-start transaction on a tablet
/// and in XCTest. Neither the destination nor input can be supplied by a caller.
enum NextDisposableRestore {
    private enum Failure: Error { case fixture, interrupted, rollback, restore, cleanup }

    static func check() throws {
        let files = FileManager.default
        let id = UUID().uuidString
        let root = files.temporaryDirectory.appendingPathComponent("next-restore-check-" + id)
        try files.createDirectory(at: root, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700])
        defer { if files.fileExists(atPath: root.path) { try? files.removeItem(at: root) } }
        let suite = "org.meshchat.next.restore-check." + id
        guard let defaults = UserDefaults(suiteName: suite) else { throw Failure.fixture }
        defer { defaults.removePersistentDomain(forName: suite) }

        let support = root.appendingPathComponent("Library/Application Support")
        let source = root.appendingPathComponent("Source")
        let cache = root.appendingPathComponent("Cache")
        for directory in [support, source] {
            try files.createDirectory(at: directory.appendingPathComponent("reticulum"), withIntermediateDirectories: true)
        }
        try files.createDirectory(at: cache, withIntermediateDirectories: false)
        let key = "reticulum/identity"
        let original = Data(repeating: 0x31, count: 64)
        let replacement = Data(repeating: 0x42, count: 64)
        let attachment = Data(repeating: 0x27, count: 70_111)
        try original.write(to: support.appendingPathComponent(key))
        try replacement.write(to: source.appendingPathComponent(key))
        try attachment.write(to: source.appendingPathComponent("received-file.bin"))
        defaults.set("previous.invalid", forKey: "tcpHost")
        defaults.set("untouched", forKey: "unrelated")
        let password = UUID().uuidString + UUID().uuidString
        let version = "0.1.0"
        let archive = try exportWithHistory(source, cache: cache, password: password, version: version)
        func store() throws -> NextProfileRecovery {
            try NextProfileRecovery(support: support, defaults: defaults)
        }
        func stage() throws {
            let imported = try NextProfileBackupOperations.import(archive: archive, cache: cache,
                                                                 password: password, maximumAppVersion: version)
            try store().stage(imported.profile, manifest: imported.manifest)
        }

        try stage()
        do {
            _ = try store().applyPending { if $0 == .replacementMoved { throw Failure.interrupted } }
            throw Failure.rollback
        } catch Failure.interrupted {}
        guard try store().applyPending() == .rolledBack,
              try Data(contentsOf: support.appendingPathComponent(key)) == original,
              defaults.string(forKey: "tcpHost") == "previous.invalid" else { throw Failure.rollback }

        let grants = "next.location.authorized-revisions.v1"
        defaults.set(["old-revision"], forKey: grants)
        try stage()
        guard let pending = try store().pending(),
              try store().applyPending() == .applied, try store().applyPending() == .none,
              try Data(contentsOf: support.appendingPathComponent(key)) == replacement,
              try Data(contentsOf: support.appendingPathComponent("received-file.bin")) == attachment,
              try store().retained().contains(where: { $0.id == pending.previous }),
              defaults.string(forKey: "tcpHost") == "restored.invalid",
              defaults.string(forKey: "unrelated") == "untouched",
              defaults.stringArray(forKey: grants) == [],
              defaults.integer(forKey: NextProfileNotificationBaselines.reticulumKey) == 7
        else { throw Failure.restore }
        try files.removeItem(at: root)
        guard !files.fileExists(atPath: root.path) else { throw Failure.cleanup }
    }

    private static func exportWithHistory(_ source: URL, cache: URL, password: String, version: String) throws -> URL {
        var handle: OpaquePointer?
        let path = source.appendingPathComponent("messages.sqlite3").path
        let status = sqlite3_open(path, &handle)
        defer { sqlite3_close_v2(handle) }
        let sql = "PRAGMA journal_mode=WAL; CREATE TABLE messages(id INTEGER); INSERT INTO messages VALUES(1),(7);"
        guard status == SQLITE_OK, let handle, sqlite3_exec(handle, sql, nil, nil, nil) == SQLITE_OK else {
            throw Failure.fixture
        }
        return try NextProfileBackupOperations.export(support: source, cache: cache,
            preferences: ["tcpHost": "restored.invalid"], appVersion: version, password: password).archive
    }
}
#endif
