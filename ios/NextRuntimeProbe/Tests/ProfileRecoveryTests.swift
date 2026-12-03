// SPDX-License-Identifier: 0BSD
import Foundation
import XCTest
@testable import NextRuntimeProbe

final class ProfileRecoveryTests: XCTestCase {
    private enum Interrupted: Error { case simulated }
    private struct Fixture {
        let root: URL, support: URL, candidate: URL
        let defaults: UserDefaults
        let manifest: NextProfilePackage.Manifest
        var recovery: URL { support.deletingLastPathComponent().appendingPathComponent("neXt Profile Recovery") }
        func store() throws -> NextProfileRecovery { try NextProfileRecovery(support: support, defaults: defaults) }
        func text(_ folder: URL) throws -> String { try String(contentsOf: folder.appendingPathComponent("state"), encoding: .utf8) }
    }
    private func fixture() throws -> Fixture {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        let support = root.appendingPathComponent("Library/Application Support"), candidate = root.appendingPathComponent("imported")
        for folder in [support, candidate] {
            try FileManager.default.createDirectory(at: folder.appendingPathComponent("reticulum"), withIntermediateDirectories: true)
        }
        try Data(repeating: 0x31, count: 64).write(to: support.appendingPathComponent("reticulum/identity"))
        try Data(repeating: 0x42, count: 64).write(to: candidate.appendingPathComponent("reticulum/identity"))
        try Data("old complete profile".utf8).write(to: support.appendingPathComponent("state"))
        try Data("imported complete profile".utf8).write(to: candidate.appendingPathComponent("state"))
        let suite = "profile-recovery-" + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defaults.set("old.example", forKey: "tcpHost"); defaults.set("4242", forKey: "tcpPort")
        defaults.set("keep unrelated setting", forKey: "unrelated")
        let manifest = try NextProfilePackage.describe(candidate, preferences: ["tcpHost": "new.example", "tcpPort": "4343"], appVersion: "0.1.34")
        addTeardownBlock {
            UserDefaults(suiteName: suite)?.removePersistentDomain(forName: suite)
            try FileManager.default.removeItem(at: root)
        }
        return Fixture(root: root, support: support, candidate: candidate, defaults: defaults, manifest: manifest)
    }
    func testColdRestoreKeepsCompleteOriginalAndChangesOnlyApprovedPreferences() throws {
        let f = try fixture(), store = try f.store()
        try store.stage(f.candidate, manifest: f.manifest)
        let pending = try XCTUnwrap(store.pending())
        XCTAssertEqual(try store.applyPending(), .applied)
        XCTAssertEqual(try f.text(f.support), "imported complete profile")
        XCTAssertEqual(try f.text(f.recovery.appendingPathComponent(pending.previous)), "old complete profile")
        XCTAssertEqual(f.defaults.string(forKey: "tcpHost"), "new.example")
        XCTAssertEqual(f.defaults.string(forKey: "unrelated"), "keep unrelated setting")
        XCTAssertNil(try store.pending()); XCTAssertEqual(try store.applyPending(), .none)
    }
    func testCancellationPreservesOriginalAndRetainsImportedCandidate() throws {
        let f = try fixture(), store = try f.store()
        try store.stage(f.candidate, manifest: f.manifest); let pending = try XCTUnwrap(store.pending())
        try store.cancel()
        XCTAssertEqual(try store.applyPending(), .none)
        XCTAssertEqual(try f.text(f.support), "old complete profile")
        XCTAssertEqual(try f.text(f.recovery.appendingPathComponent(pending.candidate)), "imported complete profile")
        XCTAssertEqual(f.defaults.string(forKey: "tcpHost"), "old.example")
    }
    func testChangingCurrentIdentityAfterStagingPreventsTheSwap() throws {
        let f = try fixture(), store = try f.store()
        try store.stage(f.candidate, manifest: f.manifest)
        let changed = Data(repeating: 0x53, count: 64); try changed.write(to: f.support.appendingPathComponent("reticulum/identity"))
        XCTAssertThrowsError(try store.applyPending()) { XCTAssertEqual($0 as? NextProfileRecovery.Failure, .changed) }
        XCTAssertEqual(try Data(contentsOf: f.support.appendingPathComponent("reticulum/identity")), changed)
        XCTAssertEqual(try f.text(f.support), "old complete profile")
    }
    func testTamperedStagedFileCannotReplaceTheOriginal() throws {
        let f = try fixture(), store = try f.store()
        try store.stage(f.candidate, manifest: f.manifest); let pending = try XCTUnwrap(store.pending())
        try Data("modified candidate".utf8).write(to: f.recovery.appendingPathComponent(pending.candidate).appendingPathComponent("state"))
        XCTAssertThrowsError(try store.applyPending())
        XCTAssertEqual(try f.text(f.support), "old complete profile")
        XCTAssertEqual(f.defaults.string(forKey: "tcpHost"), "old.example")
    }
    func testWrongApplicationManifestCannotBeStaged() throws {
        let f = try fixture(), m = f.manifest
        let invalid = NextProfilePackage.Manifest(format: m.format, application: "org.meshchat.family.profile", appVersion: m.appVersion, created: m.created, preferences: m.preferences, directories: m.directories, files: m.files)
        XCTAssertThrowsError(try f.store().stage(f.candidate, manifest: invalid))
        XCTAssertEqual(try f.text(f.support), "old complete profile")
        XCTAssertEqual(try f.text(f.candidate), "imported complete profile")
    }
    func testCandidateWithoutIdentityIsRejected() throws {
        let f = try fixture()
        try FileManager.default.removeItem(at: f.candidate.appendingPathComponent("reticulum/identity"))
        let manifest = try NextProfilePackage.describe(f.candidate, preferences: [:], appVersion: "0.1.34")
        XCTAssertThrowsError(try f.store().stage(f.candidate, manifest: manifest))
        XCTAssertEqual(try f.text(f.support), "old complete profile")
    }
    func testPowerLossAfterOriginalMoveRecoversOriginalBeforeStartup() throws {
        let f = try fixture(), store = try f.store()
        try store.stage(f.candidate, manifest: f.manifest)
        XCTAssertThrowsError(try store.applyPending { if $0 == .originalMoved { throw Interrupted.simulated } })
        XCTAssertFalse(FileManager.default.fileExists(atPath: f.support.path))
        XCTAssertEqual(try f.store().applyPending(), .rolledBack)
        XCTAssertEqual(try f.text(f.support), "old complete profile")
        XCTAssertEqual(f.defaults.string(forKey: "tcpHost"), "old.example")
    }
    func testPowerLossAfterReplacementMoveRollsBackWithoutDeletingEitherProfile() throws {
        let f = try fixture(), store = try f.store()
        try store.stage(f.candidate, manifest: f.manifest)
        XCTAssertThrowsError(try store.applyPending { if $0 == .replacementMoved { throw Interrupted.simulated } })
        XCTAssertEqual(try f.text(f.support), "imported complete profile")
        XCTAssertEqual(try f.store().applyPending(), .rolledBack)
        XCTAssertEqual(try f.text(f.support), "old complete profile")
        let retained = try FileManager.default.contentsOfDirectory(at: f.recovery, includingPropertiesForKeys: nil).filter { $0.lastPathComponent.hasPrefix("interrupted-") }
        XCTAssertEqual(retained.count, 1); XCTAssertEqual(try f.text(try XCTUnwrap(retained.first)), "imported complete profile")
    }
    func testCommittedTransactionCompletesAfterAnInterruption() throws {
        let f = try fixture(), store = try f.store()
        try store.stage(f.candidate, manifest: f.manifest); let pending = try XCTUnwrap(store.pending())
        XCTAssertThrowsError(try store.applyPending { if $0 == .committed { throw Interrupted.simulated } })
        XCTAssertEqual(try f.store().applyPending(), .applied)
        XCTAssertEqual(try f.text(f.support), "imported complete profile")
        XCTAssertEqual(try f.text(f.recovery.appendingPathComponent(pending.previous)), "old complete profile")
        XCTAssertEqual(f.defaults.string(forKey: "tcpPort"), "4343")
    }
    func testNoPendingRestoreDoesNotChangeProfileOrExistingConsent() throws {
        let f = try fixture()
        f.defaults.set(["still-authorized"], forKey: "next.location.authorized-revisions.v1")
        XCTAssertEqual(try f.store().applyPending(), .none)
        XCTAssertEqual(try f.text(f.support), "old complete profile")
        XCTAssertEqual(f.defaults.stringArray(forKey: "next.location.authorized-revisions.v1"), ["still-authorized"])
    }
    func testASecondPendingRestoreCannotReplaceTheFirst() throws {
        let f = try fixture(), store = try f.store()
        try store.stage(f.candidate, manifest: f.manifest); let pending = try XCTUnwrap(store.pending())
        let second = f.root.appendingPathComponent("second")
        try FileManager.default.copyItem(at: f.recovery.appendingPathComponent(pending.candidate), to: second)
        XCTAssertThrowsError(try store.stage(second, manifest: f.manifest)) { XCTAssertEqual($0 as? NextProfileRecovery.Failure, .pendingExists) }
        XCTAssertEqual(try f.text(second), "imported complete profile")
        XCTAssertEqual(try store.pending()?.candidate, pending.candidate)
    }
    func testMalformedJournalCannotModifyTheOriginalProfile() throws {
        let f = try fixture(), store = try f.store()
        try Data("not valid journal JSON".utf8).write(to: f.recovery.appendingPathComponent("journal.json"))
        XCTAssertThrowsError(try store.applyPending())
        XCTAssertEqual(try f.text(f.support), "old complete profile")
        XCTAssertEqual(f.defaults.string(forKey: "tcpHost"), "old.example")
    }
    func testMetadataSymlinkIsNotFollowed() throws {
        let f = try fixture(), store = try f.store(), outside = f.root.appendingPathComponent("outside")
        try Data("outside file retained".utf8).write(to: outside)
        try FileManager.default.createSymbolicLink(at: f.recovery.appendingPathComponent("pending.json"), withDestinationURL: outside)
        XCTAssertThrowsError(try store.pending())
        XCTAssertEqual(try String(contentsOf: outside, encoding: .utf8), "outside file retained")
        XCTAssertEqual(try f.text(f.support), "old complete profile")
    }
    func testCanonicalBackupRestoresIntoSimulatorStorageWithoutChangingIdentity() throws {
        let f = try fixture()
        try FileManager.default.moveItem(at: f.support.appendingPathComponent("reticulum"), to: f.support.appendingPathComponent("reticulum-simulator"))
        let store = try NextProfileRecovery(support: f.support, defaults: f.defaults, identityDirectory: "reticulum-simulator")
        try store.stage(f.candidate, manifest: f.manifest)
        XCTAssertEqual(try store.applyPending(), .applied)
        XCTAssertFalse(FileManager.default.fileExists(atPath: f.support.appendingPathComponent("reticulum").path))
        XCTAssertEqual(try Data(contentsOf: f.support.appendingPathComponent("reticulum-simulator/identity")), Data(repeating: 0x42, count: 64))
        XCTAssertEqual(try f.text(f.support), "imported complete profile")
    }
    @MainActor
    func testACompletedRestoreRevokesTheActualNativeLocationResumeGrant() throws {
        let f = try fixture(), grants = NextLocationGrants(defaults: f.defaults), store = try f.store()
        grants.replace(with: ["before-restore"]); XCTAssertTrue(grants.permitsResume(["before-restore"]))
        try store.stage(f.candidate, manifest: f.manifest)
        XCTAssertEqual(try store.applyPending(), .applied)
        XCTAssertFalse(grants.permitsResume(["before-restore"]))
    }
    func testRetainedOriginalCanBeRestoredAgainWithoutMovingItsSavedCopy() throws {
        let f = try fixture(), store = try f.store()
        try store.stage(f.candidate, manifest: f.manifest)
        let original = try XCTUnwrap(store.pending()).previous
        XCTAssertEqual(try store.applyPending(), .applied)
        XCTAssertEqual(try store.retained().map(\.id), [original])
        let restored = try store.prepareRetained(original, cache: f.root, appVersion: "0.1.34")
        defer { try? FileManager.default.removeItem(at: restored.folder) }
        XCTAssertEqual(try f.text(restored.profile), "old complete profile")
        XCTAssertEqual(restored.manifest.preferences["tcpHost"], "old.example")
        try store.stage(restored.profile, manifest: restored.manifest)
        XCTAssertEqual(try store.applyPending(), .applied)
        XCTAssertEqual(try f.text(f.support), "old complete profile")
        XCTAssertEqual(try f.text(f.recovery.appendingPathComponent(original)), "old complete profile")
        XCTAssertEqual(f.defaults.string(forKey: "tcpHost"), "old.example")
        XCTAssertEqual(try store.retained().count, 2)
    }
    func testRetainedProfileNamesCannotEscapeThePrivateRecoveryArea() throws {
        let f = try fixture(), store = try f.store()
        for name in ["../Application Support", "previous-../escape", "candidate-" + UUID().uuidString] {
            XCTAssertThrowsError(try store.prepareRetained(name, cache: f.root, appVersion: "0.1.34"))
        }
        XCTAssertEqual(try f.text(f.support), "old complete profile")
        XCTAssertEqual(try store.retained().count, 0)
    }
    func testRetainedSymbolicLinkIsRejectedWithoutFollowingIt() throws {
        let f = try fixture(), store = try f.store()
        let name = "previous-" + UUID().uuidString
        try FileManager.default.createSymbolicLink(at: f.recovery.appendingPathComponent(name), withDestinationURL: f.candidate)
        try Data("{}".utf8).write(to: f.recovery.appendingPathComponent(name + ".preferences.json"))
        XCTAssertThrowsError(try store.retained())
        XCTAssertThrowsError(try store.prepareRetained(name, cache: f.root, appVersion: "0.1.34"))
        XCTAssertEqual(try f.text(f.candidate), "imported complete profile")
    }
    func testRetainedInvalidPreferencesLeaveEveryProfileUntouched() throws {
        let f = try fixture(), store = try f.store()
        try store.stage(f.candidate, manifest: f.manifest)
        let name = try XCTUnwrap(store.pending()).previous
        XCTAssertEqual(try store.applyPending(), .applied)
        try Data("{\"unexpected\":\"value\"}".utf8).write(to: f.recovery.appendingPathComponent(name + ".preferences.json"))
        XCTAssertThrowsError(try store.prepareRetained(name, cache: f.root, appVersion: "0.1.34"))
        XCTAssertEqual(try f.text(f.support), "imported complete profile")
        XCTAssertEqual(try f.text(f.recovery.appendingPathComponent(name)), "old complete profile")
        XCTAssertFalse(try FileManager.default.contentsOfDirectory(atPath: f.root.path).contains { $0.hasPrefix("next-retained-") })
    }
    func testRetainedCanceledPreparationCleansOnlyItsNewCandidate() async throws {
        let f = try fixture(), store = try f.store()
        try store.stage(f.candidate, manifest: f.manifest)
        let name = try XCTUnwrap(store.pending()).previous
        XCTAssertEqual(try store.applyPending(), .applied)
        let support = f.support, cache = f.root
        let task = Task.detached {
            withUnsafeCurrentTask { $0?.cancel() }
            return try NextProfileRecovery(support: support).prepareRetained(name, cache: cache, appVersion: "0.1.34")
        }
        do { _ = try await task.value; XCTFail("Canceled snapshot must fail") }
        catch { XCTAssertTrue(error is CancellationError) }
        XCTAssertEqual(try f.text(f.support), "imported complete profile")
        XCTAssertEqual(try f.text(f.recovery.appendingPathComponent(name)), "old complete profile")
    }

}
