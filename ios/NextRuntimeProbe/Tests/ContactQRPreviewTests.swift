// SPDX-License-Identifier: 0BSD
import UIKit
import XCTest
@testable import NextRuntimeProbe

private actor QRPreviewRenderGate {
    private var next = 0
    private var pending: [Int: CheckedContinuation<Data?, Never>] = [:]
    func image(_ payload: String) async -> Data? {
        await withCheckedContinuation { continuation in
            next += 1
            pending[next] = continuation
        }
    }
    func count() -> Int { next }
    func finish(_ index: Int, with data: Data?) -> Bool {
        guard let continuation = pending.removeValue(forKey: index) else { return false }
        continuation.resume(returning: data)
        return true
    }
    func drain() {
        let outstanding = Array(pending.values)
        pending.removeAll()
        for continuation in outstanding { continuation.resume(returning: nil) }
    }
}

@MainActor
final class ContactQRPreviewTests: XCTestCase {
    private func png() -> Data {
        UIGraphicsImageRenderer(size: CGSize(width: 4, height: 4)).pngData { context in
            UIColor.black.setFill()
            context.cgContext.fill(CGRect(x: 0, y: 0, width: 4, height: 4))
        }
    }
    private func ready(_ condition: @MainActor () async -> Bool) async throws {
        let deadline = ContinuousClock.now + .seconds(2)
        while ContinuousClock.now < deadline {
            if await condition() { return }
            try await Task.sleep(for: .milliseconds(5))
        }
        let passed = await condition()
        if !passed {
            XCTFail("The controlled render did not settle")
            throw URLError(.timedOut)
        }
    }
    private func finish(_ gate: QRPreviewRenderGate, _ index: Int, _ data: Data?) async {
        let accepted = await gate.finish(index, with: data)
        XCTAssertTrue(accepted)
    }

    func testPresentationTaskCancellationDoesNotCancelTheOwnedRender() async throws {
        let gate = QRPreviewRenderGate()
        let preview = NextContactQRPreview { await gate.image($0) }
        defer { preview.cancel(); Task { await gate.drain() } }
        let presentation = Task {
            preview.load("first card")
            try? await Task.sleep(for: .seconds(30))
        }
        try await ready { await gate.count() == 1 }
        presentation.cancel()
        await presentation.value
        await finish(gate, 1, png())
        try await ready { preview.image != nil }
        XCTAssertEqual(preview.renderedPayload, "first card")
        XCTAssertFalse(preview.preparing)
        XCTAssertNil(preview.problem)
    }

    func testNewSelectionWinsWhenTheCancelledOldRendererFinishesLate() async throws {
        let gate = QRPreviewRenderGate()
        let preview = NextContactQRPreview { await gate.image($0) }
        defer { preview.cancel(); Task { await gate.drain() } }
        preview.load("old card")
        try await ready { await gate.count() == 1 }
        preview.load("new card")
        try await ready { await gate.count() == 2 }
        await finish(gate, 2, png())
        try await ready { preview.renderedPayload == "new card" }
        let current = preview.image
        await finish(gate, 1, nil)
        await Task.yield()
        XCTAssertEqual(preview.renderedPayload, "new card")
        XCTAssertTrue(preview.image === current)
        XCTAssertFalse(preview.preparing)
        XCTAssertNil(preview.problem)
    }

    func testClosingAndReopeningTheSameCardStartsANewOwnedRequest() async throws {
        let gate = QRPreviewRenderGate()
        let preview = NextContactQRPreview { await gate.image($0) }
        defer { preview.cancel(); Task { await gate.drain() } }
        preview.load("same card")
        try await ready { await gate.count() == 1 }
        preview.cancel()
        XCTAssertFalse(preview.preparing)
        preview.load("same card")
        try await ready { await gate.count() == 2 }
        await finish(gate, 1, png())
        await Task.yield()
        XCTAssertNil(preview.image)
        await finish(gate, 2, png())
        try await ready { preview.image != nil }
        XCTAssertEqual(preview.renderedPayload, "same card")
    }

    func testFailedRenderEndsTheSpinnerAndCanRetryTheSamePayload() async throws {
        let gate = QRPreviewRenderGate()
        let preview = NextContactQRPreview { await gate.image($0) }
        defer { preview.cancel(); Task { await gate.drain() } }
        preview.load("retry card")
        try await ready { await gate.count() == 1 }
        await finish(gate, 1, nil)
        try await ready { preview.problem != nil }
        XCTAssertFalse(preview.preparing)
        preview.load("retry card")
        try await ready { await gate.count() == 2 }
        await finish(gate, 2, png())
        try await ready { preview.image != nil }
        XCTAssertNil(preview.problem)
    }

    func testUnchangedVisibleCardDoesNotRestartItsRenderer() async throws {
        let gate = QRPreviewRenderGate()
        let preview = NextContactQRPreview { await gate.image($0) }
        defer { preview.cancel(); Task { await gate.drain() } }
        preview.load("cached card")
        try await ready { await gate.count() == 1 }
        await finish(gate, 1, png())
        try await ready { preview.image != nil }
        let current = preview.image
        for _ in 0..<5 { preview.load("cached card") }
        let requests = await gate.count()
        XCTAssertEqual(requests, 1)
        XCTAssertTrue(preview.image === current)
    }

    func testMissingPayloadClearsPendingStateAndRejectsItsLateImage() async throws {
        let gate = QRPreviewRenderGate()
        let preview = NextContactQRPreview { await gate.image($0) }
        defer { preview.cancel(); Task { await gate.drain() } }
        preview.load("removed card")
        try await ready { await gate.count() == 1 }
        preview.load(nil)
        await finish(gate, 1, png())
        await Task.yield()
        XCTAssertNil(preview.image)
        XCTAssertNil(preview.renderedPayload)
        XCTAssertFalse(preview.preparing)
        XCTAssertNil(preview.problem)
    }
}
