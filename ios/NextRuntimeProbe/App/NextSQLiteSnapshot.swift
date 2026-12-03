// SPDX-License-Identifier: 0BSD
import Darwin
import Foundation
import SQLite3

/// Produce a committed SQLite snapshot while the running app keeps its WAL open.
/// Called from a worker task; it never checkpoints or replaces the source file.
enum NextSQLiteSnapshot {
    struct Result: Equatable, Sendable {
        let pages: Int64
        let pageSize: Int64
        let bytes: Int64
    }
    enum Failure: Error, Equatable {
        case unavailable, invalidDatabase, destinationExists, tooLarge, busy
    }
    private final class Budget: Sendable {
        let deadline: TimeInterval
        init(seconds: TimeInterval) { deadline = ProcessInfo.processInfo.systemUptime + seconds }
        var exhausted: Bool {
            Task<Never, Never>.isCancelled || ProcessInfo.processInfo.systemUptime >= deadline
        }
    }
    private static let progress: @convention(c) (UnsafeMutableRawPointer?) -> Int32 = { raw in
        guard let raw else { return 1 }
        return Unmanaged<Budget>.fromOpaque(raw).takeUnretainedValue().exhausted ? 1 : 0
    }
    private static func integer(_ db: OpaquePointer, _ sql: String) throws -> Int64 {
        var statement: OpaquePointer?
        let code = sqlite3_prepare_v2(db, sql, -1, &statement, nil)
        guard code == SQLITE_OK, let statement else { throw failure(code) }
        defer { sqlite3_finalize(statement) }
        let step = sqlite3_step(statement)
        guard step == SQLITE_ROW else { throw failure(step) }
        return sqlite3_column_int64(statement, 0)
    }
    private static func failure(_ code: Int32) -> Failure {
        if code == SQLITE_BUSY || code == SQLITE_LOCKED || code == SQLITE_INTERRUPT { return .busy }
        return .invalidDatabase
    }
    private static func standalone(_ db: OpaquePointer) throws {
        var statement: OpaquePointer?
        guard sqlite3_prepare_v2(db, "PRAGMA journal_mode=DELETE", -1, &statement, nil) == SQLITE_OK,
              let statement else { throw Failure.invalidDatabase }
        defer { sqlite3_finalize(statement) }
        guard sqlite3_step(statement) == SQLITE_ROW, let text = sqlite3_column_text(statement, 0),
              String(cString: text) == "delete", sqlite3_step(statement) == SQLITE_DONE else { throw Failure.invalidDatabase }
    }
    private static func quickCheck(_ db: OpaquePointer) throws {
        var statement: OpaquePointer?
        guard sqlite3_prepare_v2(db, "PRAGMA quick_check", -1, &statement, nil) == SQLITE_OK,
              let statement else { throw Failure.invalidDatabase }
        defer { sqlite3_finalize(statement) }
        guard sqlite3_step(statement) == SQLITE_ROW, let text = sqlite3_column_text(statement, 0),
              String(cString: text) == "ok", sqlite3_step(statement) == SQLITE_DONE else {
            try Task<Never, Never>.checkCancellation()
            throw Failure.invalidDatabase
        }
    }
    static func copy(from source: URL, to destination: URL,
                     maximumBytes: Int64 = 2 * 1024 * 1024 * 1024,
                     timeout: TimeInterval = 30) throws -> Result {
        try Task<Never, Never>.checkCancellation()
        guard maximumBytes > 0, timeout > 0 else { throw Failure.tooLarge }
        let sourceFD = Darwin.open(source.path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC)
        guard sourceFD >= 0 else { throw Failure.unavailable }
        defer { Darwin.close(sourceFD) }
        var sourceInfo = stat()
        guard fstat(sourceFD, &sourceInfo) == 0,
              (sourceInfo.st_mode & mode_t(S_IFMT)) == mode_t(S_IFREG) else { throw Failure.unavailable }
        var reader: OpaquePointer?
        let opened = sqlite3_open_v2(source.path, &reader, SQLITE_OPEN_READONLY | SQLITE_OPEN_FULLMUTEX, nil)
        guard opened == SQLITE_OK, let reader else {
            if let reader { sqlite3_close_v2(reader) }
            throw failure(opened)
        }
        defer { sqlite3_close_v2(reader) }
        let budget = Budget(seconds: timeout)
        defer { withExtendedLifetime(budget) {} }
        let context = Unmanaged.passUnretained(budget).toOpaque()
        sqlite3_busy_timeout(reader, 100)
        sqlite3_progress_handler(reader, 1000, progress, context)
        defer { sqlite3_progress_handler(reader, 0, nil, nil) }
        // New SQLite connections leave extension loading disabled.
        guard sqlite3_exec(reader, "PRAGMA trusted_schema=OFF; PRAGMA query_only=ON;", nil, nil, nil) == SQLITE_OK else {
            throw Failure.invalidDatabase
        }
        var currentInfo = stat()
        guard lstat(source.path, &currentInfo) == 0,
              currentInfo.st_dev == sourceInfo.st_dev, currentInfo.st_ino == sourceInfo.st_ino,
              (currentInfo.st_mode & mode_t(S_IFMT)) == mode_t(S_IFREG) else { throw Failure.unavailable }
        let pages = try integer(reader, "PRAGMA page_count")
        let pageSize = try integer(reader, "PRAGMA page_size")
        guard pages > 0, pageSize > 0, pages <= maximumBytes / pageSize else { throw Failure.tooLarge }
        for suffix in ["-wal", "-shm", "-journal"] {
            var existing = stat()
            if lstat(destination.path + suffix, &existing) == 0 { throw Failure.destinationExists }
            guard errno == ENOENT else { throw Failure.unavailable }
        }
        let outputFD = Darwin.open(destination.path, O_RDWR | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0o600)
        guard outputFD >= 0 else {
            if errno == EEXIST { throw Failure.destinationExists }
            throw Failure.unavailable
        }
        var completed = false
        defer {
            Darwin.close(outputFD)
            if !completed { try? FileManager.default.removeItem(at: destination) }
        }
        try FileManager.default.setAttributes(
            [.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication], ofItemAtPath: destination.path)
        var writer: OpaquePointer?
        let created = sqlite3_open_v2(destination.path, &writer, SQLITE_OPEN_READWRITE | SQLITE_OPEN_FULLMUTEX, nil)
        guard created == SQLITE_OK, let writer else {
            if let writer { sqlite3_close_v2(writer) }
            throw failure(created)
        }
        var writerOpen = true
        defer { if writerOpen { sqlite3_close_v2(writer) } }
        sqlite3_busy_timeout(writer, 100)
        sqlite3_progress_handler(writer, 1000, progress, context)
        defer { if writerOpen { sqlite3_progress_handler(writer, 0, nil, nil) } }
        guard let backup = sqlite3_backup_init(writer, "main", reader, "main") else {
            throw Failure.invalidDatabase
        }
        var backupOpen = true
        defer { if backupOpen { sqlite3_backup_finish(backup) } }
        while true {
            try Task<Never, Never>.checkCancellation()
            guard !budget.exhausted else { throw Failure.busy }
            let step = sqlite3_backup_step(backup, 128)
            let actualPages = Int64(sqlite3_backup_pagecount(backup))
            guard actualPages <= maximumBytes / pageSize else { throw Failure.tooLarge }
            if step == SQLITE_DONE { break }
            if step == SQLITE_OK { continue }
            guard step == SQLITE_BUSY || step == SQLITE_LOCKED else { throw failure(step) }
            Thread.sleep(forTimeInterval: 0.01)
        }
        let finished = sqlite3_backup_finish(backup)
        backupOpen = false
        guard finished == SQLITE_OK else { throw failure(finished) }
        try standalone(writer)
        try quickCheck(writer)
        let resultPages = try integer(writer, "PRAGMA page_count")
        sqlite3_progress_handler(writer, 0, nil, nil)
        guard sqlite3_close(writer) == SQLITE_OK else { throw Failure.invalidDatabase }
        writerOpen = false
        // Apple's VFS can retain an empty -shm after changing journal mode.
        // All SQLite handles/statements are now closed. These names were absent
        // before our O_EXCL destination was created, so remove only our copies.
        for suffix in ["-wal", "-shm", "-journal"] {
            let path = destination.path + suffix
            var info = stat()
            if lstat(path, &info) == 0 {
                guard (info.st_mode & mode_t(S_IFMT)) == mode_t(S_IFREG),
                      info.st_uid == getuid(), unlink(path) == 0 else { throw Failure.unavailable }
            } else if errno != ENOENT { throw Failure.unavailable }
        }
        var outputInfo = stat()
        guard fstat(outputFD, &outputInfo) == 0, outputInfo.st_size > 0,
              outputInfo.st_size <= maximumBytes, fsync(outputFD) == 0 else { throw Failure.unavailable }
        try Task<Never, Never>.checkCancellation()
        let result = Result(pages: resultPages, pageSize: pageSize, bytes: Int64(outputInfo.st_size))
        completed = true
        return result
    }
}
