import XCTest
import UserNotifications
@testable import FamilyLive

@MainActor
final class FamilyNotificationCompletionTests: XCTestCase {
    func testBackgroundNotificationTapOpensItsContactBeforeMainThreadCompletion() async {
        let notifications = FamilyNotifications()
        var opened = false
        notifications.openMessage = { contactID, messageID in
            XCTAssertTrue(Thread.isMainThread)
            XCTAssertEqual(contactID, 73)
            XCTAssertEqual(messageID, "private-message-fixture")
            opened = true
        }
        let completed = expectation(description: "Main-thread notification completion")
        completed.assertForOverFulfill = true
        DispatchQueue.global().async {
            XCTAssertFalse(Thread.isMainThread)
            notifications.completeNotificationResponse(action: UNNotificationDefaultActionIdentifier,
                contactID: 73, messageID: "private-message-fixture") {
                XCTAssertTrue(Thread.isMainThread)
                MainActor.assumeIsolated { XCTAssertTrue(opened) }
                completed.fulfill()
            }
        }
        await fulfillment(of: [completed], timeout: 3)
    }

    func testColdNotificationRouteIsRetainedUntilTheScreenInstallsItsHandler() async {
        let notifications = FamilyNotifications()
        let completed = expectation(description: "Cold notification completion")
        DispatchQueue.global().async {
            notifications.completeNotificationResponse(action: UNNotificationDefaultActionIdentifier,
                contactID: 74, messageID: "cold-message-fixture") {
                XCTAssertTrue(Thread.isMainThread)
                completed.fulfill()
            }
        }
        await fulfillment(of: [completed], timeout: 3)
        var received: [Int] = []
        notifications.openMessage = { contactID, messageID in
            XCTAssertTrue(Thread.isMainThread)
            XCTAssertEqual(messageID, "cold-message-fixture")
            received.append(contactID)
        }
        XCTAssertEqual(received, [74])
        notifications.openMessage = { _, _ in XCTFail("The queued route must be consumed only once") }
    }

    func testIgnoredOrInvalidNotificationActionsStillCompleteOnceOnMainThread() async {
        let notifications = FamilyNotifications()
        notifications.openMessage = { _, _ in XCTFail("Invalid notification must not open a chat") }
        let cases: [(String, Int?)] = [(UNNotificationDismissActionIdentifier, 73),
            (UNNotificationDefaultActionIdentifier, nil), (UNNotificationDefaultActionIdentifier, -1)]
        let completed = cases.indices.map { index in
            let item = expectation(description: "Ignored completion \(index)")
            item.assertForOverFulfill = true
            return item
        }
        for (index, value) in cases.enumerated() {
            DispatchQueue.global().async {
                notifications.completeNotificationResponse(action: value.0, contactID: value.1,
                    messageID: "ignored-message-fixture") {
                    XCTAssertTrue(Thread.isMainThread)
                    completed[index].fulfill()
                }
            }
        }
        await fulfillment(of: completed, timeout: 3)
    }
}
