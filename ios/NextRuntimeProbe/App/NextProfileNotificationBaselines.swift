// SPDX-License-Identifier: 0BSD
import Foundation
import Darwin
import SQLite3

/// Seed native counters from restored history BEFORE transports start. Historical
/// unread items keep their read state, but do not become fresh system alerts.
enum NextProfileNotificationBaselines {
    static let reticulumKey = "next.notificationBaselineID.v1"
    static let meshcoreKey = "next.meshcoreNotificationBaselineID.v1"
    static let ledgerKey = "next.notifiedMessageIDs.v1"
    struct Values: Equatable, Sendable { let reticulum: Int; let meshcore: Int }
    enum Failure: Error { case unavailable, invalid }
    private final class Budget: Sendable {
        let deadline = ProcessInfo.processInfo.systemUptime + 15
        var exhausted: Bool { Task<Never, Never>.isCancelled || ProcessInfo.processInfo.systemUptime >= deadline }
    }
    private static let progress: @convention(c) (UnsafeMutableRawPointer?) -> Int32 = { raw in
        guard let raw else { return 1 }
        return Unmanaged<Budget>.fromOpaque(raw).takeUnretainedValue().exhausted ? 1 : 0
    }
    static func read(_ support: URL) throws -> Values {
        _ = try NextProfilePackage.Directory(support)
        let files = try FileManager.default.contentsOfDirectory(at: support, includingPropertiesForKeys: nil)
        guard files.count <= 20_000 else { throw Failure.invalid }
        let budget = Budget()
        var reticulum = 0
        for url in files where (url.lastPathComponent.hasPrefix("messages-") && url.pathExtension == "sqlite3") || url.lastPathComponent == "messages.sqlite3" {
            reticulum = max(reticulum, try scalar(url, "SELECT COALESCE(MAX(id),0) FROM messages", budget: budget))
        }
        let meshcore = support.appendingPathComponent("meshcore/native-alerts.sqlite3")
        let value = FileManager.default.fileExists(atPath: meshcore.path) ? try scalar(meshcore, "SELECT COALESCE(MAX(sequence),0) FROM notices", budget: budget) : 0
        return Values(reticulum: reticulum, meshcore: value)
    }
    static func seed(_ support: URL, defaults: UserDefaults) throws {
        let value = try read(support)
        defaults.set(value.reticulum, forKey: reticulumKey)
        defaults.set(value.meshcore, forKey: meshcoreKey)
        defaults.removeObject(forKey: ledgerKey)
    }
    private static func scalar(_ url: URL, _ query: String, budget: Budget) throws -> Int {
        try Task<Never, Never>.checkCancellation()
        guard !budget.exhausted else { throw Failure.unavailable }
        let parent = try NextProfilePackage.Directory(url.deletingLastPathComponent())
        let descriptor = try parent.file(url.lastPathComponent, create: false)
        defer { Darwin.close(descriptor) }
        var database: OpaquePointer?
        guard sqlite3_open_v2(url.path, &database, SQLITE_OPEN_READONLY | SQLITE_OPEN_FULLMUTEX, nil) == SQLITE_OK,
              let database else { if let database { sqlite3_close_v2(database) }; throw Failure.unavailable }
        defer { sqlite3_close_v2(database) }
        sqlite3_busy_timeout(database, 100)
        sqlite3_progress_handler(database, 1000, progress, Unmanaged.passUnretained(budget).toOpaque())
        defer { sqlite3_progress_handler(database, 0, nil, nil); withExtendedLifetime(budget) {} }
        guard sqlite3_exec(database, "PRAGMA trusted_schema=OFF; PRAGMA query_only=ON;", nil, nil, nil) == SQLITE_OK else { throw Failure.invalid }
        var statement: OpaquePointer?
        guard sqlite3_prepare_v2(database, query, -1, &statement, nil) == SQLITE_OK, let statement else { throw Failure.invalid }
        defer { sqlite3_finalize(statement) }
        guard sqlite3_step(statement) == SQLITE_ROW else { throw Failure.invalid }
        let result = sqlite3_column_int64(statement, 0)
        guard (0...9_000_000_000_000_000).contains(result) else { throw Failure.invalid }
        return Int(result)
    }
}
