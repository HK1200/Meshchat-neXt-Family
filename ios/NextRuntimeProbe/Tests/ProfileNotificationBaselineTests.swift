// SPDX-License-Identifier: 0BSD
import Foundation
import SQLite3
import XCTest
@testable import NextRuntimeProbe

final class ProfileNotificationBaselineTests: XCTestCase {
    private func root() throws -> URL {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        addTeardownBlock { try FileManager.default.removeItem(at: url) }; return url
    }
    private func database(_ url: URL, _ sql: String) throws {
        try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        var db: OpaquePointer?
        guard sqlite3_open(url.path, &db) == SQLITE_OK, let db else { throw CocoaError(.fileReadCorruptFile) }
        defer { sqlite3_close_v2(db) }
        XCTAssertEqual(sqlite3_exec(db, sql, nil, nil, nil), SQLITE_OK)
    }
    func testBothServiceBaselinesComeFromTheRestoredHistory() throws {
        let folder = try root()
        try database(folder.appendingPathComponent("messages-first.sqlite3"), "CREATE TABLE messages(id INTEGER PRIMARY KEY); INSERT INTO messages VALUES(2),(4);")
        try database(folder.appendingPathComponent("meshcore/native-alerts.sqlite3"), "CREATE TABLE notices(sequence INTEGER PRIMARY KEY); INSERT INTO notices VALUES(3),(8);")
        XCTAssertEqual(try NextProfileNotificationBaselines.read(folder), .init(reticulum: 4, meshcore: 8))
    }
    func testNativeBaselinesCanMoveBackToAnOlderBackupAndStaleHashesAreCleared() throws {
        let folder = try root(), suite = "restored-notices-" + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        try database(folder.appendingPathComponent("messages-first.sqlite3"), "CREATE TABLE messages(id INTEGER PRIMARY KEY); INSERT INTO messages VALUES(2);")
        defaults.set(900, forKey: NextProfileNotificationBaselines.reticulumKey)
        defaults.set(800, forKey: NextProfileNotificationBaselines.meshcoreKey)
        defaults.set(["a stale packet hash"], forKey: NextProfileNotificationBaselines.ledgerKey)
        defaults.set(true, forKey: "keep notification permission preference")
        try NextProfileNotificationBaselines.seed(folder, defaults: defaults)
        XCTAssertEqual(defaults.integer(forKey: NextProfileNotificationBaselines.reticulumKey), 2)
        XCTAssertEqual(defaults.integer(forKey: NextProfileNotificationBaselines.meshcoreKey), 0)
        XCTAssertNil(defaults.object(forKey: NextProfileNotificationBaselines.ledgerKey))
        XCTAssertTrue(defaults.bool(forKey: "keep notification permission preference"))
    }
    func testEverySavedReticulumIdentityIsCoveredByTheNewSequenceFloor() throws {
        let folder = try root()
        try database(folder.appendingPathComponent("messages-one.sqlite3"), "CREATE TABLE messages(id INTEGER PRIMARY KEY); INSERT INTO messages VALUES(5);")
        try database(folder.appendingPathComponent("messages-another.sqlite3"), "CREATE TABLE messages(id INTEGER PRIMARY KEY); INSERT INTO messages VALUES(40);")
        XCTAssertEqual(try NextProfileNotificationBaselines.read(folder).reticulum, 40)
    }
    func testUnrelatedDatabasesAreNeitherChangedNorInterpretedAsMessages() throws {
        let folder = try root(), file = folder.appendingPathComponent("nomad-browser.sqlite3")
        try database(file, "CREATE TABLE bookmarks(name TEXT); INSERT INTO bookmarks VALUES('kept');")
        let before = try Data(contentsOf: file)
        XCTAssertEqual(try NextProfileNotificationBaselines.read(folder), .init(reticulum: 0, meshcore: 0))
        XCTAssertEqual(try Data(contentsOf: file), before)
    }
    func testMalformedMessageDatabaseCannotResetExistingNotificationState() throws {
        let folder = try root(), suite = "invalid-restored-notices-" + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite)); defer { defaults.removePersistentDomain(forName: suite) }
        defaults.set(77, forKey: NextProfileNotificationBaselines.reticulumKey)
        try Data("not a SQLite database".utf8).write(to: folder.appendingPathComponent("messages-corrupt.sqlite3"))
        XCTAssertThrowsError(try NextProfileNotificationBaselines.seed(folder, defaults: defaults))
        XCTAssertEqual(defaults.integer(forKey: NextProfileNotificationBaselines.reticulumKey), 77)
    }
}
