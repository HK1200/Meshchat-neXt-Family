// SPDX-License-Identifier: 0BSD
import Foundation
import UIKit
import UserNotifications
import XCTest

@MainActor
private final class TraceAlerts: NextAlertPosting {
    var fail = false
    var requests = 0
    var posted: [NextUnreadNotice] = []
    func authorization() async -> UNAuthorizationStatus { .authorized }
    func lockScreen() async -> UNNotificationSetting { .disabled }
    func requestAuthorization() async throws -> Bool { requests += 1; return true }
    func post(_ notice: NextUnreadNotice) async throws {
        if fail { throw NSError(domain: "Fixture", code: 1) }
        posted.append(notice)
    }
}

@MainActor
final class MessageAlertTraceTests: XCTestCase {
    private func folder() throws -> URL {
        let result = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: result, withIntermediateDirectories: true)
        return result
    }
    private func notice() -> NextUnreadNotice {
        NextUnreadNotice(id: 1, hash: String(repeating: "a", count: 64), peer: String(repeating: "b", count: 32))
    }
    private func read(_ file: URL) throws -> [NextMessageAlertTrace.Entry] {
        try JSONDecoder().decode([NextMessageAlertTrace.Entry].self, from: Data(contentsOf: file))
    }
    func testActualPostFailureAndRetryHaveSeparateTimingsAndPermissionState() async throws {
        let root = try folder(), suite = "next-alert-timing." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { try? FileManager.default.removeItem(at: root); defaults.removePersistentDomain(forName: suite) }
        let file = root.appendingPathComponent("trace.json")
        var now = 100.0
        let trace = NextMessageAlertTrace(file: file, clock: { now })
        let center = TraceAlerts(); center.fail = true
        let alerts = NextMessageAlerts(center: center, defaults: defaults, trace: trace)
        await alerts.publish([notice()], appActive: false)
        XCTAssertFalse((defaults.stringArray(forKey: "next.notifiedMessageIDs.v1") ?? []).contains(notice().hash))
        now = 140; center.fail = false
        await alerts.publish([notice()], appActive: false)
        let rows = try read(file)
        XCTAssertEqual(rows.filter { $0.event == .attempt }.count, 2)
        XCTAssertEqual(rows.filter { $0.event == .rejected }.map(\.recordedAt), [100])
        XCTAssertEqual(rows.filter { $0.event == .accepted }.map(\.recordedAt), [140])
        XCTAssertEqual(rows.first { $0.event == .settings }?.policy?.lockScreen, UNNotificationSetting.disabled.rawValue)
        XCTAssertEqual(rows.filter { $0.event == .accepted }.map(\.hash), [notice().hash])
        XCTAssertEqual(defaults.stringArray(forKey: "next.notifiedMessageIDs.v1"), [notice().hash])
        XCTAssertEqual(center.requests, 0)
    }
    func testTraceSurvivesReopenBoundsHistoryAndStoresOnlyValidatedMetadata() throws {
        let root = try folder(); defer { try? FileManager.default.removeItem(at: root) }
        let file = root.appendingPathComponent("trace.json")
        var now = 100.0
        let trace = NextMessageAlertTrace(file: file, clock: { now })
        trace.record(.refreshFailed, errorCode: 1)
        now += 1; trace.record(.refreshFailed, errorCode: 1)
        XCTAssertEqual(try read(file).count, 1)
        for index in 1...100 {
            now += 31
            let tail = String(index, radix: 16)
            trace.record(.accepted, hash: String(repeating: "0", count: 64-tail.count) + tail)
        }
        XCTAssertEqual(try read(file).count, 80)
        now += 31
        let restored = NextMessageAlertTrace(file: file, clock: { now })
        restored.record(.response, hash: "do not save this private input")
        let rows = try read(file)
        XCTAssertEqual(rows.count, 80); XCTAssertEqual(rows.last?.event, .response)
        XCTAssertNil(rows.last?.hash)
        XCTAssertFalse(try String(contentsOf: file, encoding: .utf8).contains("do not save"))
        let permissions = try FileManager.default.attributesOfItem(atPath: file.path)[.posixPermissions] as? NSNumber
        XCTAssertEqual((permissions?.intValue ?? 0) & 0o777, 0o600)
        XCTAssertTrue(try file.resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup == true)
    }
    func testOversizedOrMalformedOldTraceDoesNotPreventCurrentRecording() throws {
        let root = try folder(); defer { try? FileManager.default.removeItem(at: root) }
        let badMetadata = Data(#"[{"event":"accepted","recordedAt":1,"hash":"private body"}]"#.utf8)
        for (index, data) in [Data(repeating: 120, count: 70_000), Data("invalid json".utf8), badMetadata].enumerated() {
            let file = root.appendingPathComponent("trace-\(index).json")
            try data.write(to: file)
            let trace = NextMessageAlertTrace(file: file)
            trace.record(.settings, policy: NextMessageAlertPolicy(authorization: .authorized, lockScreen: .enabled))
            let rows = try read(file)
            XCTAssertEqual(rows.count, 1); XCTAssertEqual(rows.first?.event, .settings)
        }
    }
    func testDiagnosticWriteFailureCannotLoseASuccessfulNotification() async throws {
        let root = try folder(), suite = "next-alert-no-disk." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { try? FileManager.default.removeItem(at: root); defaults.removePersistentDomain(forName: suite) }
        let center = TraceAlerts()
        let trace = NextMessageAlertTrace(file: root) // Writing over a directory must fail harmlessly.
        let alerts = NextMessageAlerts(center: center, defaults: defaults, trace: trace)
        await alerts.publish([notice()], appActive: false)
        XCTAssertEqual(center.posted, [notice()])
        XCTAssertEqual(defaults.stringArray(forKey: "next.notifiedMessageIDs.v1"), [notice().hash])
        XCTAssertEqual(center.requests, 0)
    }
}
