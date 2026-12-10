import Foundation
import XCTest
@testable import FamilyLive

final class FamilyRuntimeDiagnosticsTests: XCTestCase {
    func testInactivePolicyNeverSuggestsThatLocationIsBeingAcquiredOrDelivered() {
        XCTAssertNil(FamilyLocationCaptureStatus(phase: .captured, sampleAt: 1_000)
            .message(active: false, hasFreshFix: true, connectionAvailable: true))
    }

    func testFreshNativeFixWithoutBackendAcceptanceDoesNotClaimItIsAvailable() {
        let value = FamilyLocationCaptureStatus.sample(at: 1_000, accuracy: 10, now: 1_001)
        XCTAssertEqual(value.phase, .captured)
        XCTAssertEqual(value.message(active: true, hasFreshFix: false, connectionAvailable: true), "Waiting for a fresh location…")
    }

    func testAcceptedFixWaitsForConnectionWithoutClaimingDelivery() {
        let value = FamilyLocationCaptureStatus.sample(at: 1_000, accuracy: 10, now: 1_001)
        XCTAssertEqual(value.message(active: true, hasFreshFix: true, connectionAvailable: false), "Location is ready. Waiting for a connection.")
        XCTAssertEqual(value.message(active: true, hasFreshFix: true, connectionAvailable: true), "A current location is available for approved contacts.")
    }

    func testStaleAndUnboundedFutureFixesAreNotPresentedAsFresh() {
        for value in [879.9, 1_300.1, Double.nan, Double.infinity, -Double.infinity] {
            XCTAssertEqual(FamilyLocationCaptureStatus.sample(at: value, accuracy: 10, now: 1_000).phase, .waiting)
        }
        XCTAssertEqual(FamilyLocationCaptureStatus.sample(at: 880, accuracy: 10, now: 1_000).phase, .captured)
        XCTAssertEqual(FamilyLocationCaptureStatus.sample(at: 1_300, accuracy: 10, now: 1_000).phase, .captured)
    }

    func testCoarseAndInvalidAccuracyAskForABetterFixWithoutChangingPolicy() {
        for value in [-1.0, 655.36, Double.nan, Double.infinity] {
            XCTAssertEqual(FamilyLocationCaptureStatus.sample(at: 1_000, accuracy: value, now: 1_000).phase, .coarse)
        }
        XCTAssertEqual(FamilyLocationCaptureStatus.sample(at: 1_000, accuracy: 655.35, now: 1_000).phase, .captured)
        XCTAssertTrue(FamilyLocationCaptureStatus(phase: .coarse).message(active: true, hasFreshFix: false, connectionAvailable: true)?.contains("Precise Location") == true)
    }

    func testPermissionAndTemporaryNetworkFailuresHaveSpecificRecoveryText() {
        let denied = FamilyLocationCaptureStatus(phase: .permissionDenied, errorCode: 1)
        XCTAssertTrue(denied.message(active: true, hasFreshFix: false, connectionAvailable: true)?.contains("Permission checkup") == true)
        XCTAssertTrue(FamilyLocationCaptureStatus(phase: .network).message(active: true, hasFreshFix: false, connectionAvailable: true)?.contains("network connection") == true)
        XCTAssertTrue(FamilyLocationCaptureStatus(phase: .unavailable).message(active: true, hasFreshFix: false, connectionAvailable: true)?.contains("try again") == true)
    }

    @MainActor
    private func state(_ index: Int = 0) -> FamilyRuntimeDiagnostics.State {
        .init(foreground: index.isMultiple(of: 2), tcpOnline: false, rnodeEnabled: true,
              rnodeOnline: false, rnodeConnecting: true, rnodeError: .timeout,
              meshcoreEnabled: true, meshcoreOnline: false, meshcoreError: .none,
              sharingActive: true, backgroundSharing: true, hasFreshFix: false,
              capture: .init(phase: .waiting))
    }

    @MainActor
    private func withFile(_ body: (URL) throws -> Void) throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: root) }
        try body(root.appendingPathComponent("native-runtime-diagnostics.json"))
    }

    @MainActor
    func testLocalHistoryIsBoundedAndRepeatedHeartbeatsDoNotGrowIt() throws {
        try withFile { file in
            let log = FamilyRuntimeDiagnostics(file: file, now: { 1_000 }, process: 1)
            for index in 0..<100 { XCTAssertTrue(log.record(state(index))) }
            let original = try Data(contentsOf: file)
            for _ in 0..<100 { XCTAssertTrue(log.record(state(99))) }
            XCTAssertEqual(try Data(contentsOf: file), original)
            let json = try XCTUnwrap(JSONSerialization.jsonObject(with: original) as? [String: Any])
            XCTAssertEqual((json["entries"] as? [Any])?.count, FamilyRuntimeDiagnostics.maximumEntries)
            XCTAssertLessThanOrEqual(original.count, FamilyRuntimeDiagnostics.maximumBytes)
        }
    }

    @MainActor
    func testColdStartKeepsPreviousEvidenceAndAddsANewProcessMarker() throws {
        try withFile { file in
            XCTAssertTrue(FamilyRuntimeDiagnostics(file: file, now: { 1_000 }, process: 17).record(state()))
            XCTAssertTrue(FamilyRuntimeDiagnostics(file: file, now: { 2_000 }, process: 18).record(state()))
            let json = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(contentsOf: file)) as? [String: Any])
            let rows = try XCTUnwrap(json["entries"] as? [[String: Any]])
            XCTAssertEqual(rows.count, 2)
            XCTAssertEqual(rows.map { $0["process"] as? Int }, [17, 18])
            XCTAssertEqual(rows.map { $0["launchEpoch"] as? Double }, [1_000, 2_000])
        }
    }

    @MainActor
    func testUnknownFieldsAndErrorTextCannotBeReexportedFromAnOldReport() throws {
        try withFile { file in
            let log = FamilyRuntimeDiagnostics(file: file, now: { 1_000 }, process: 1)
            XCTAssertTrue(log.record(state()))
            var json = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(contentsOf: file)) as? [String: Any])
            json["private-message"] = "PRIVATE-SENTINEL"
            json["latitude"] = "PRIVATE-SENTINEL"
            try JSONSerialization.data(withJSONObject: json).write(to: file)
            let reopened = FamilyRuntimeDiagnostics(file: file, now: { 2_000 }, process: 2)
            XCTAssertTrue(reopened.record(state(1)))
            let result = String(decoding: try Data(contentsOf: file), as: UTF8.self)
            XCTAssertFalse(result.contains("PRIVATE-SENTINEL"))
            XCTAssertFalse(result.contains("latitude"))
            XCTAssertFalse(result.contains("private-message"))
            XCTAssertEqual(FamilyRuntimeDiagnostics.RadioError.classify("Bluetooth connection timed out PRIVATE-SENTINEL"), .timeout)
            XCTAssertEqual(FamilyRuntimeDiagnostics.RadioError.classify("PRIVATE-SENTINEL"), .other)
        }
    }

    @MainActor
    func testMalformedAndOversizeReportsAreReplacedWithBoundedTypedEvidence() throws {
        try withFile { file in
            for original in [Data("not JSON".utf8), Data(repeating: 65, count: FamilyRuntimeDiagnostics.maximumBytes + 1)] {
                try original.write(to: file)
                let log = FamilyRuntimeDiagnostics(file: file, now: { 1_000 }, process: 1)
                XCTAssertTrue(log.record(state()))
                let json = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(contentsOf: file)) as? [String: Any])
                XCTAssertEqual((json["entries"] as? [Any])?.count, 1)
            }
        }
    }

    @MainActor
    func testAnUnwritableReportDoesNotCreateRuntimeOrSettingsDirectories() throws {
        try withFile { file in
            let missing = file.deletingLastPathComponent().appendingPathComponent("not-created/report.json")
            let log = FamilyRuntimeDiagnostics(file: missing, now: { 1_000 }, process: 1)
            XCTAssertFalse(log.record(state()))
            XCTAssertFalse(FileManager.default.fileExists(atPath: missing.deletingLastPathComponent().path))
        }
    }

    @MainActor
    func testNonfiniteDiagnosticsAreRejectedWithoutLosingPreviousEvidence() throws {
        try withFile { file in
            let log = FamilyRuntimeDiagnostics(file: file, now: { 1_000 }, process: 1)
            XCTAssertTrue(log.record(state()))
            let original = try Data(contentsOf: file)
            let invalid = FamilyRuntimeDiagnostics(file: file, now: { Double.nan }, process: 2)
            XCTAssertFalse(invalid.record(state()))
            XCTAssertEqual(try Data(contentsOf: file), original)
        }
    }
}
