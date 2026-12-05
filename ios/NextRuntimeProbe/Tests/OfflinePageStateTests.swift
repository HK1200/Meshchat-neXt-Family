// SPDX-License-Identifier: 0BSD
import XCTest
@testable import NextRuntimeProbe

final class OfflinePageStateTests: XCTestCase {
    private func data(available: String = "true", enabled: String = "false", active: String = "false", queued: Int = 0, optOuts: Int = 0) -> Data {
        Data("{\"available\":\(available),\"enabled\":\(enabled),\"active\":\(active),\"queued\":\(queued),\"opt_outs\":\(optOuts),\"last_result\":\"\"}".utf8)
    }
    func testOffDoesNotImplyAutomaticTraffic() throws {
        let value = try NextOfflinePageState.decode(data())
        XCTAssertFalse(value.enabled)
        XCTAssertEqual(value.status, "Off")
    }
    func testEnabledWaitingAndActiveStatesAreDistinct() throws {
        XCTAssertEqual(try NextOfflinePageState.decode(data(enabled: "true")).status, "On · waiting for eligible nodes")
        XCTAssertEqual(try NextOfflinePageState.decode(data(enabled: "true", active: "true")).status, "Saving a page")
    }
    func testUnavailableStorageDoesNotLookEnabled() throws {
        let value = try NextOfflinePageState.decode(data(available: "false"))
        XCTAssertFalse(value.available)
        XCTAssertFalse(value.enabled)
        XCTAssertEqual(value.status, "Unavailable")
    }
    func testStringAndIntegerCannotActAsConsent() {
        XCTAssertThrowsError(try NextOfflinePageState.decode(data(enabled: "\"false\"")))
        XCTAssertThrowsError(try NextOfflinePageState.decode(data(enabled: "1")))
    }
    func testUnboundedOrNegativeCountsAreRejected() {
        for count in [-1, 513] { XCTAssertThrowsError(try NextOfflinePageState.decode(data(queued: count))) }
        for count in [-1, 257] { XCTAssertThrowsError(try NextOfflinePageState.decode(data(optOuts: count))) }
    }
}
