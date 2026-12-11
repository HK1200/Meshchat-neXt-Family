import XCTest
@testable import FamilyLive

@MainActor
private final class GuardianSessionHarness {
    let base = ContinuousClock.now
    var elapsed = 0
    var expired = 0
    var waits: [CheckedContinuation<Void, Error>?] = []
    lazy var session = FamilyGuardianSession(
        now: { [weak self] in
            guard let self else { return ContinuousClock.now }
            return self.base.advanced(by: .seconds(self.elapsed))
        },
        sleep: { [weak self] _ in
            guard let self else { throw CancellationError() }
            // Deliberately ignore cancellation to verify stale timer rejection.
            try await withCheckedThrowingContinuation { self.waits.append($0) }
        },
        onExpiry: { [weak self] in self?.expired += 1 })

    func settle(expectedWaits: Int) async {
        for _ in 0..<1_000 {
            if waits.count >= expectedWaits { return }
            await Task.yield()
        }
        XCTFail("The owned session timer did not start")
    }
    func resume(_ index: Int) {
        let wait = waits[index]; waits[index] = nil; wait?.resume()
    }
    func finish() async {
        session.invalidate()
        for index in waits.indices { resume(index) }
        for _ in 0..<10 { await Task.yield() }
    }
}

final class FamilyGuardianSessionTests: XCTestCase {
    @MainActor
    func testLockedSessionHasNoNativeAccessOrTimer() async {
        let h = GuardianSessionHarness()
        XCTAssertFalse(h.session.isValid)
        XCTAssertNil(h.session.deadline)
        h.session.expireIfNeeded()
        XCTAssertEqual(h.expired, 0)
        XCTAssertTrue(h.waits.isEmpty)
        await h.finish()
    }

    @MainActor
    func testExactFifteenMinuteBoundaryRejectsAccessWithoutWaitingForAPoll() async {
        let h = GuardianSessionHarness()
        h.session.begin(startedAt: h.base)
        await h.settle(expectedWaits: 1)
        h.elapsed = 899; XCTAssertTrue(h.session.isValid)
        h.elapsed = 900; XCTAssertFalse(h.session.isValid)
        // The UI/native gate is already closed even before its timer runs.
        XCTAssertEqual(h.expired, 0)
        await h.finish()
    }

    @MainActor
    func testSlowAuthenticationDoesNotGiveExtraNativeAccess() async {
        let h = GuardianSessionHarness()
        h.elapsed = 30
        h.session.begin(startedAt: h.base)
        await h.settle(expectedWaits: 1)
        XCTAssertEqual(h.session.deadline, h.base.advanced(by: .seconds(900)))
        h.elapsed = 900; XCTAssertFalse(h.session.isValid)
        await h.finish()
    }

    @MainActor
    func testTimerExpiresWithoutAnyStatusOrProtectedRequest() async {
        let h = GuardianSessionHarness()
        h.session.begin(startedAt: h.base)
        await h.settle(expectedWaits: 1)
        h.elapsed = 900; h.resume(0)
        for _ in 0..<1_000 {
            if h.expired == 1 { break }
            await Task.yield()
        }
        XCTAssertEqual(h.expired, 1)
        XCTAssertNil(h.session.deadline)
        XCTAssertFalse(h.session.isValid)
        await h.finish()
    }

    @MainActor
    func testBackgroundOrExplicitLockCancelsLateTimerCallback() async {
        let h = GuardianSessionHarness()
        h.session.begin(startedAt: h.base)
        await h.settle(expectedWaits: 1)
        h.session.invalidate()
        h.elapsed = 1_000; h.resume(0)
        for _ in 0..<10 { await Task.yield() }
        XCTAssertEqual(h.expired, 0)
        XCTAssertFalse(h.session.isValid)
        await h.finish()
    }

    @MainActor
    func testOldTimerCannotLockAReplacementGuardianSession() async {
        let h = GuardianSessionHarness()
        h.session.begin(startedAt: h.base)
        await h.settle(expectedWaits: 1)
        h.elapsed = 100
        h.session.begin(startedAt: h.base.advanced(by: .seconds(100)))
        await h.settle(expectedWaits: 2)
        h.elapsed = 900; h.resume(0)
        for _ in 0..<10 { await Task.yield() }
        XCTAssertEqual(h.expired, 0)
        XCTAssertTrue(h.session.isValid)
        XCTAssertEqual(h.session.deadline, h.base.advanced(by: .seconds(1_000)))
        h.elapsed = 1_000; h.resume(1)
        for _ in 0..<1_000 {
            if h.expired == 1 { break }
            await Task.yield()
        }
        XCTAssertEqual(h.expired, 1)
        XCTAssertFalse(h.session.isValid)
        await h.finish()
    }

    @MainActor
    func testAlreadyExpiredUnlockIsRejectedImmediately() async {
        let h = GuardianSessionHarness()
        h.elapsed = 901
        h.session.begin(startedAt: h.base)
        XCTAssertEqual(h.expired, 1)
        XCTAssertFalse(h.session.isValid)
        XCTAssertNil(h.session.deadline)
        XCTAssertTrue(h.waits.isEmpty)
        await h.finish()
    }

    @MainActor
    func testRepeatedRefreshNeverExtendsDeadlineOrRepeatsExpiry() async {
        let h = GuardianSessionHarness()
        h.session.begin(startedAt: h.base)
        await h.settle(expectedWaits: 1)
        for value in [100, 400, 899] {
            h.elapsed = value; h.session.expireIfNeeded()
            XCTAssertEqual(h.session.deadline, h.base.advanced(by: .seconds(900)))
            XCTAssertEqual(h.expired, 0)
        }
        h.elapsed = 900
        h.session.expireIfNeeded(); h.session.expireIfNeeded()
        XCTAssertEqual(h.expired, 1)
        XCTAssertNil(h.session.deadline)
        await h.finish()
    }
}
