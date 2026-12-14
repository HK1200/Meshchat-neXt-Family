import XCTest
import UIKit
import SwiftUI
import UserNotifications
import SQLite3
@testable import NextRuntimeProbe

@MainActor
private final class FakeNextAlerts: NextAlertPosting {
    var status: UNAuthorizationStatus = .authorized
    var lockScreenStatus: UNNotificationSetting = .disabled
    func lockScreen() async -> UNNotificationSetting { lockScreenStatus }
    var requests = 0
    var attempts = 0
    var fail = false
    var posted: [NextUnreadNotice] = []
    func authorization() async -> UNAuthorizationStatus { status }
    func requestAuthorization() async throws -> Bool {
        requests += 1
        status = .authorized
        await Task.yield()
        return true
    }
    func post(_ notice: NextUnreadNotice) async throws {
        attempts += 1
        await Task.yield()
        if fail { throw NSError(domain: "Private test failure", code: 1) }
        posted.append(notice)
    }
}

final class MessageAlertTests: XCTestCase {
    @MainActor
    func testLockChecksExistingUnreadBeforeNextPollAndCoalescesRadioWake() async throws {
        let suite = "next-alert-background." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let center = FakeNextAlerts()
        let alerts = NextMessageAlerts(center: center, defaults: defaults)
        let pending = notice(85)
        await alerts.publish([pending], appActive: true)
        XCTAssertTrue(center.posted.isEmpty)

        var starts = 0, finishes = 0, reads = 0
        let wake = NextRuntimeProbe.FamilyRadioWake(begin: { _ in starts += 1; return 42 },
            end: { _ in finishes += 1 }, now: { 0 }, active: { false },
            refresh: {
                reads += 1
                await alerts.publish([pending], appActive: false)
            }, pause: { throw CancellationError() })
        let inbox = NextRuntimeProbe.FamilyRadioInbox(wake: wake, center: NotificationCenter())
        defer { inbox.stop() }
        let owner = NextRadioInboxOwner(inbox: inbox)
        owner.sceneChanged(.background, runtimeReady: true)
        XCTAssertEqual(starts, 1)
        inbox.restored()
        XCTAssertEqual(starts, 1)
        for _ in 0..<200 {
            if !wake.isRunning { break }
            try await Task.sleep(for: .milliseconds(5))
        }
        XCTAssertEqual(reads, 1)
        XCTAssertEqual(finishes, 1)
        XCTAssertFalse(wake.isRunning)
        await alerts.publish([pending], appActive: false)
        XCTAssertEqual(center.posted, [pending])
        XCTAssertEqual(center.requests, 0)
    }

    @MainActor
    func testInboxDoesNotWakeDuringSetupOrTransientInactivity() {
        var starts = 0
        let wake = NextRuntimeProbe.FamilyRadioWake(begin: { _ in starts += 1; return nil },
            end: { _ in XCTFail("No lease was granted") }, now: { 0 }, active: { false },
            refresh: { XCTFail("Unexpected inbox refresh") }, pause: {})
        let inbox = NextRuntimeProbe.FamilyRadioInbox(wake: wake, center: NotificationCenter())
        defer { inbox.stop() }
        let owner = NextRadioInboxOwner(inbox: inbox)
        owner.sceneChanged(.active, runtimeReady: true)
        owner.sceneChanged(.inactive, runtimeReady: true)
        owner.sceneChanged(.background, runtimeReady: false)
        XCTAssertEqual(starts, 0)
        owner.sceneChanged(.background, runtimeReady: true)
        XCTAssertEqual(starts, 1)
        XCTAssertFalse(wake.isRunning)
    }

    @MainActor
    func testCallAlertRestoreRunsAtApplicationLaunchWithoutRequestingMessagePermissions() throws {
        let suite = "next-alert-launch-test." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let center = FakeNextAlerts()
        let alerts = NextMessageAlerts(center: center, defaults: defaults)
        var restored = 0
        alerts.callAlertsLaunch = { restored += 1 }
        XCTAssertEqual(restored, 0)
        XCTAssertTrue(alerts.application(UIApplication.shared, didFinishLaunchingWithOptions: nil))
        XCTAssertEqual(restored, 1)
        XCTAssertEqual(center.requests, 0)
        XCTAssertTrue(center.posted.isEmpty)
    }

    @MainActor
    func testReticulumCounterFloorSurvivesReopenAndNeverUsesTheMeshCoreBaseline() async throws {
        let suite = "next-alert-floor-test." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let center = FakeNextAlerts()
        center.status = .notDetermined
        let alerts = NextMessageAlerts(center: center, defaults: defaults)
        XCTAssertEqual(alerts.reticulumBaselineID, 0)
        try await alerts.authorize(existing: [notice(9)])
        defaults.set(80, forKey: "next.meshcoreNotificationBaselineID.v1")
        XCTAssertEqual(alerts.reticulumBaselineID, 9)
        let reopened = NextMessageAlerts(center: center, defaults: defaults)
        XCTAssertEqual(reopened.reticulumBaselineID, 9)
        defaults.set(Int.max, forKey: "next.notificationBaselineID.v1")
        XCTAssertEqual(reopened.reticulumBaselineID, 9_000_000_000_000_000)
        defaults.set(-1, forKey: "next.notificationBaselineID.v1")
        XCTAssertEqual(reopened.reticulumBaselineID, 0)
    }

    @MainActor
    func testRestoredHistorySkipsOldAlertsAndStillPostsNewMessagesOnBothServices() async throws {
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: folder.appendingPathComponent("meshcore"), withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: folder) }
        func database(_ path: URL, _ sql: String) throws {
            var db: OpaquePointer?
            guard sqlite3_open(path.path, &db) == SQLITE_OK, let db else { throw CocoaError(.fileReadCorruptFile) }
            defer { sqlite3_close_v2(db) }
            XCTAssertEqual(sqlite3_exec(db, sql, nil, nil, nil), SQLITE_OK)
        }
        try database(folder.appendingPathComponent("messages-restored.sqlite3"), "CREATE TABLE messages(id INTEGER PRIMARY KEY); INSERT INTO messages VALUES(2);")
        try database(folder.appendingPathComponent("meshcore/native-alerts.sqlite3"), "CREATE TABLE notices(sequence INTEGER PRIMARY KEY); INSERT INTO notices VALUES(3);")
        let suite = "next-alert-restored." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite)); defer { defaults.removePersistentDomain(forName: suite) }
        defaults.set(900, forKey: "next.notificationBaselineID.v1")
        defaults.set(900, forKey: "next.meshcoreNotificationBaselineID.v1")
        defaults.set([notice(3).hash], forKey: "next.notifiedMessageIDs.v1")
        let center = FakeNextAlerts(), alerts = NextMessageAlerts(center: center, defaults: defaults)
        try NextProfileNotificationBaselines.seed(folder, defaults: defaults)
        let oldMesh = NextUnreadNotice(id: 3, hash: String(repeating: "a", count: 64), peer: String(repeating: "c", count: 32), meshcoreKey: "meshcore-" + String(repeating: "b", count: 64))
        let newMesh = NextUnreadNotice(id: 4, hash: String(repeating: "b", count: 64), peer: oldMesh.peer, meshcoreKey: oldMesh.meshcoreKey)
        await alerts.publish([notice(2), notice(3), oldMesh, newMesh], appActive: false)
        XCTAssertEqual(center.posted, [notice(3), newMesh])
        XCTAssertEqual(alerts.reticulumBaselineID, 2)
        XCTAssertEqual(center.requests, 0)
    }

    private func notice(_ id: Int, peer: String = String(repeating: "a", count: 32)) -> NextUnreadNotice {
        let hex = String(id, radix: 16)
        return NextUnreadNotice(id: id, hash: String(repeating: "0", count: 64 - hex.count) + hex, peer: peer)
    }

    @MainActor
    func testAuthorizationDoesNotClaimThatLockScreenAlertsAreEnabled() async throws {
        let suite = "next-alert-test." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let center = FakeNextAlerts()
        let alerts = NextMessageAlerts(center: center, defaults: defaults)
        await alerts.refreshAuthorization()
        XCTAssertTrue(alerts.enabled)
        XCTAssertEqual(alerts.lockScreenSetting, .disabled)
        XCTAssertEqual(center.requests, 0)
        center.lockScreenStatus = .enabled
        await alerts.refreshAuthorization()
        XCTAssertEqual(alerts.lockScreenSetting, .enabled)
        XCTAssertEqual(center.requests, 0)
    }

    @MainActor
    func testVisibleAndDeniedAppsDoNotPostOrRequestPermissionAutomatically() async throws {
        let suite = "next-alert-test." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let center = FakeNextAlerts()
        let alerts = NextMessageAlerts(center: center, defaults: defaults)
        await alerts.publish([notice(1)], appActive: true)
        center.status = .denied
        await alerts.publish([notice(2)], appActive: false)
        XCTAssertTrue(center.posted.isEmpty)
        XCTAssertEqual(center.requests, 0)
    }

    @MainActor
    func testFirstPermissionDoesNotReplayExistingOrDeletedOlderMessages() async throws {
        let suite = "next-alert-test." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let center = FakeNextAlerts()
        center.status = .notDetermined
        let alerts = NextMessageAlerts(center: center, defaults: defaults)
        try await alerts.authorize(existing: [notice(3)])
        await alerts.publish([notice(2), notice(3), notice(4)], appActive: false)
        XCTAssertEqual(center.requests, 1)
        XCTAssertEqual(center.posted, [notice(4)])
        let reopened = NextMessageAlerts(center: center, defaults: defaults)
        await reopened.publish([notice(4), notice(5)], appActive: false)
        XCTAssertEqual(center.posted, [notice(4), notice(5)])
    }

    @MainActor
    func testRefreshDuringPermissionPromptDoesNotAlertBaselineMessages() async throws {
        let suite = "next-alert-test." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let center = FakeNextAlerts()
        center.status = .notDetermined
        let alerts = NextMessageAlerts(center: center, defaults: defaults)
        async let enabling: Void = alerts.authorize(existing: [notice(1)])
        async let refreshing: Void = alerts.publish([notice(1)], appActive: false)
        _ = try await (enabling, refreshing)
        XCTAssertTrue(center.posted.isEmpty)
    }

    @MainActor
    func testOSFailureIsRetriedAndRepeatedRefreshDoesNotDuplicate() async throws {
        let suite = "next-alert-test." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let center = FakeNextAlerts()
        let alerts = NextMessageAlerts(center: center, defaults: defaults)
        center.fail = true
        await alerts.publish([notice(1)], appActive: false)
        center.fail = false
        await alerts.publish([notice(1)], appActive: false)
        await alerts.publish([notice(1)], appActive: false)
        XCTAssertEqual(center.attempts, 2)
        XCTAssertEqual(center.posted, [notice(1)])
    }

    @MainActor
    func testConcurrentRefreshesAreCoalesced() async throws {
        let suite = "next-alert-test." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let center = FakeNextAlerts()
        let alerts = NextMessageAlerts(center: center, defaults: defaults)
        async let first: Void = alerts.publish([notice(1)], appActive: false)
        async let second: Void = alerts.publish([notice(1)], appActive: false)
        _ = await (first, second)
        XCTAssertEqual(center.posted, [notice(1)])
    }

    @MainActor
    func testOnlyExactMessageAndContactIdentifiersCanOpenAConversation() throws {
        let suite = "next-alert-test." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let alerts = NextMessageAlerts(center: FakeNextAlerts(), defaults: defaults)
        alerts.routeMessage(hash: notice(1).hash, peer: "https://example.invalid")
        XCTAssertNil(alerts.requestedAddress)
        alerts.routeMessage(hash: notice(1).hash, peer: notice(1).peer + "\n")
        XCTAssertNil(alerts.requestedAddress)
        alerts.routeMessage(hash: "invalid", peer: notice(1).peer)
        XCTAssertNil(alerts.requestedAddress)
        alerts.routeMessage(hash: notice(1).hash, peer: notice(1).peer)
        XCTAssertEqual(alerts.requestedAddress, notice(1).peer)
        alerts.consumedRoute()
        XCTAssertNil(alerts.requestedAddress)
    }
    @MainActor
    func testMeshCoreAndReticulumPermissionBaselinesStayIndependent() async throws {
        let suite = "next-alert-test." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let center = FakeNextAlerts()
        center.status = .notDetermined
        let alerts = NextMessageAlerts(center: center, defaults: defaults)
        let key = "meshcore-" + String(repeating: "a", count: 64)
        let existing = NextUnreadNotice(id: 900, hash: String(repeating: "b", count: 64),
                                        peer: String(repeating: "c", count: 32), meshcoreKey: key)
        try await alerts.authorize(existing: [notice(1), existing])
        let fresh = NextUnreadNotice(id: 901, hash: String(repeating: "d", count: 64),
                                     peer: existing.peer, meshcoreKey: key)
        await alerts.publish([existing, fresh, notice(2)], appActive: false)
        XCTAssertEqual(center.posted, [fresh, notice(2)])
        await alerts.publish([fresh, notice(2)], appActive: false)
        XCTAssertEqual(center.posted.count, 2)
    }

    @MainActor
    func testMeshCoreNotificationKeysCannotBecomeArbitraryRoutes() throws {
        let suite = "next-alert-test." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let alerts = NextMessageAlerts(center: FakeNextAlerts(), defaults: defaults)
        alerts.routeMessage(hash: notice(1).hash, peer: notice(1).peer, meshcoreKey: "https://example.invalid")
        XCTAssertNil(alerts.requestedMeshCoreKey)
        let key = "meshcore-" + String(repeating: "a", count: 64)
        alerts.routeMessage(hash: notice(1).hash, peer: notice(1).peer, meshcoreKey: key)
        XCTAssertNil(alerts.requestedAddress)
        XCTAssertEqual(alerts.requestedMeshCoreKey, key)
        alerts.consumedRoute()
        XCTAssertNil(alerts.requestedMeshCoreKey)
    }

    func testMeshCoreConversationTargetsAreStrictlyValidated() {
        let owner = String(repeating: "a", count: 64)
        let peer = String(repeating: "b", count: 64)
        let target = NextMeshCoreAlertTarget(owner: owner, target: peer, kind: "direct", radio_id: "default")
        XCTAssertEqual(target.fragment, "/messages?meshcore=" + peer + "&meshcoreRadio=default")
        XCTAssertNil(NextMeshCoreAlertTarget(owner: owner, target: peer + "\n", kind: "direct", radio_id: nil).fragment)
        XCTAssertNil(NextMeshCoreAlertTarget(owner: owner, target: peer, kind: "direct", radio_id: "default&other=1").fragment)
        XCTAssertNil(NextMeshCoreAlertTarget(owner: owner, target: peer, kind: "unknown", radio_id: nil).fragment)
    }

    @MainActor
    func testNotificationTapCompletesOnMainThreadAfterOpeningMeshCoreRoute() async throws {
        let suite = "next-alert-completion." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let alerts = NextMessageAlerts(center: FakeNextAlerts(), defaults: defaults)
        let hash = String(repeating: "a", count: 64), peer = String(repeating: "b", count: 32)
        let key = "meshcore-" + String(repeating: "c", count: 64)
        let done = expectation(description: "Original delegate completion on main thread")
        done.assertForOverFulfill = true
        DispatchQueue.global(qos: .userInitiated).async {
            XCTAssertFalse(Thread.isMainThread)
            alerts.completeNotificationResponse(action: UNNotificationDefaultActionIdentifier,
                isPush: false, hash: hash, peer: peer, meshcoreKey: key) {
                XCTAssertTrue(Thread.isMainThread)
                MainActor.assumeIsolated {
                    XCTAssertEqual(alerts.requestedMeshCoreKey, key)
                    XCTAssertNil(alerts.requestedAddress)
                }
                done.fulfill()
            }
        }
        await fulfillment(of: [done], timeout: 3)
    }

    @MainActor
    func testIgnoredAndMalformedNotificationTapsStillCompleteOnceOnMainThread() async throws {
        let suite = "next-alert-ignored-completion." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let alerts = NextMessageAlerts(center: FakeNextAlerts(), defaults: defaults)
        let actions = [UNNotificationDismissActionIdentifier, UNNotificationDefaultActionIdentifier,
                       UNNotificationDefaultActionIdentifier, UNNotificationDefaultActionIdentifier]
        let completed = actions.enumerated().map { index, _ in
            let item = expectation(description: "Notification completion \(index)")
            item.assertForOverFulfill = true
            return item
        }
        for (index, action) in actions.enumerated() {
            DispatchQueue.global().async {
                alerts.completeNotificationResponse(action: action, isPush: index == 3,
                    hash: nil, peer: nil, meshcoreKey: nil, malformedMeshCoreKey: index == 2) {
                    XCTAssertTrue(Thread.isMainThread)
                    MainActor.assumeIsolated {
                        XCTAssertNil(alerts.requestedAddress)
                        XCTAssertNil(alerts.requestedMeshCoreKey)
                    }
                    completed[index].fulfill()
                }
            }
        }
        await fulfillment(of: completed, timeout: 3)
    }

    func testMeshCoreAlertLookupKeepsTransientAndMalformedResponsesPending() {
        let absent = Data(#"{"result":null}"#.utf8)
        XCTAssertEqual(NextMeshCoreAlertLookup.response(status: 200, data: absent), .unavailable)
        XCTAssertEqual(NextMeshCoreAlertLookup.response(status: 404, data: Data()), .unavailable)
        for status in [0, 401, 403, 408, 429, 500, 502, 503] {
            XCTAssertEqual(NextMeshCoreAlertLookup.response(status: status, data: absent), .retry)
        }
        for raw in ["", "{}", "[]", #"{"result":{"owner":"invalid"}}"#] {
            XCTAssertEqual(NextMeshCoreAlertLookup.response(status: 200, data: Data(raw.utf8)), .retry)
        }
    }

    func testMeshCoreAlertLookupResolvesOnlyValidatedSavedRadioDestinations() throws {
        let owner = String(repeating: "a", count: 64), target = String(repeating: "b", count: 64)
        let data = try JSONSerialization.data(withJSONObject: ["result": ["owner": owner,
            "target": target, "kind": "direct", "radio_id": "default"]])
        XCTAssertEqual(NextMeshCoreAlertLookup.response(status: 200, data: data),
                       .destination("/messages?meshcore=" + target + "&meshcoreRadio=default"))
        let invalid = try JSONSerialization.data(withJSONObject: ["result": ["owner": owner,
            "target": target, "kind": "direct", "radio_id": "default&other=1"]])
        XCTAssertEqual(NextMeshCoreAlertLookup.response(status: 200, data: invalid), .retry)
    }

    @MainActor
    func testForegroundMessagePresentationKeepsBannerSoundAndNotificationCenterEntry() async throws {
        let suite = "next-alert-presentation." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let center = FakeNextAlerts()
        let alerts = NextMessageAlerts(center: center, defaults: defaults)
        let result = alerts.presentationOptions(isPush: false)
        XCTAssertEqual(result, [.banner, .list, .sound])
        XCTAssertEqual(center.requests, 0)
        XCTAssertTrue(center.posted.isEmpty)
    }

    @MainActor
    func testForegroundUnconfiguredPushStillHasNoPresentationOrMailboxRequest() throws {
        let suite = "next-alert-no-push-presentation." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let center = FakeNextAlerts(), alerts = NextMessageAlerts(center: center, defaults: defaults)
        XCTAssertTrue(alerts.presentationOptions(isPush: true).isEmpty)
        XCTAssertFalse(alerts.mailboxSyncRequested)
        XCTAssertFalse(alerts.mailboxInboxRequested)
        XCTAssertEqual(center.requests, 0)
        XCTAssertTrue(center.posted.isEmpty)
    }

}
