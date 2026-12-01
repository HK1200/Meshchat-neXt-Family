// SPDX-License-Identifier: 0BSD
import Combine
import XCTest
@testable import FamilyLive

@MainActor
final class FamilyStatePublicationTests: XCTestCase {
    private func reply(_ json: String) throws -> FamilyReply {
        try JSONDecoder().decode(FamilyReply.self, from: Data(json.utf8))
    }

    func testIdenticalDecodedHeartbeatsDoNotRepublishTheVisibleForm() throws {
        let model = FamilyModel(monitorNetwork: false)
        var values: [FamilyReply] = []
        let observer = model.$state.dropFirst().compactMap { $0 }.sink { values.append($0) }
        defer { observer.cancel() }
        let first = try reply(#"{"ok":true,"setupComplete":true,"contacts":[{"id":1,"name":"Mom","addresses":{"lxmf":"abc"}}],"tcpOnline":false}"#)
        let reordered = try reply(#"{"contacts":[{"addresses":{"lxmf":"abc"},"name":"Mom","id":1}],"setupComplete":true,"ok":true,"tcpOnline":false}"#)
        model.publishSnapshot(first)
        for _ in 0..<20 { model.publishSnapshot(reordered) }
        XCTAssertEqual(values, [first])
        XCTAssertEqual(model.state, reordered)
    }

    func testContactAndLocationApprovalRevocationsAlwaysReachTheScreen() throws {
        let model = FamilyModel(monitorNetwork: false)
        var values: [FamilyReply] = []
        let observer = model.$state.dropFirst().compactMap { $0 }.sink { values.append($0) }
        defer { observer.cancel() }
        let approved = try reply(#"{"ok":true,"contacts":[{"id":1,"name":"Mom","addresses":{"lxmf":"abc"}}],"location":{"mapEnabled":true,"userControls":false,"active":true,"contactIds":[1],"locations":{}}}"#)
        let revoked = try reply(#"{"ok":true,"contacts":[],"location":{"mapEnabled":true,"userControls":false,"active":true,"contactIds":[1],"locations":{}}}"#)
        let stopped = try reply(#"{"ok":true,"contacts":[],"location":{"mapEnabled":true,"userControls":false,"active":false,"contactIds":[],"locations":{}}}"#)
        for snapshot in [approved, revoked, stopped] { model.publishSnapshot(snapshot) }
        XCTAssertEqual(values, [approved, revoked, stopped])
        XCTAssertEqual(model.state?.contacts?.count, 0)
        XCTAssertEqual(model.state?.location?.active, false)
    }

    func testIncomingMessagesReadStateAndCallChangesAreNeverDeduplicated() throws {
        let model = FamilyModel(monitorNetwork: false)
        var values: [FamilyReply] = []
        let observer = model.$state.dropFirst().compactMap { $0 }.sink { values.append($0) }
        defer { observer.cancel() }
        let incoming = try reply(#"{"ok":true,"messages":{"1":[{"id":"one","text":"hello","status":"Received","incoming":true,"read":false}]}}"#)
        let read = try reply(#"{"ok":true,"messages":{"1":[{"id":"one","text":"hello","status":"Received","incoming":true,"read":true}]}}"#)
        let ringing = try reply(#"{"ok":true,"voice":{"enabled":true,"ready":true,"call_state":"incoming","call_id":"call-one","caller_name":"Mom","muted":false,"profile":"Medium"}}"#)
        let connected = try reply(#"{"ok":true,"voice":{"enabled":true,"ready":true,"call_state":"connected","call_id":"call-one","caller_name":"Mom","muted":false,"profile":"Medium"}}"#)
        let changed = try reply(#"{"ok":true,"voice":{"enabled":true,"ready":true,"call_state":"connected","call_id":"call-one","caller_name":"Mom","muted":true,"profile":"Low"}}"#)
        for snapshot in [incoming, read, ringing, connected, changed] { model.publishSnapshot(snapshot) }
        XCTAssertEqual(values, [incoming, read, ringing, connected, changed])
    }

    func testConnectionEpochAndRadioBatteryChangesAreVisible() throws {
        let model = FamilyModel(monitorNetwork: false)
        var values: [FamilyReply] = []
        let observer = model.$state.dropFirst().compactMap { $0 }.sink { values.append($0) }
        defer { observer.cancel() }
        let before = try reply(#"{"ok":true,"tcpSession":"test:1","rnodeRuntime":{"online":true,"connecting":false,"error":"","battery":{"percent":75,"state":"discharging"}}}"#)
        let reconnect = try reply(#"{"ok":true,"tcpSession":"test:2","rnodeRuntime":{"online":true,"connecting":false,"error":"","battery":{"percent":75,"state":"discharging"}}}"#)
        let battery = try reply(#"{"ok":true,"tcpSession":"test:2","rnodeRuntime":{"online":true,"connecting":false,"error":"","battery":{"percent":74,"state":"charging"}}}"#)
        for snapshot in [before, reconnect, battery] { model.publishSnapshot(snapshot) }
        XCTAssertEqual(values, [before, reconnect, battery])
        XCTAssertEqual(model.state?.rnodeRuntime?.battery?.percent, 74)
    }
}
