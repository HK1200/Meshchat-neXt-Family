// SPDX-License-Identifier: 0BSD
import Foundation
import SQLite3
import XCTest
@testable import NextRuntimeProbe

final class ProfileSQLiteSnapshotTests: XCTestCase {
    private func directory() throws -> URL {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        addTeardownBlock { try FileManager.default.removeItem(at: root) }
        return root
    }
    private func open(_ url: URL) throws -> OpaquePointer {
        var db: OpaquePointer?
        guard sqlite3_open(url.path, &db) == SQLITE_OK, let db else { throw CocoaError(.fileReadCorruptFile) }
        return db
    }
    private func execute(_ db: OpaquePointer, _ sql: String) throws {
        XCTAssertEqual(sqlite3_exec(db, sql, nil, nil, nil), SQLITE_OK)
    }
    private func count(_ url: URL) throws -> Int {
        let db = try open(url)
        defer { sqlite3_close_v2(db) }
        var statement: OpaquePointer?
        XCTAssertEqual(sqlite3_prepare_v2(db, "SELECT count(*) FROM messages", -1, &statement, nil), SQLITE_OK)
        defer { sqlite3_finalize(statement) }
        XCTAssertEqual(sqlite3_step(statement), SQLITE_ROW)
        return Int(sqlite3_column_int64(statement, 0))
    }
    func testCommittedWALMessagesAreIncludedWithoutClosingTheRunningConnection() throws {
        let folder = try directory(), source = folder.appendingPathComponent("source.sqlite3"), target = folder.appendingPathComponent("snapshot.sqlite3")
        let db = try open(source)
        defer { sqlite3_close_v2(db) }
        try execute(db, "PRAGMA journal_mode=WAL; PRAGMA wal_autocheckpoint=0; CREATE TABLE messages(id INTEGER PRIMARY KEY, text TEXT);")
        try execute(db, "INSERT INTO messages(text) VALUES('hello'),('another committed message');")
        XCTAssertTrue(FileManager.default.fileExists(atPath: source.path + "-wal"))
        let proof = try NextSQLiteSnapshot.copy(from: source, to: target)
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path + "-wal"))
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path + "-shm"))
        XCTAssertEqual(try count(target), 2)
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path + "-wal"))
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path + "-shm"))
        XCTAssertTrue(FileManager.default.fileExists(atPath: source.path + "-wal"))
        try execute(db, "INSERT INTO messages(text) VALUES('arrived after the snapshot');")
        XCTAssertEqual(try count(target), 2)
        XCTAssertEqual(try count(source), 3)
        XCTAssertGreaterThan(proof.bytes, 0)
        XCTAssertLessThanOrEqual(proof.pages * proof.pageSize, proof.bytes)
        let mode = try FileManager.default.attributesOfItem(atPath: target.path)[.posixPermissions] as? NSNumber
        XCTAssertEqual((mode?.intValue ?? 0) & 0o777, 0o600)
    }
    func testUncommittedChangesAreExcludedAndOriginalTransactionCanStillCommit() throws {
        let folder = try directory(), source = folder.appendingPathComponent("source.sqlite3"), target = folder.appendingPathComponent("snapshot.sqlite3")
        let db = try open(source)
        defer { sqlite3_close_v2(db) }
        try execute(db, "PRAGMA journal_mode=WAL; CREATE TABLE messages(id INTEGER PRIMARY KEY); INSERT INTO messages VALUES(1); BEGIN; INSERT INTO messages VALUES(2);")
        _ = try NextSQLiteSnapshot.copy(from: source, to: target)
        XCTAssertEqual(try count(target), 1)
        try execute(db, "COMMIT;")
        XCTAssertEqual(try count(source), 2)
    }
    func testExistingDestinationIsNeverTruncated() throws {
        let folder = try directory(), source = folder.appendingPathComponent("source.sqlite3"), target = folder.appendingPathComponent("existing")
        let db = try open(source)
        defer { sqlite3_close_v2(db) }
        try execute(db, "CREATE TABLE messages(id INTEGER);")
        let original = Data("keep this file unchanged".utf8)
        try original.write(to: target)
        XCTAssertThrowsError(try NextSQLiteSnapshot.copy(from: source, to: target)) {
            XCTAssertEqual($0 as? NextSQLiteSnapshot.Failure, .destinationExists)
        }
        XCTAssertEqual(try Data(contentsOf: target), original)
    }
    func testExistingSidecarIsNotTouchedWhenTheDestinationDoesNotExist() throws {
        let folder = try directory(), source = folder.appendingPathComponent("source.sqlite3"), target = folder.appendingPathComponent("snapshot.sqlite3")
        let db = try open(source); defer { sqlite3_close_v2(db) }
        try execute(db, "CREATE TABLE messages(id INTEGER);")
        let sidecar = URL(fileURLWithPath: target.path + "-shm"), original = Data("an existing unrelated file".utf8)
        try original.write(to: sidecar)
        XCTAssertThrowsError(try NextSQLiteSnapshot.copy(from: source, to: target)) {
            XCTAssertEqual($0 as? NextSQLiteSnapshot.Failure, .destinationExists)
        }
        XCTAssertEqual(try Data(contentsOf: sidecar), original)
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path))
        XCTAssertEqual(try count(source), 0)
    }
    func testSymbolicLinkSourceIsRejected() throws {
        let folder = try directory(), original = folder.appendingPathComponent("source.sqlite3"), link = folder.appendingPathComponent("link.sqlite3"), target = folder.appendingPathComponent("snapshot.sqlite3")
        let db = try open(original)
        defer { sqlite3_close_v2(db) }
        try execute(db, "CREATE TABLE messages(id INTEGER);")
        try FileManager.default.createSymbolicLink(at: link, withDestinationURL: original)
        XCTAssertThrowsError(try NextSQLiteSnapshot.copy(from: link, to: target))
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path))
        XCTAssertEqual(try count(original), 0)
    }
    func testBudgetRejectsAnOversizedSnapshotWithoutAffectingTheSource() throws {
        let folder = try directory(), source = folder.appendingPathComponent("source.sqlite3"), target = folder.appendingPathComponent("snapshot.sqlite3")
        let db = try open(source)
        defer { sqlite3_close_v2(db) }
        try execute(db, "CREATE TABLE messages(id INTEGER, body BLOB); INSERT INTO messages VALUES(1,zeroblob(65536));")
        XCTAssertThrowsError(try NextSQLiteSnapshot.copy(from: source, to: target, maximumBytes: 1024)) {
            XCTAssertEqual($0 as? NextSQLiteSnapshot.Failure, .tooLarge)
        }
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path))
        XCTAssertEqual(try count(source), 1)
    }
    func testLockedSourceStopsWithinItsBudgetAndKeepsTheOriginal() throws {
        let folder = try directory(), source = folder.appendingPathComponent("source.sqlite3"), target = folder.appendingPathComponent("snapshot.sqlite3")
        let db = try open(source)
        defer { sqlite3_close_v2(db) }
        try execute(db, "PRAGMA journal_mode=DELETE; CREATE TABLE messages(id INTEGER); INSERT INTO messages VALUES(1); BEGIN EXCLUSIVE;")
        let start = ProcessInfo.processInfo.systemUptime
        XCTAssertThrowsError(try NextSQLiteSnapshot.copy(from: source, to: target, timeout: 0.2))
        XCTAssertLessThan(ProcessInfo.processInfo.systemUptime - start, 2)
        try execute(db, "ROLLBACK;")
        XCTAssertEqual(try count(source), 1)
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path))
    }
}
