import XCTest
@testable import FamilyLive

final class FamilyVoicePlaybackClockTests: XCTestCase {
    func testNoWorkBeforeStartAndTheExistingSixtyMillisecondLimit() throws {
        var clock = FamilyVoicePlaybackClock()
        XCTAssertEqual(clock.available, 0)
        XCTAssertNil(clock.schedule())
        clock.start()
        for _ in 0..<3 { XCTAssertNotNil(clock.schedule()) }
        XCTAssertEqual(clock.scheduled, 3)
        XCTAssertEqual(clock.available, 0)
        XCTAssertNil(clock.schedule())
    }

    func testHardwareCompletionAllowsAnImmediateBoundedRefill() throws {
        var clock = FamilyVoicePlaybackClock(); clock.start()
        let first = try XCTUnwrap(clock.schedule())
        _ = try XCTUnwrap(clock.schedule()); _ = try XCTUnwrap(clock.schedule())
        XCTAssertTrue(clock.consumed(first))
        XCTAssertEqual(clock.available, 1)
        XCTAssertNotNil(clock.schedule())
        XCTAssertEqual(clock.scheduled, 3)
        XCTAssertNil(clock.schedule())
    }

    func testDuplicateAndUnknownCompletionsCannotReleaseAnotherBuffer() throws {
        var clock = FamilyVoicePlaybackClock(); clock.start()
        let first = try XCTUnwrap(clock.schedule())
        _ = try XCTUnwrap(clock.schedule())
        XCTAssertTrue(clock.consumed(first))
        XCTAssertFalse(clock.consumed(first))
        XCTAssertFalse(clock.consumed(999))
        XCTAssertEqual(clock.scheduled, 1)
    }

    func testStopRejectsQueuedCompletionsAndFurtherScheduling() throws {
        var clock = FamilyVoicePlaybackClock(); clock.start()
        let first = try XCTUnwrap(clock.schedule()); clock.stop()
        XCTAssertFalse(clock.consumed(first))
        XCTAssertEqual(clock.available, 0)
        XCTAssertNil(clock.schedule())
        XCTAssertEqual(clock.scheduled, 0)
    }

    func testACompletionFromThePreviousRunCannotConsumeANewLease() throws {
        var clock = FamilyVoicePlaybackClock(); clock.start()
        let previous = try XCTUnwrap(clock.schedule()); clock.stop(); clock.start()
        let current = try XCTUnwrap(clock.schedule())
        XCTAssertNotEqual(previous, current)
        XCTAssertFalse(clock.consumed(previous))
        XCTAssertEqual(clock.scheduled, 1)
        XCTAssertTrue(clock.consumed(current))
        XCTAssertEqual(clock.available, 3)
    }

    func testSilentBuiltInVoiceStartupRecoversBeforePlaybackCapacity() {
        let silent = FamilyVoiceStartup(captured: false, tapped: false, consumed: 0, ticks: 20)
        XCTAssertFalse(silent.shouldRetry(after: .milliseconds(499), builtInRoute: true))
        XCTAssertTrue(silent.shouldRetry(after: .milliseconds(500), builtInRoute: true))
        XCTAssertFalse(silent.shouldRetry(after: .milliseconds(799), builtInRoute: false))
        XCTAssertTrue(silent.shouldRetry(after: .seconds(2), builtInRoute: false))
    }

    func testVoiceStartupPreservesWorkingAudioAndSlowRoutes() {
        let captured = FamilyVoiceStartup(captured: true, tapped: true, consumed: 0, ticks: 100)
        XCTAssertFalse(captured.shouldRetry(after: .seconds(3), builtInRoute: true))
        for partial in [
            FamilyVoiceStartup(captured: false, tapped: true, consumed: 0, ticks: 30),
            FamilyVoiceStartup(captured: false, tapped: false, consumed: 1, ticks: 30),
            FamilyVoiceStartup(captured: false, tapped: false, consumed: 0, ticks: 19)
        ] {
            XCTAssertFalse(partial.shouldRetry(after: .milliseconds(1_999), builtInRoute: true))
            XCTAssertTrue(partial.shouldRetry(after: .seconds(2), builtInRoute: true))
        }
    }
}
