// SPDX-License-Identifier: 0BSD
import Foundation
import XCTest
@testable import NextRuntimeProbe

final class EncryptedArchiveTests: XCTestCase {
    private let password = "a private test password 542"
    private func directory() throws -> URL {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        addTeardownBlock { try FileManager.default.removeItem(at: root) }
        return root
    }
    private func sample(_ root: URL, count: Int = 210_123) throws -> URL {
        let url = root.appendingPathComponent("original")
        try Data((0..<count).map { UInt8(truncatingIfNeeded: $0 * 37) }).write(to: url)
        return url
    }
    func testStreamingRoundTripPreservesExactBytesAndPrivateOutputPermissions() throws {
        let root = try directory(), source = try sample(root), encrypted = root.appendingPathComponent("encrypted"), restored = root.appendingPathComponent("restored")
        try NextEncryptedArchive.encrypt(source, to: encrypted, password: password)
        try NextEncryptedArchive.decrypt(encrypted, to: restored, password: password)
        XCTAssertEqual(try Data(contentsOf: source), try Data(contentsOf: restored))
        XCTAssertNotEqual(try Data(contentsOf: source), try Data(contentsOf: encrypted))
        let permissions = try FileManager.default.attributesOfItem(atPath: encrypted.path)[.posixPermissions] as? NSNumber
        XCTAssertEqual((permissions?.intValue ?? 0) & 0o777, 0o600)
    }
    func testNativeTwentyBytePasswordBoundaryRoundTrips() throws {
        let root = try directory(), source = try sample(root)
        for (index, value) in ["abcdefghijklmnopqrst", "12345678901234567890"].enumerated() {
            XCTAssertEqual(value.utf8.count, 20)
            XCTAssertTrue(NextEncryptedArchive.acceptsPassword(value))
            let encrypted = root.appendingPathComponent("minimum-" + String(index))
            let restored = root.appendingPathComponent("minimum-restored-" + String(index))
            try NextEncryptedArchive.encrypt(source, to: encrypted, password: value)
            try NextEncryptedArchive.decrypt(encrypted, to: restored, password: value)
            XCTAssertEqual(try Data(contentsOf: source), try Data(contentsOf: restored))
        }
    }
    func testMaximumAcceptedPasswordRoundTrips() throws {
        let root = try directory(), source = try sample(root)
        let value = String(repeating: "x", count: 256)
        let encrypted = root.appendingPathComponent("maximum"), restored = root.appendingPathComponent("maximum-restored")
        XCTAssertTrue(NextEncryptedArchive.acceptsPassword(value))
        try NextEncryptedArchive.encrypt(source, to: encrypted, password: value)
        try NextEncryptedArchive.decrypt(encrypted, to: restored, password: value)
        XCTAssertEqual(try Data(contentsOf: source), try Data(contentsOf: restored))
    }
    func testUnsupportedPasswordLengthsFailBeforeAnyOutputExists() throws {
        let root = try directory(), source = try sample(root), before = try Data(contentsOf: source)
        for length in [12, 19, 257, 1024] {
            let value = String(repeating: "x", count: length), encrypted = root.appendingPathComponent("rejected-" + String(length))
            XCTAssertFalse(NextEncryptedArchive.acceptsPassword(value))
            XCTAssertThrowsError(try NextEncryptedArchive.encrypt(source, to: encrypted, password: value)) {
                XCTAssertEqual($0 as? NextEncryptedArchive.Failure, .passwordLength)
            }
            XCTAssertFalse(FileManager.default.fileExists(atPath: encrypted.path))
        }
        XCTAssertEqual(try Data(contentsOf: source), before)
    }
    func testUnicodePasswordLimitsUseEncodedBytesWithoutChangingThePassword() throws {
        let root = try directory(), source = try sample(root)
        let value = String(repeating: "é", count: 10)
        XCTAssertEqual(value.utf8.count, 20)
        XCTAssertTrue(NextEncryptedArchive.acceptsPassword(value))
        XCTAssertFalse(NextEncryptedArchive.acceptsPassword(String(repeating: "é", count: 129)))
        let encrypted = root.appendingPathComponent("unicode-boundary"), restored = root.appendingPathComponent("unicode-boundary-restored")
        try NextEncryptedArchive.encrypt(source, to: encrypted, password: value)
        try NextEncryptedArchive.decrypt(encrypted, to: restored, password: value)
        XCTAssertEqual(try Data(contentsOf: source), try Data(contentsOf: restored))
        // Canonical String equality must not silently change the actual bytes
        // used by Apple's password derivation and existing backup archives.
        let decomposed = String(repeating: "e\u{301}", count: 10)
        XCTAssertEqual(value, decomposed)
        XCTAssertNotEqual(Array(value.utf8), Array(decomposed.utf8))
        XCTAssertThrowsError(try NextEncryptedArchive.decrypt(encrypted, to: root.appendingPathComponent("different-bytes"), password: decomposed))
    }
    func testUnicodePasswordRoundTripsWithoutNormalizingOrLosingCharacters() throws {
        let root = try directory(), source = try sample(root)
        let encrypted = root.appendingPathComponent("unicode"), restored = root.appendingPathComponent("unicode-restored")
        let value = "twelve-safe-🔐-家族"
        XCTAssertGreaterThanOrEqual(value.count, 12)
        try NextEncryptedArchive.encrypt(source, to: encrypted, password: value)
        try NextEncryptedArchive.decrypt(encrypted, to: restored, password: value)
        XCTAssertEqual(try Data(contentsOf: source), try Data(contentsOf: restored))
    }
    func testRepeatedExportsUseDifferentRandomSalt() throws {
        let root = try directory(), source = try sample(root), first = root.appendingPathComponent("first"), second = root.appendingPathComponent("second")
        try NextEncryptedArchive.encrypt(source, to: first, password: password)
        try NextEncryptedArchive.encrypt(source, to: second, password: password)
        XCTAssertNotEqual(try Data(contentsOf: first), try Data(contentsOf: second))
    }
    func testWrongPasswordLeavesNoRestoreCandidateAndPreservesTheOriginal() throws {
        let root = try directory(), source = try sample(root), encrypted = root.appendingPathComponent("encrypted"), restored = root.appendingPathComponent("restored")
        let original = try Data(contentsOf: source)
        try NextEncryptedArchive.encrypt(source, to: encrypted, password: password)
        XCTAssertThrowsError(try NextEncryptedArchive.decrypt(encrypted, to: restored, password: "a different private password"))
        XCTAssertFalse(FileManager.default.fileExists(atPath: restored.path))
        XCTAssertEqual(try Data(contentsOf: source), original)
    }
    func testModifiedCiphertextIsRejectedBeforeRestore() throws {
        let root = try directory(), source = try sample(root, count: 300_321), encrypted = root.appendingPathComponent("encrypted"), restored = root.appendingPathComponent("restored")
        try NextEncryptedArchive.encrypt(source, to: encrypted, password: password)
        var bytes = try Data(contentsOf: encrypted)
        bytes[bytes.count / 2] ^= 0x80
        try bytes.write(to: encrypted)
        XCTAssertThrowsError(try NextEncryptedArchive.decrypt(encrypted, to: restored, password: password))
        XCTAssertFalse(FileManager.default.fileExists(atPath: restored.path))
    }
    func testTruncatedArchiveIsRejectedAndItsPartialOutputRemoved() throws {
        let root = try directory(), source = try sample(root), encrypted = root.appendingPathComponent("encrypted"), restored = root.appendingPathComponent("restored")
        try NextEncryptedArchive.encrypt(source, to: encrypted, password: password)
        var bytes = try Data(contentsOf: encrypted); bytes.removeLast(min(40, bytes.count / 2)); try bytes.write(to: encrypted)
        XCTAssertThrowsError(try NextEncryptedArchive.decrypt(encrypted, to: restored, password: password))
        XCTAssertFalse(FileManager.default.fileExists(atPath: restored.path))
    }
    func testExistingDestinationIsNeverOverwritten() throws {
        let root = try directory(), source = try sample(root), encrypted = root.appendingPathComponent("existing")
        let previous = Data("preserve this exact file".utf8); try previous.write(to: encrypted)
        XCTAssertThrowsError(try NextEncryptedArchive.encrypt(source, to: encrypted, password: password)) {
            XCTAssertEqual($0 as? NextEncryptedArchive.Failure, .destinationExists)
        }
        XCTAssertEqual(try Data(contentsOf: encrypted), previous)
    }
    func testPlaintextCannotBeImportedAsEncryptedBackup() throws {
        let root = try directory(), source = try sample(root), restored = root.appendingPathComponent("restored")
        XCTAssertThrowsError(try NextEncryptedArchive.decrypt(source, to: restored, password: password))
        XCTAssertFalse(FileManager.default.fileExists(atPath: restored.path))
    }
    func testSizeLimitRejectsWithoutChangingInputOrCreatingOutput() throws {
        let root = try directory(), source = try sample(root), encrypted = root.appendingPathComponent("encrypted")
        let before = try Data(contentsOf: source)
        XCTAssertThrowsError(try NextEncryptedArchive.encrypt(source, to: encrypted, password: password, maximumBytes: 1024)) {
            XCTAssertEqual($0 as? NextEncryptedArchive.Failure, .tooLarge)
        }
        XCTAssertEqual(try Data(contentsOf: source), before)
        XCTAssertFalse(FileManager.default.fileExists(atPath: encrypted.path))
    }
    func testShortPasswordIsRejectedBeforeAnyOutputExists() throws {
        let root = try directory(), source = try sample(root), encrypted = root.appendingPathComponent("encrypted")
        XCTAssertThrowsError(try NextEncryptedArchive.encrypt(source, to: encrypted, password: "short")) {
            XCTAssertEqual($0 as? NextEncryptedArchive.Failure, .passwordLength)
        }
        XCTAssertFalse(FileManager.default.fileExists(atPath: encrypted.path))
    }
    func testSymbolicLinkInputIsRejected() throws {
        let root = try directory(), source = try sample(root), link = root.appendingPathComponent("link"), encrypted = root.appendingPathComponent("encrypted")
        try FileManager.default.createSymbolicLink(at: link, withDestinationURL: source)
        XCTAssertThrowsError(try NextEncryptedArchive.encrypt(link, to: encrypted, password: password))
        XCTAssertFalse(FileManager.default.fileExists(atPath: encrypted.path))
    }
}
