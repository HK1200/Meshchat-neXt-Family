import XCTest

@MainActor
final class WebViewDiagnosticsTests: XCTestCase {
    private func raw(_ changes: [String: Any] = [:]) throws -> String {
        var values: [String: Any] = ["ready": "complete", "appChildren": 2, "appWidth": 400, "appHeight": 600,
            "viewportWidth": 400, "viewportHeight": 600, "visibleControls": 2, "appVisible": true,
            "rootInert": false, "rootAriaHidden": false, "splashVisible": false, "resources": 0,
            "errors": ["TypeError"]]
        values.merge(changes) { _, new in new }
        return try XCTUnwrap(String(data: JSONSerialization.data(withJSONObject: values), encoding: .utf8))
    }
    func testReportProjectsOnlyKnownStructuralFieldsAndRejectsUnboundedValues() throws {
        let snapshot = try XCTUnwrap(NextWebViewDiagnostics.Snapshot.decode(raw(["content": "PRIVATE-MESSAGE", "token": "PRIVATE-SECRET"])))
        let encoded = try XCTUnwrap(String(data: JSONEncoder().encode(snapshot), encoding: .utf8))
        XCTAssertFalse(encoded.contains("PRIVATE"))
        let invalid: [[String: Any]] = [["ready": "PRIVATE-MESSAGE"], ["errors": ["PRIVATE-ERROR"]],
            ["resources": 100], ["appChildren": 10001], ["appWidth": -1], ["visibleControls": "PRIVATE"],
            ["errors": Array(repeating: "TypeError", count: 5)]]
        for changes in invalid {
            XCTAssertNil(NextWebViewDiagnostics.Snapshot.decode(try raw(changes)))
        }
        XCTAssertNil(NextWebViewDiagnostics.Snapshot.decode(String(repeating: "X", count: 4097)))
        XCTAssertNil(NextWebViewDiagnostics.Snapshot.decode(["ready": "complete"]))
    }
    func testLocalReportRetainsOnlyEightEntriesAndIsPrivate() throws {
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: directory) }
        let file = directory.appendingPathComponent("structural.json")
        let snapshot = try XCTUnwrap(NextWebViewDiagnostics.Snapshot.decode(raw()))
        for generation in 0..<20 {
            try NextWebViewDiagnostics.record(.init(phase: .foreground, generation: generation,
                snapshot: snapshot, evaluationFailed: false), at: file)
        }
        let entries = try JSONDecoder().decode([NextWebViewDiagnostics.Entry].self, from: Data(contentsOf: file))
        XCTAssertEqual(entries.map(\.generation), Array(12..<20))
        let attributes = try FileManager.default.attributesOfItem(atPath: file.path)
        XCTAssertEqual((attributes[.posixPermissions] as? NSNumber)?.intValue, 0o600)
        XCTAssertEqual(try file.resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup, true)
    }
    func testEachObservationHasItsOwnTimeAndLegacyEntriesCannotClaimFreshness() throws {
        let start = Date().timeIntervalSince1970
        let entry = NextWebViewDiagnostics.Entry(phase: .foreground, generation: 1,
            snapshot: nil, evaluationFailed: false, evaluationPending: true)
        let recorded = try XCTUnwrap(entry.recordedAt)
        XCTAssertGreaterThanOrEqual(recorded, start)
        XCTAssertLessThanOrEqual(recorded, Date().timeIntervalSince1970)
        let legacy = Data("{\"phase\":\"foreground\",\"generation\":1,\"evaluationFailed\":false,\"evaluationPending\":true}".utf8)
        let decoded = try JSONDecoder().decode(NextWebViewDiagnostics.Entry.self, from: legacy)
        XCTAssertNil(decoded.recordedAt, "An older record is not evidence of a fresh foreground render")
    }

}
