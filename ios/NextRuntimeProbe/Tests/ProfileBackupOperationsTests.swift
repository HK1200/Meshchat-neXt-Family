// SPDX-License-Identifier: 0BSD
import AppleArchive
import Foundation
import System
import SQLite3
import XCTest
@testable import NextRuntimeProbe

final class ProfileBackupOperationsTests: XCTestCase {
    func testDisposableEncryptedRestoreRollsBackThenCommitsOnce() throws {
        try NextDisposableRestore.check()
    }

    private let password = "private backup operation test"
    private struct Fixture {
        let root: URL, support: URL, cache: URL
        let database: OpaquePointer
        let preferences = ["tcpHost": "rmap.world", "tcpPort": "4343"]
    }
    private func fixture() throws -> Fixture {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let support = root.appendingPathComponent("Library/Application Support"), cache = root.appendingPathComponent("Cache")
        for url in [support.appendingPathComponent("reticulum"), cache] { try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true) }
        try Data(repeating: 0x13, count: 64).write(to: support.appendingPathComponent("reticulum/identity"))
        try Data("saved public preferences".utf8).write(to: support.appendingPathComponent("next-web-preferences.json"))
        try Data(repeating: 0x2f, count: 70_111).write(to: support.appendingPathComponent("received-file.bin"))
        var database: OpaquePointer?
        guard sqlite3_open(support.appendingPathComponent("messages.sqlite3").path, &database) == SQLITE_OK, let database else { throw CocoaError(.fileReadCorruptFile) }
        XCTAssertEqual(sqlite3_exec(database, "PRAGMA journal_mode=WAL; CREATE TABLE messages(id INTEGER); INSERT INTO messages VALUES(1),(2);", nil, nil, nil), SQLITE_OK)
        addTeardownBlock { try FileManager.default.removeItem(at: root) }
        return Fixture(root: root, support: support, cache: cache, database: database)
    }
    private func export(_ f: Fixture, identity: String = "reticulum") throws -> NextProfileBackupOperations.Export {
        try NextProfileBackupOperations.export(support: f.support, cache: f.cache, preferences: f.preferences, appVersion: "0.1.34", password: password, identityDirectory: identity)
    }
    private func count(_ file: URL) throws -> Int {
        var db: OpaquePointer?, statement: OpaquePointer?
        guard sqlite3_open_v2(file.path, &db, SQLITE_OPEN_READONLY, nil) == SQLITE_OK, let db else { throw CocoaError(.fileReadCorruptFile) }
        defer { sqlite3_close_v2(db) }
        XCTAssertEqual(sqlite3_prepare_v2(db, "SELECT count(*) FROM messages", -1, &statement, nil), SQLITE_OK)
        defer { sqlite3_finalize(statement) }
        XCTAssertEqual(sqlite3_step(statement), SQLITE_ROW)
        return Int(sqlite3_column_int64(statement, 0))
    }
    func testRealExportImportPreservesCommittedHistoryIdentityFilesAndPreferences() throws {
        let f = try fixture(); defer { sqlite3_close_v2(f.database) }
        let archive = try export(f)
        let restored = try NextProfileBackupOperations.import(archive: archive.archive, cache: f.cache, password: password, maximumAppVersion: "0.1.34")
        XCTAssertEqual(restored.manifest.preferences, f.preferences)
        XCTAssertEqual(try count(restored.profile.appendingPathComponent("messages.sqlite3")), 2)
        for path in ["reticulum/identity", "received-file.bin", "next-web-preferences.json"] {
            XCTAssertEqual(try Data(contentsOf: restored.profile.appendingPathComponent(path)), try Data(contentsOf: f.support.appendingPathComponent(path)))
        }
        XCTAssertEqual(sqlite3_exec(f.database, "INSERT INTO messages VALUES(3);", nil, nil, nil), SQLITE_OK)
        XCTAssertEqual(try count(f.support.appendingPathComponent("messages.sqlite3")), 3)
        XCTAssertEqual(try count(restored.profile.appendingPathComponent("messages.sqlite3")), 2)
    }
    func testSuccessfulExportRetainsOnlyTheEncryptedFileInItsStagingDirectory() throws {
        let f = try fixture(); defer { sqlite3_close_v2(f.database) }
        let archive = try export(f)
        let files = try FileManager.default.contentsOfDirectory(atPath: archive.folder.path)
        XCTAssertEqual(files, [archive.archive.lastPathComponent])
        XCTAssertEqual(archive.archive.pathExtension, "nxtbackup")
        XCTAssertEqual(try count(f.support.appendingPathComponent("messages.sqlite3")), 2)
    }
    func testWrongImportPasswordCleansOnlyItsTemporaryFolder() throws {
        let f = try fixture(); defer { sqlite3_close_v2(f.database) }
        let archive = try export(f), before = try Data(contentsOf: archive.archive)
        let folders = try FileManager.default.contentsOfDirectory(atPath: f.cache.path).sorted()
        XCTAssertThrowsError(try NextProfileBackupOperations.import(archive: archive.archive, cache: f.cache, password: "a different valid password", maximumAppVersion: "0.1.34"))
        XCTAssertEqual(try FileManager.default.contentsOfDirectory(atPath: f.cache.path).sorted(), folders)
        XCTAssertEqual(try Data(contentsOf: archive.archive), before)
        XCTAssertEqual(try count(f.support.appendingPathComponent("messages.sqlite3")), 2)
    }
    func testMalformedImportLeavesSourceAndExistingProfileUnchanged() throws {
        let f = try fixture(); defer { sqlite3_close_v2(f.database) }
        let file = f.root.appendingPathComponent("invalid.nxtbackup"), bytes = Data("this is not an encrypted backup".utf8)
        try bytes.write(to: file)
        XCTAssertThrowsError(try NextProfileBackupOperations.import(archive: file, cache: f.cache, password: password, maximumAppVersion: "0.1.34"))
        XCTAssertEqual(try Data(contentsOf: file), bytes)
        XCTAssertEqual(try FileManager.default.contentsOfDirectory(atPath: f.cache.path), [])
        XCTAssertEqual(try count(f.support.appendingPathComponent("messages.sqlite3")), 2)
    }
    func testFailedExportRemovesItsOwnWorkingFilesAndPreservesTheLiveProfile() throws {
        let f = try fixture(); defer { sqlite3_close_v2(f.database) }
        XCTAssertThrowsError(try NextProfileBackupOperations.export(support: f.support, cache: f.cache, preferences: f.preferences, appVersion: "0.1.34", password: "short"))
        XCTAssertEqual(try FileManager.default.contentsOfDirectory(atPath: f.cache.path), [])
        XCTAssertEqual(try count(f.support.appendingPathComponent("messages.sqlite3")), 2)
        XCTAssertEqual(try Data(contentsOf: f.support.appendingPathComponent("reticulum/identity")), Data(repeating: 0x13, count: 64))
    }
    func testSimulatorExportUsesPortableIdentityPathAndKeepsTheRunningPath() throws {
        let f = try fixture(); defer { sqlite3_close_v2(f.database) }
        try FileManager.default.moveItem(at: f.support.appendingPathComponent("reticulum"), to: f.support.appendingPathComponent("reticulum-simulator"))
        let archive = try export(f, identity: "reticulum-simulator")
        let imported = try NextProfileBackupOperations.import(archive: archive.archive, cache: f.cache, password: password, maximumAppVersion: "0.1.34")
        XCTAssertTrue(FileManager.default.fileExists(atPath: f.support.appendingPathComponent("reticulum-simulator/identity").path))
        XCTAssertFalse(FileManager.default.fileExists(atPath: f.support.appendingPathComponent("reticulum/identity").path))
        XCTAssertEqual(try Data(contentsOf: imported.profile.appendingPathComponent("reticulum/identity")), Data(repeating: 0x13, count: 64))
    }
    func testMissingIdentityCannotProduceAMisleadingPortableBackup() throws {
        let f = try fixture(); defer { sqlite3_close_v2(f.database) }
        try FileManager.default.removeItem(at: f.support.appendingPathComponent("reticulum/identity"))
        XCTAssertThrowsError(try export(f))
        XCTAssertEqual(try FileManager.default.contentsOfDirectory(atPath: f.cache.path), [])
        XCTAssertEqual(try count(f.support.appendingPathComponent("messages.sqlite3")), 2)
    }
    func testBackupFromANewerAppCannotReplaceAnOlderInstallation() throws {
        let f = try fixture(); defer { sqlite3_close_v2(f.database) }
        let archive = try NextProfileBackupOperations.export(support: f.support, cache: f.cache, preferences: f.preferences, appVersion: "9.9.9", password: password)
        XCTAssertThrowsError(try NextProfileBackupOperations.import(archive: archive.archive, cache: f.cache, password: password, maximumAppVersion: "0.1.34"))
        XCTAssertEqual(try count(f.support.appendingPathComponent("messages.sqlite3")), 2)
        XCTAssertTrue(FileManager.default.fileExists(atPath: archive.archive.path))
    }
    func testUnknownVersionTextCannotBeAcceptedAsACompatibleBackup() throws {
        let f = try fixture(); defer { sqlite3_close_v2(f.database) }
        let archive = try NextProfileBackupOperations.export(support: f.support, cache: f.cache, preferences: f.preferences, appVersion: "unrecognized", password: password)
        XCTAssertThrowsError(try NextProfileBackupOperations.import(archive: archive.archive, cache: f.cache, password: password, maximumAppVersion: "0.1.34"))
        XCTAssertEqual(try count(f.support.appendingPathComponent("messages.sqlite3")), 2)
    }
    func testExportTraceFinishesReadyAndKeepsTheLiveProfileWritable() throws {
        let f = try fixture(); defer { sqlite3_close_v2(f.database) }
        let trace = NextProfileBackupTrace()
        let archive = try NextProfileBackupOperations.export(support: f.support, cache: f.cache,
            preferences: f.preferences, appVersion: "0.1.44", password: password, trace: trace)
        XCTAssertEqual(trace.report().step, .ready)
        XCTAssertTrue(trace.report().success)
        XCTAssertNil(trace.report().reason)
        XCTAssertTrue(FileManager.default.fileExists(atPath: archive.archive.path))
        XCTAssertEqual(sqlite3_exec(f.database, "INSERT INTO messages VALUES(3)", nil, nil, nil), SQLITE_OK)
        XCTAssertEqual(try count(f.support.appendingPathComponent("messages.sqlite3")), 3)
    }
    func testFailedIdentityReportsItsStageWithoutRetainingPlainWorkingFiles() throws {
        let f = try fixture(); defer { sqlite3_close_v2(f.database) }
        try FileManager.default.removeItem(at: f.support.appendingPathComponent("reticulum/identity"))
        let trace = NextProfileBackupTrace()
        do {
            _ = try NextProfileBackupOperations.export(support: f.support, cache: f.cache,
                preferences: f.preferences, appVersion: "0.1.44", password: password, trace: trace)
            XCTFail("Missing identity must fail")
        } catch {
            XCTAssertEqual(trace.report(error).step, .identity)
            XCTAssertFalse(trace.report(error).success)
        }
        XCTAssertEqual(try FileManager.default.contentsOfDirectory(atPath: f.cache.path), [])
        XCTAssertEqual(try count(f.support.appendingPathComponent("messages.sqlite3")), 2)
    }
    func testMalformedDatabaseReportsTheCopyStageAndLeavesItsOriginalUntouched() throws {
        let f = try fixture(); defer { sqlite3_close_v2(f.database) }
        let invalid = Data("SQLite format 3\0not an actual SQLite database".utf8)
        let original = f.support.appendingPathComponent("invalid.sqlite3")
        try invalid.write(to: original)
        let trace = NextProfileBackupTrace()
        do {
            _ = try NextProfileBackupOperations.export(support: f.support, cache: f.cache,
                preferences: f.preferences, appVersion: "0.1.44", password: password, trace: trace)
            XCTFail("Malformed database must fail")
        } catch {
            XCTAssertEqual(trace.report(error).step, .copyingDatabase)
            XCTAssertEqual(trace.report(error).reason, "database.invalidDatabase")
        }
        XCTAssertEqual(try Data(contentsOf: original), invalid)
        XCTAssertEqual(try FileManager.default.contentsOfDirectory(atPath: f.cache.path), [])
    }
    func testBackupDiagnosticNeverCopiesUntrustedErrorDescriptionsOrUserInfo() throws {
        let secret = "private name /owner/files/key passwords message contents"
        let error = NSError(domain: NSCocoaErrorDomain, code: NSFileReadNoPermissionError,
            userInfo: [NSLocalizedDescriptionKey: secret, NSFilePathErrorKey: secret,
                       NSUnderlyingErrorKey: NSError(domain: secret, code: 17)])
        let trace = NextProfileBackupTrace(); trace.update(.copyingFile, item: 12)
        let report = trace.report(error), encoded = try JSONEncoder().encode(report)
        let text = String(decoding: encoded, as: UTF8.self)
        XCTAssertFalse(text.contains(secret))
        XCTAssertFalse(trace.message(for: error).contains(secret))
        XCTAssertEqual(report.systemCode, NSFileReadNoPermissionError)
        XCTAssertEqual(report.item, 12)
        XCTAssertEqual(report.reason, "system")
        let platform = trace.report(Errno.permissionDenied)
        XCTAssertEqual(platform.platformError, "system")
        XCTAssertEqual(platform.systemCode, Int(Errno.permissionDenied.rawValue))
        XCTAssertTrue(trace.message(for: NextProfileSnapshot.Failure.changed).contains("A file changed"))
    }
    func testUnsupportedPasswordStopsBeforeSnapshottingTheRunningProfile() throws {
        let f = try fixture(); defer { sqlite3_close_v2(f.database) }
        let original = try Data(contentsOf: f.support.appendingPathComponent("reticulum/identity"))
        let trace = NextProfileBackupTrace()
        XCTAssertThrowsError(try NextProfileBackupOperations.export(support: f.support, cache: f.cache,
            preferences: f.preferences, appVersion: "0.1.44", password: "abcdefghijkl", trace: trace)) {
            XCTAssertEqual($0 as? NextEncryptedArchive.Failure, .passwordLength)
            XCTAssertEqual(trace.report($0).step, .encryptionPassword)
            XCTAssertTrue(trace.message(for: $0).contains("20–256"))
        }
        XCTAssertEqual(try FileManager.default.contentsOfDirectory(atPath: f.cache.path), [])
        XCTAssertEqual(try Data(contentsOf: f.support.appendingPathComponent("reticulum/identity")), original)
        XCTAssertEqual(try count(f.support.appendingPathComponent("messages.sqlite3")), 2)
        let report = trace.report(ArchiveError.invalidValue)
        XCTAssertEqual(report.reason, "archive.invalidValue")
        XCTAssertEqual(report.platformError, "appleArchive")
    }
    func testPreviousIdentityRestoreIntentIsNotIncludedInPortableBackup() throws {
        let f = try fixture(); defer { sqlite3_close_v2(f.database) }
        let path = f.support.appendingPathComponent("identity-restore.pending"), original = Data("uncommitted identity restore intent".utf8)
        try original.write(to: path)
        let archive = try export(f)
        let imported = try NextProfileBackupOperations.import(archive: archive.archive, cache: f.cache, password: password, maximumAppVersion: "0.1.34")
        XCTAssertFalse(imported.manifest.files.contains { $0.path == "identity-restore.pending" })
        XCTAssertFalse(FileManager.default.fileExists(atPath: imported.profile.appendingPathComponent("identity-restore.pending").path))
        XCTAssertEqual(try Data(contentsOf: path), original)
    }
}
