import Foundation
import XCTest
@testable import FamilyLive

final class FamilyRoomPostingTests: XCTestCase {
    func testRetryMarkerDecodesWithoutChangingOlderReplies() throws {
        let old = try JSONDecoder().decode(FamilyReply.self, from: Data(#"{"ok":false,"error":"offline"}"#.utf8))
        XCTAssertNil(old.retryable)
        let current = try JSONDecoder().decode(FamilyReply.self, from: Data(
            #"{"ok":false,"error":"reconnecting","retryable":"reticulum-room-reconnect"}"#.utf8))
        XCTAssertEqual(current.retryable, "reticulum-room-reconnect")
    }

    @MainActor
    func testExplicitUnsentFailuresWaitAndAcceptOneSuccessfulPost() async throws {
        var attempts = 0
        let reply = try await FamilyRoomPosting.post(request: {
            attempts += 1
            if attempts < 3 { throw FamilyRoomPostFailure.reconnecting("reconnecting") }
            return try JSONDecoder().decode(FamilyReply.self, from: Data(#"{"ok":true}"#.utf8))
        }, now: { 0 }, pause: {})
        XCTAssertTrue(reply.ok)
        XCTAssertEqual(attempts, 3)
    }

    @MainActor
    func testUncertainFailureIsNotReplayed() async {
        var attempts = 0
        do {
            _ = try await FamilyRoomPosting.post(request: {
                attempts += 1
                throw NSError(domain: "Private room fixture", code: 1,
                              userInfo: [NSLocalizedDescriptionKey: "connection lost"])
            }, now: { 0 }, pause: {})
            XCTFail("An uncertain send must be reported")
        } catch {
            XCTAssertEqual(error.localizedDescription, "connection lost")
        }
        XCTAssertEqual(attempts, 1)
    }

    @MainActor
    func testDeadlinePreventsAnotherPostAfterExpiry() async {
        var attempts = 0
        var clock = 0.0
        do {
            _ = try await FamilyRoomPosting.post(request: {
                attempts += 1
                throw FamilyRoomPostFailure.reconnecting("reconnecting")
            }, now: { clock }, pause: { clock = 31 })
            XCTFail("The retry must be bounded")
        } catch {
            XCTAssertEqual(error.localizedDescription, "reconnecting")
        }
        XCTAssertEqual(attempts, 1)
    }

    @MainActor
    func testCancellationPreventsLaterPost() async {
        var attempts = 0
        let task = Task {
            try await FamilyRoomPosting.post(request: {
                attempts += 1
                throw FamilyRoomPostFailure.reconnecting("reconnecting")
            }, pause: { try await Task.sleep(nanoseconds: 1_000_000_000) })
        }
        let deadline = ProcessInfo.processInfo.systemUptime + 1
        while attempts == 0 && ProcessInfo.processInfo.systemUptime < deadline { await Task.yield() }
        XCTAssertEqual(attempts, 1)
        task.cancel()
        do { _ = try await task.value; XCTFail("Cancellation must stop the wait") }
        catch { XCTAssertTrue(error is CancellationError) }
        XCTAssertEqual(attempts, 1)
    }

    func testBindingAllowsNicknameChangesButPinsDestinationAndRoom() {
        let original = FamilyRoom(service: "reticulum", id: 1, name: "Private", key: "first",
                                  channel: "general", readOnly: false, hasPassword: true)
        let renamed = FamilyRoom(service: "reticulum", id: 1, name: "Renamed", key: "first",
                                 channel: "general", readOnly: false, hasPassword: true)
        let changed = FamilyRoom(service: "reticulum", id: 1, name: "Private", key: "second",
                                 channel: "general", readOnly: false, hasPassword: true)
        XCTAssertEqual(FamilyRoomPosting.expectedRoom(original), FamilyRoomPosting.expectedRoom(renamed))
        XCTAssertNotEqual(FamilyRoomPosting.expectedRoom(original), FamilyRoomPosting.expectedRoom(changed))
    }
}
