import XCTest

@MainActor
final class WebLoadStateTests: XCTestCase {
    func testFailureStaysVisibleUntilTheMatchingNavigationFinishes() {
        let state = NextWebLoadState()
        let first = state.begin()
        XCTAssertTrue(state.loading)
        state.failed(first)
        XCTAssertFalse(state.loading)
        XCTAssertNotNil(state.problem)
        let next = state.begin()
        state.ready(first)
        XCTAssertTrue(state.loading)
        state.failed(first)
        XCTAssertNil(state.problem)
        state.ready(next)
        XCTAssertFalse(state.loading)
        XCTAssertNil(state.problem)
    }

    func testRendererRecoveryIsBoundedUntilSuccessOrAnExplicitRetry() {
        let state = NextWebLoadState()
        _ = state.begin()
        XCTAssertTrue(state.rendererTerminated())
        _ = state.begin()
        XCTAssertFalse(state.rendererTerminated())
        XCTAssertNotNil(state.problem)
        XCTAssertEqual(state.retryRequest, 0)
        state.retry()
        XCTAssertEqual(state.retryRequest, 1)
        XCTAssertTrue(state.rendererTerminated())
        state.ready(state.begin())
        XCTAssertTrue(state.rendererTerminated())
    }

    func testAnOldWatchdogCannotReplaceANewerReadyPage() {
        let state = NextWebLoadState()
        let old = state.begin()
        let current = state.begin()
        state.ready(current)
        state.failed(old)
        XCTAssertFalse(state.loading)
        XCTAssertNil(state.problem)
    }
    func testStartupAndRendererShareOneAutomaticRecoveryBudget() {
        let state = NextWebLoadState()
        let first = state.begin()
        XCTAssertEqual(state.accessibilityValue, "Loading interface")
        XCTAssertTrue(state.startupStalled(first))
        _ = state.begin()
        XCTAssertFalse(state.rendererTerminated())
        XCTAssertEqual(state.accessibilityValue, "Interface unavailable")
        state.retry()
        let retried = state.begin()
        XCTAssertTrue(state.startupStalled(retried))
        let last = state.begin()
        XCTAssertFalse(state.startupStalled(last))
        XCTAssertNotNil(state.problem)
        state.ready(last)
        XCTAssertEqual(state.accessibilityValue, "Interface ready")
        XCTAssertTrue(state.rendererTerminated())
    }

    func testOldOrCompletedStartupCannotConsumeRecoveryOrReplaceReadyPage() {
        let state = NextWebLoadState()
        let old = state.begin()
        let current = state.begin()
        XCTAssertFalse(state.startupStalled(old))
        XCTAssertTrue(state.loading)
        state.ready(current)
        XCTAssertFalse(state.startupStalled(current))
        XCTAssertNil(state.problem)
        XCTAssertFalse(state.loading)
        XCTAssertTrue(state.startupStalled(state.begin()))
    }

    func testTwoActualEmptyForegroundSamplesRequestOneRecovery() {
        let state = NextWebLoadState(), generation = state.begin()
        state.ready(generation)
        let review = state.beginForegroundReview()
        XCTAssertFalse(state.foregroundContentMissing(review, generation: generation, pageReady: false, modalPresented: false))
        XCTAssertTrue(state.foregroundContentMissing(review, generation: generation, pageReady: false, modalPresented: false))
        XCTAssertEqual(state.retryRequest, 0, "An automatic decision must not emulate a user retry")
        XCTAssertFalse(state.loading, "The authorized navigation owns beginning the next load")
    }

    func testAHealthyComposerAndIntermittentEmptySampleNeverReload() {
        let state = NextWebLoadState(), generation = state.begin()
        state.ready(generation)
        let review = state.beginForegroundReview()
        for painted in [true, false, true, false, true] {
            XCTAssertFalse(state.foregroundContentMissing(review, generation: generation, pageReady: painted, modalPresented: false))
        }
        XCTAssertNil(state.problem)
        XCTAssertFalse(state.loading)
        XCTAssertEqual(state.retryRequest, 0)
    }

    func testLateForegroundAndNavigationSamplesCannotControlTheCurrentPage() {
        let state = NextWebLoadState(), oldGeneration = state.begin()
        state.ready(oldGeneration)
        let oldReview = state.beginForegroundReview()
        XCTAssertFalse(state.foregroundContentMissing(oldReview, generation: oldGeneration, pageReady: false, modalPresented: false))
        state.cancelForegroundReview()
        let review = state.beginForegroundReview()
        let generation = state.begin()
        state.ready(generation)
        for _ in 0..<3 {
            XCTAssertFalse(state.foregroundContentMissing(oldReview, generation: generation, pageReady: false, modalPresented: false))
            XCTAssertFalse(state.foregroundContentMissing(review, generation: oldGeneration, pageReady: false, modalPresented: false))
        }
        XCTAssertFalse(state.foregroundContentMissing(review, generation: generation, pageReady: false, modalPresented: false))
        XCTAssertTrue(state.foregroundContentMissing(review, generation: generation, pageReady: false, modalPresented: false))
    }

    func testANativeSheetDefersEmptyPageRecoveryUntilAFreshDismissalReview() {
        let state = NextWebLoadState(), generation = state.begin()
        state.ready(generation)
        let covered = state.beginForegroundReview()
        for _ in 0..<3 {
            XCTAssertFalse(state.foregroundContentMissing(covered, generation: generation, pageReady: false, modalPresented: true))
        }
        let dismissed = state.beginForegroundReview()
        XCTAssertFalse(state.foregroundContentMissing(dismissed, generation: generation, pageReady: false, modalPresented: false))
        XCTAssertTrue(state.foregroundContentMissing(dismissed, generation: generation, pageReady: false, modalPresented: false))
    }

    func testColdStartupAndAnExistingNativeErrorDoNotGainAnUnboundedRetry() {
        let state = NextWebLoadState(), generation = state.begin()
        let review = state.beginForegroundReview()
        for _ in 0..<3 {
            XCTAssertFalse(state.foregroundContentMissing(review, generation: generation, pageReady: false, modalPresented: false))
        }
        XCTAssertTrue(state.startupStalled(generation))
        state.failed(generation)
        let failedReview = state.beginForegroundReview()
        for _ in 0..<3 {
            XCTAssertFalse(state.foregroundContentMissing(failedReview, generation: generation, pageReady: false, modalPresented: false))
        }
        XCTAssertNotNil(state.problem)
    }

    func testForegroundAndRendererFailuresShareOneBudgetUntilActualContentReturns() {
        let state = NextWebLoadState(), generation = state.begin()
        state.ready(generation)
        let review = state.beginForegroundReview()
        XCTAssertFalse(state.foregroundContentMissing(review, generation: generation, pageReady: false, modalPresented: false))
        XCTAssertTrue(state.foregroundContentMissing(review, generation: generation, pageReady: false, modalPresented: false))
        let recovering = state.begin()
        XCTAssertFalse(state.rendererTerminated())
        XCTAssertNotNil(state.problem)
        state.ready(recovering)
        XCTAssertNil(state.problem)
        let later = state.beginForegroundReview()
        XCTAssertFalse(state.foregroundContentMissing(later, generation: recovering, pageReady: false, modalPresented: false))
        XCTAssertTrue(state.foregroundContentMissing(later, generation: recovering, pageReady: false, modalPresented: false))
    }

}
