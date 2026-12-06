// SPDX-License-Identifier: 0BSD
import Foundation
import XCTest
@testable import NextRuntimeProbe

final class ProfilePackageTests: XCTestCase {
    private func fixture() throws -> (URL, URL) {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        let profile = root.appendingPathComponent("profile", isDirectory: true)
        for name in ["nested", "empty"] {
            try FileManager.default.createDirectory(at: profile.appendingPathComponent(name), withIntermediateDirectories: true)
        }
        try Data("private contacts and settings 🌲".utf8).write(to: profile.appendingPathComponent("nested/settings.json"))
        try Data((0..<200_123).map { UInt8(truncatingIfNeeded: $0 * 7) }).write(to: profile.appendingPathComponent("messages.sqlite3"))
        addTeardownBlock { try FileManager.default.removeItem(at: root) }
        return (root, profile)
    }
    private func describe(_ profile: URL) throws -> NextProfilePackage.Manifest {
        try NextProfilePackage.describe(profile, preferences: ["tcpHost": "rmap.world", "tcpPort": "4343"], appVersion: "0.1.34")
    }
    private func object(_ manifest: NextProfilePackage.Manifest) throws -> [String: Any] {
        try XCTUnwrap(JSONSerialization.jsonObject(with: JSONEncoder().encode(manifest)) as? [String: Any])
    }
    private func raw(_ object: [String: Any], bytes: Data = Data(), root: URL) throws -> URL {
        let header = try JSONSerialization.data(withJSONObject: object, options: [.sortedKeys])
        var encoded = Data("NXTBACK1".utf8), size = UInt64(header.count).bigEndian
        withUnsafeBytes(of: &size) { encoded.append(contentsOf: $0) }
        encoded.append(header); encoded.append(bytes)
        let file = root.appendingPathComponent("crafted-" + UUID().uuidString)
        try encoded.write(to: file); return file
    }
    func testParentDirectoryAliasKeepsRelativeNamesAndExactContents() throws {
        let (root, profile) = try fixture()
        let alias = root.appendingPathComponent("parent-alias")
        try FileManager.default.createSymbolicLink(at: alias, withDestinationURL: root)
        let supplied = alias.appendingPathComponent(profile.lastPathComponent)
        let original = try describe(profile)
        let traced = NextProfileBackupTrace()
        let result = try NextProfilePackage.describe(supplied, preferences: original.preferences,
            appVersion: original.appVersion, trace: traced)
        XCTAssertEqual(result.files, original.files)
        XCTAssertEqual(result.directories, original.directories)
        XCTAssertTrue(result.files.allSatisfy { !$0.path.hasPrefix("/") && !$0.path.contains("parent-alias") })
        let archive = root.appendingPathComponent("alias-backup")
        try NextProfilePackage.pack(result, from: supplied, to: archive)
        let restored = root.appendingPathComponent("restored-alias-backup")
        XCTAssertEqual(try NextProfilePackage.unpack(archive, to: restored), result)
        XCTAssertEqual(try Data(contentsOf: restored.appendingPathComponent("nested/settings.json")),
                       try Data(contentsOf: profile.appendingPathComponent("nested/settings.json")))
    }
    func testRoundTripPreservesNestedFilesEmptyDirectoriesAndPreferences() throws {
        let (root, profile) = try fixture(), archive = root.appendingPathComponent("packed"), restored = root.appendingPathComponent("restored")
        let manifest = try describe(profile)
        try NextProfilePackage.pack(manifest, from: profile, to: archive)
        XCTAssertEqual(try NextProfilePackage.unpack(archive, to: restored), manifest)
        for path in ["nested/settings.json", "messages.sqlite3"] {
            XCTAssertEqual(try Data(contentsOf: profile.appendingPathComponent(path)), try Data(contentsOf: restored.appendingPathComponent(path)))
        }
        XCTAssertTrue(FileManager.default.fileExists(atPath: restored.appendingPathComponent("empty").path))
        XCTAssertEqual(try describe(profile).files, manifest.files)
    }
    func testChangedSourceCannotProduceASuccessfulPackage() throws {
        let (root, profile) = try fixture(), output = root.appendingPathComponent("packed")
        let manifest = try describe(profile)
        try Data("changed while a snapshot was being prepared".utf8).write(to: profile.appendingPathComponent("nested/settings.json"))
        XCTAssertThrowsError(try NextProfilePackage.pack(manifest, from: profile, to: output))
        XCTAssertFalse(FileManager.default.fileExists(atPath: output.path))
        XCTAssertEqual(try String(contentsOf: profile.appendingPathComponent("nested/settings.json"), encoding: .utf8), "changed while a snapshot was being prepared")
    }
    func testExistingPackageIsNeverOverwritten() throws {
        let (root, profile) = try fixture(), output = root.appendingPathComponent("existing")
        let saved = Data("keep an older backup".utf8); try saved.write(to: output)
        XCTAssertThrowsError(try NextProfilePackage.pack(describe(profile), from: profile, to: output))
        XCTAssertEqual(try Data(contentsOf: output), saved)
    }
    func testExistingRestoreDirectoryAndItsFilesRemainUntouched() throws {
        let (root, profile) = try fixture(), output = root.appendingPathComponent("packed")
        let before = try Data(contentsOf: profile.appendingPathComponent("nested/settings.json"))
        try NextProfilePackage.pack(describe(profile), from: profile, to: output)
        XCTAssertThrowsError(try NextProfilePackage.unpack(output, to: profile)) {
            XCTAssertEqual($0 as? NextProfilePackage.Failure, .destinationExists)
        }
        XCTAssertEqual(try Data(contentsOf: profile.appendingPathComponent("nested/settings.json")), before)
    }
    func testSymbolicLinkInSourceIsRejectedInsteadOfFollowingIt() throws {
        let (root, profile) = try fixture(), privateFile = root.appendingPathComponent("outside")
        try Data("must not be read".utf8).write(to: privateFile)
        try FileManager.default.createSymbolicLink(at: profile.appendingPathComponent("link"), withDestinationURL: privateFile)
        XCTAssertThrowsError(try describe(profile))
        XCTAssertEqual(try String(contentsOf: privateFile, encoding: .utf8), "must not be read")
    }
    func testChangedParentDirectoryCannotRedirectThePackageReader() throws {
        let (root, profile) = try fixture(), manifest = try describe(profile), output = root.appendingPathComponent("packed")
        let moved = root.appendingPathComponent("moved")
        try FileManager.default.moveItem(at: profile.appendingPathComponent("nested"), to: moved)
        try FileManager.default.createSymbolicLink(at: profile.appendingPathComponent("nested"), withDestinationURL: moved)
        XCTAssertThrowsError(try NextProfilePackage.pack(manifest, from: profile, to: output))
        XCTAssertFalse(FileManager.default.fileExists(atPath: output.path))
    }
    func testTraversalIsRejectedBeforeCreatingAnyCandidate() throws {
        let (root, profile) = try fixture(), target = root.appendingPathComponent("candidate")
        var malformed = try object(describe(profile)); malformed["directories"] = ["../escaped"]
        let source = try raw(malformed, root: root)
        XCTAssertThrowsError(try NextProfilePackage.unpack(source, to: target))
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path))
        XCTAssertFalse(FileManager.default.fileExists(atPath: root.appendingPathComponent("escaped").path))
    }
    func testCaseConflictingPathsAreRejectedBeforeExtraction() throws {
        let (root, profile) = try fixture(), target = root.appendingPathComponent("candidate")
        var malformed = try object(describe(profile)); malformed["directories"] = ["same", "SAME"]
        XCTAssertThrowsError(try NextProfilePackage.unpack(raw(malformed, root: root), to: target))
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path))
    }
    func testTruncatedPayloadLeavesNoPartialCandidate() throws {
        let (root, profile) = try fixture(), output = root.appendingPathComponent("packed"), target = root.appendingPathComponent("candidate")
        try NextProfilePackage.pack(describe(profile), from: profile, to: output)
        var bytes = try Data(contentsOf: output); bytes.removeLast(); try bytes.write(to: output)
        XCTAssertThrowsError(try NextProfilePackage.unpack(output, to: target))
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path))
    }
    func testModifiedContentFailsItsDigestAndRemovesOnlyTheCandidate() throws {
        let (root, profile) = try fixture(), output = root.appendingPathComponent("packed"), target = root.appendingPathComponent("candidate")
        let original = try Data(contentsOf: profile.appendingPathComponent("nested/settings.json"))
        try NextProfilePackage.pack(describe(profile), from: profile, to: output)
        var bytes = try Data(contentsOf: output); bytes[bytes.count - 1] ^= 0x10; try bytes.write(to: output)
        XCTAssertThrowsError(try NextProfilePackage.unpack(output, to: target))
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path))
        XCTAssertEqual(try Data(contentsOf: profile.appendingPathComponent("nested/settings.json")), original)
    }
    func testUnboundedHeaderCannotAllocateAnUnboundedBuffer() throws {
        let (root, _) = try fixture(), source = root.appendingPathComponent("malformed"), target = root.appendingPathComponent("candidate")
        var bytes = Data("NXTBACK1".utf8); bytes.append(Data(repeating: 0xff, count: 8)); try bytes.write(to: source)
        XCTAssertThrowsError(try NextProfilePackage.unpack(source, to: target))
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path))
    }
    func testPermissionAndDebugFlagsCannotBeRestoredThroughPreferences() throws {
        let (root, profile) = try fixture(), target = root.appendingPathComponent("candidate")
        var malformed = try object(describe(profile)); malformed["preferences"] = ["disableSecurity": "true"]
        XCTAssertThrowsError(try NextProfilePackage.unpack(raw(malformed, root: root), to: target))
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path))
    }
    func testTrailingDataCannotBeSilentlyIgnored() throws {
        let (root, profile) = try fixture(), output = root.appendingPathComponent("packed"), target = root.appendingPathComponent("candidate")
        try NextProfilePackage.pack(describe(profile), from: profile, to: output)
        var bytes = try Data(contentsOf: output); bytes.append(0x7f); try bytes.write(to: output)
        XCTAssertThrowsError(try NextProfilePackage.unpack(output, to: target))
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path))
    }
    func testOtherApplicationsBackupCannotBeAcceptedAsNext() throws {
        let (root, profile) = try fixture(), target = root.appendingPathComponent("candidate")
        var malformed = try object(describe(profile)); malformed["application"] = "org.meshchat.family.profile"
        XCTAssertThrowsError(try NextProfilePackage.unpack(raw(malformed, root: root), to: target))
        XCTAssertFalse(FileManager.default.fileExists(atPath: target.path))
    }
    func testDeviceConsentAndRuntimeCapabilitiesCannotEnterThroughFilesOrDirectories() throws {
        let (root, profile) = try fixture(), target = root.appendingPathComponent("candidate")
        for name in [".next-call-alert-installation-v1", ".NEXT-CALL-ALERT-INSTALLATION-V1",
                     "next-runtime-info.json", "NEXT-RUNTIME-INFO.JSON", "next-interface-state.json",
                     "identity-restore.pending", "next-12345678-1234-1234-1234-123456789012.json"] {
            var directory = try object(describe(profile)); directory["directories"] = [name]; directory["files"] = []
            XCTAssertThrowsError(try NextProfilePackage.unpack(raw(directory, root: root), to: target), name)
            XCTAssertFalse(FileManager.default.fileExists(atPath: target.path))
            var file = directory; file["directories"] = []
            file["files"] = [["path": name, "bytes": 0, "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"]]
            XCTAssertThrowsError(try NextProfilePackage.unpack(raw(file, root: root), to: target), name)
            XCTAssertFalse(FileManager.default.fileExists(atPath: target.path))
        }
        XCTAssertEqual(try String(contentsOf: profile.appendingPathComponent("nested/settings.json"), encoding: .utf8), "private contacts and settings 🌲")
    }

}
