// SPDX-License-Identifier: 0BSD
import Foundation
import SQLite3
import XCTest
@testable import NextRuntimeProbe

final class ProfileSnapshotTests: XCTestCase {
    private func fixture() throws -> (URL, URL, OpaquePointer) {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        let source = root.appendingPathComponent("live-profile")
        try FileManager.default.createDirectory(at: source, withIntermediateDirectories: true)
        try Data("saved preferences".utf8).write(to: source.appendingPathComponent("next-web-preferences.json"))
        var pointer: OpaquePointer?
        guard sqlite3_open(source.appendingPathComponent("messages.sqlite3").path, &pointer) == SQLITE_OK,
              let pointer else { throw CocoaError(.fileReadCorruptFile) }
        XCTAssertEqual(sqlite3_exec(pointer, "PRAGMA journal_mode=WAL; PRAGMA wal_autocheckpoint=0; CREATE TABLE messages(id INTEGER PRIMARY KEY); INSERT INTO messages VALUES(1),(2);", nil, nil, nil), SQLITE_OK)
        addTeardownBlock { try FileManager.default.removeItem(at: root) }
        return (root, source, pointer)
    }
    private func count(_ path: URL) throws -> Int {
        var db: OpaquePointer?, statement: OpaquePointer?
        guard sqlite3_open_v2(path.path, &db, SQLITE_OPEN_READONLY, nil) == SQLITE_OK, let db else { throw CocoaError(.fileReadCorruptFile) }
        defer { sqlite3_close_v2(db) }
        guard sqlite3_prepare_v2(db, "SELECT count(*) FROM messages", -1, &statement, nil) == SQLITE_OK, let statement else { throw CocoaError(.fileReadCorruptFile) }
        defer { sqlite3_finalize(statement) }
        XCTAssertEqual(sqlite3_step(statement), SQLITE_ROW)
        return Int(sqlite3_column_int64(statement, 0))
    }
    func testCommittedWALSnapshotDoesNotCloseOrCheckpointTheOriginalConnection() throws {
        let (root, source, db) = try fixture(); defer { sqlite3_close_v2(db) }
        let staged = root.appendingPathComponent("staged")
        XCTAssertTrue(FileManager.default.fileExists(atPath: source.appendingPathComponent("messages.sqlite3-wal").path))
        try NextProfileSnapshot.create(from: source, to: staged)
        XCTAssertEqual(try count(staged.appendingPathComponent("messages.sqlite3")), 2)
        XCTAssertEqual(sqlite3_exec(db, "INSERT INTO messages VALUES(3);", nil, nil, nil), SQLITE_OK)
        XCTAssertEqual(try count(source.appendingPathComponent("messages.sqlite3")), 3)
        XCTAssertEqual(try count(staged.appendingPathComponent("messages.sqlite3")), 2)
    }
    func testDatabaseSidecarsAreNotCopiedButUnrelatedWalNamedFilesAreKept() throws {
        let (root, source, db) = try fixture(); defer { sqlite3_close_v2(db) }
        let staged = root.appendingPathComponent("staged")
        try Data("this is a real user file".utf8).write(to: source.appendingPathComponent("notes-wal"))
        try NextProfileSnapshot.create(from: source, to: staged)
        XCTAssertFalse(FileManager.default.fileExists(atPath: staged.appendingPathComponent("messages.sqlite3-wal").path))
        XCTAssertFalse(FileManager.default.fileExists(atPath: staged.appendingPathComponent("messages.sqlite3-shm").path))
        XCTAssertEqual(try String(contentsOf: staged.appendingPathComponent("notes-wal"), encoding: .utf8), "this is a real user file")
    }
    func testRuntimeCapabilitiesAndDiagnosticCapturesAreExcludedWithoutLosingPreferences() throws {
        // Case variants cannot coexist on a normal iOS filesystem. Exercise
        // both using separate live databases instead of aliasing one file.
        for uppercase in [false, true] {
            let (root, source, db) = try fixture(); defer { sqlite3_close_v2(db) }
            let staged = root.appendingPathComponent("staged")
            let excluded = ["next-runtime-info.json", "next-interface-state.json", "identity-restore.pending", "next-12345678-1234-1234-1234-123456789012.json", ".next-call-alert-installation-v1"]
                .map { uppercase ? $0.uppercased() : $0 }
            for name in excluded { try Data("ephemeral runtime fixture".utf8).write(to: source.appendingPathComponent(name)) }
            try NextProfileSnapshot.create(from: source, to: staged)
            for name in excluded {
                XCTAssertFalse(FileManager.default.fileExists(atPath: staged.appendingPathComponent(name).path))
                XCTAssertTrue(FileManager.default.fileExists(atPath: source.appendingPathComponent(name).path))
            }
            XCTAssertEqual(try Data(contentsOf: staged.appendingPathComponent("next-web-preferences.json")), Data("saved preferences".utf8))
        }
    }
    func testSourceSymbolicLinkIsRejectedAndNoPartialSnapshotRemains() throws {
        let (root, source, db) = try fixture(); defer { sqlite3_close_v2(db) }
        let staged = root.appendingPathComponent("staged"), outside = root.appendingPathComponent("outside")
        try Data("outside file".utf8).write(to: outside)
        try FileManager.default.createSymbolicLink(at: source.appendingPathComponent("link"), withDestinationURL: outside)
        XCTAssertThrowsError(try NextProfileSnapshot.create(from: source, to: staged))
        XCTAssertFalse(FileManager.default.fileExists(atPath: staged.path))
        XCTAssertEqual(try String(contentsOf: outside, encoding: .utf8), "outside file")
    }
    func testSizeBudgetLeavesLiveDatabaseAndFilesIntact() throws {
        let (root, source, db) = try fixture(); defer { sqlite3_close_v2(db) }
        let staged = root.appendingPathComponent("staged"), large = source.appendingPathComponent("large-file")
        let bytes = Data(repeating: 0x5a, count: 8192); try bytes.write(to: large)
        XCTAssertThrowsError(try NextProfileSnapshot.create(from: source, to: staged, maximumBytes: 1024))
        XCTAssertFalse(FileManager.default.fileExists(atPath: staged.path))
        XCTAssertEqual(try Data(contentsOf: large), bytes)
        XCTAssertEqual(try count(source.appendingPathComponent("messages.sqlite3")), 2)
    }
    func testExistingSnapshotIsNeverRemovedOrChanged() throws {
        let (root, source, db) = try fixture(); defer { sqlite3_close_v2(db) }
        let staged = root.appendingPathComponent("staged")
        try FileManager.default.createDirectory(at: staged, withIntermediateDirectories: false)
        try Data("older snapshot".utf8).write(to: staged.appendingPathComponent("keep"))
        XCTAssertThrowsError(try NextProfileSnapshot.create(from: source, to: staged))
        XCTAssertEqual(try String(contentsOf: staged.appendingPathComponent("keep"), encoding: .utf8), "older snapshot")
    }
    func testSymbolicLinkRootIsRejected() throws {
        let (root, source, db) = try fixture(); defer { sqlite3_close_v2(db) }
        let link = root.appendingPathComponent("root-link"), staged = root.appendingPathComponent("staged")
        try FileManager.default.createSymbolicLink(at: link, withDestinationURL: source)
        XCTAssertThrowsError(try NextProfileSnapshot.create(from: link, to: staged))
        XCTAssertFalse(FileManager.default.fileExists(atPath: staged.path))
    }
    func testSnapshotEncryptedPackageAndRestoreCandidatePreserveCommittedHistory() throws {
        let (root, source, db) = try fixture(); defer { sqlite3_close_v2(db) }
        let staged = root.appendingPathComponent("staged"), payload = root.appendingPathComponent("payload"), encrypted = root.appendingPathComponent("encrypted"), decoded = root.appendingPathComponent("decoded"), restored = root.appendingPathComponent("restored")
        let prefs = ["tcpHost": "rmap.world", "tcpPort": "4343"]
        try NextProfileSnapshot.create(from: source, to: staged)
        let manifest = try NextProfilePackage.describe(staged, preferences: prefs, appVersion: "0.1.34")
        try NextProfilePackage.pack(manifest, from: staged, to: payload)
        try NextEncryptedArchive.encrypt(payload, to: encrypted, password: "snapshot private test password")
        try NextEncryptedArchive.decrypt(encrypted, to: decoded, password: "snapshot private test password")
        XCTAssertEqual(try NextProfilePackage.unpack(decoded, to: restored), manifest)
        XCTAssertEqual(try count(restored.appendingPathComponent("messages.sqlite3")), 2)
        XCTAssertEqual(try Data(contentsOf: restored.appendingPathComponent("next-web-preferences.json")), Data("saved preferences".utf8))
        XCTAssertEqual(sqlite3_exec(db, "INSERT INTO messages VALUES(3);", nil, nil, nil), SQLITE_OK)
        XCTAssertEqual(try count(source.appendingPathComponent("messages.sqlite3")), 3)
        XCTAssertEqual(try count(restored.appendingPathComponent("messages.sqlite3")), 2)
    }
}
