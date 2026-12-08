// SPDX-License-Identifier: 0BSD
import Foundation
import UniformTypeIdentifiers
import XCTest
@testable import NextRuntimeProbe

@MainActor
final class ContactPasteTests: XCTestCase {
    func testSystemTransferredTextKeepsTheCompleteUnicodeCode() throws {
        let original = "lxmf://" + String(repeating: "a", count: 32) + "?name=Café%20🌲"
        let value = try NextContactPaste.readTransferred([NextContactPastePayload(text: original)])
        XCTAssertEqual(value, original)
    }
    func testSystemTransferredURLKeepsTheCompleteLXMFAddress() throws {
        let original = "lxmf://" + String(repeating: "b", count: 32)
        let url = try XCTUnwrap(URL(string: original))
        XCTAssertEqual(try NextContactPaste.readTransferred([NextContactPastePayload(url: url)]), original)
    }
    func testMultipleSystemTransferredCodesHaveAVisibleFailure() {
        XCTAssertThrowsError(try NextContactPaste.readTransferred([
            NextContactPastePayload(text: "first"), NextContactPastePayload(text: "second")
        ])) { error in
            XCTAssertEqual(error.localizedDescription, NextContactPaste.Failure.oneCode.localizedDescription)
        }
    }
    func testTransferredUnicodeIsBoundedByBytesAndOversizeIsNotRetained() throws {
        let limit = String(repeating: "🌲", count: 4096)
        XCTAssertEqual(try NextContactPaste.readTransferred([NextContactPastePayload(text: limit)]), limit)
        let oversized = NextContactPastePayload(text: limit + "a")
        guard case .tooLarge = oversized.content else { XCTFail("Oversized contents were retained"); return }
        XCTAssertThrowsError(try NextContactPaste.readTransferred([oversized])) { error in
            XCTAssertEqual(error.localizedDescription, NextContactPaste.Failure.tooLarge.localizedDescription)
        }
    }
    func testEmptySystemTransferredCodeHasAVisibleFailure() {
        XCTAssertThrowsError(try NextContactPaste.readTransferred([NextContactPastePayload(text: "")])) { error in
            XCTAssertEqual(error.localizedDescription, NextContactPaste.Failure.unreadable.localizedDescription)
        }
        XCTAssertThrowsError(try NextContactPaste.readTransferred([]))
    }

    func testExplicitTextProviderIsReadWithoutChangingIt() async throws {
        let code = "lxmf://" + String(repeating: "a", count: 32)
        let provider = NSItemProvider(object: code as NSString)
        let result = try await NextContactPaste.read([provider])
        XCTAssertEqual(result, code)
    }

    func testExplicitUTF8DataProviderPreservesUnicodeCode() async throws {
        let code = "lxmf://" + String(repeating: "c", count: 32) + "?name=Café%20🌲"
        let provider = NSItemProvider()
        provider.registerDataRepresentation(forTypeIdentifier: UTType.utf8PlainText.identifier, visibility: .all) { completion in
            completion(Data(code.utf8), nil); return nil
        }
        let result = try await NextContactPaste.read([provider])
        XCTAssertEqual(result, code)
    }

    func testMalformedUTF8DataHasVisibleFailure() async {
        let provider = NSItemProvider()
        provider.registerDataRepresentation(forTypeIdentifier: UTType.utf8PlainText.identifier, visibility: .all) { completion in
            completion(Data([0xff, 0xfe, 0xff]), nil); return nil
        }
        do { _ = try await NextContactPaste.read([provider]); XCTFail("Malformed UTF-8 was accepted") }
        catch { XCTAssertEqual(error.localizedDescription, NextContactPaste.Failure.unreadable.localizedDescription) }
    }

    func testLargeDataProviderIsRejectedBeforeDecoding() async {
        let provider = NSItemProvider()
        provider.registerDataRepresentation(forTypeIdentifier: UTType.utf8PlainText.identifier, visibility: .all) { completion in
            completion(Data(repeating: 0x61, count: 16_385), nil); return nil
        }
        do { _ = try await NextContactPaste.read([provider]); XCTFail("Oversized data was accepted") }
        catch { XCTAssertEqual(error.localizedDescription, NextContactPaste.Failure.tooLarge.localizedDescription) }
    }

    func testExplicitURLProviderIsAccepted() async throws {
        let code = "lxmf://" + String(repeating: "b", count: 32)
        let provider = NSItemProvider(object: try XCTUnwrap(NSURL(string: code)))
        let result = try await NextContactPaste.read([provider])
        XCTAssertEqual(result, code)
    }

    func testMultipleCodesAreRejectedBeforeReading() async {
        do {
            _ = try await NextContactPaste.read([NSItemProvider(object: "first" as NSString), NSItemProvider(object: "second" as NSString)])
            XCTFail("Multiple contact codes were accepted")
        } catch { XCTAssertTrue(error is NextContactPaste.Failure) }
    }

    func testNoCodeIsRejected() async {
        do { _ = try await NextContactPaste.read([]); XCTFail("Missing contact code was accepted") }
        catch { XCTAssertTrue(error is NextContactPaste.Failure) }
    }

    func testLargeCopiedTextHasVisibleBoundedFailure() async {
        do {
            _ = try await NextContactPaste.read([NSItemProvider(object: String(repeating: "a", count: 16_385) as NSString)])
            XCTFail("Oversized contact code was accepted")
        } catch { XCTAssertEqual(error.localizedDescription, NextContactPaste.Failure.tooLarge.localizedDescription) }
    }

    func testProviderErrorDoesNotExposeCopiedContents() async {
        let provider = NSItemProvider()
        provider.registerDataRepresentation(forTypeIdentifier: UTType.utf8PlainText.identifier, visibility: .all) { completion in
            completion(nil, NSError(domain: "private-provider-detail", code: 1))
            return nil
        }
        do { _ = try await NextContactPaste.read([provider]); XCTFail("Failed provider was accepted") }
        catch { XCTAssertEqual(error.localizedDescription, NextContactPaste.Failure.unreadable.localizedDescription) }
    }

    func testStalledProviderTimesOut() async {
        let provider = NSItemProvider()
        provider.registerDataRepresentation(forTypeIdentifier: UTType.utf8PlainText.identifier, visibility: .all) { _ in Progress(totalUnitCount: 1) }
        do {
            _ = try await NextContactPaste.read([provider], timeout: .milliseconds(20))
            XCTFail("Stalled paste remained pending")
        } catch { XCTAssertEqual(error.localizedDescription, NextContactPaste.Failure.timedOut.localizedDescription) }
    }

    func testCanceledReadDoesNotWaitForProvider() async {
        let provider = NSItemProvider()
        provider.registerDataRepresentation(forTypeIdentifier: UTType.utf8PlainText.identifier, visibility: .all) { _ in Progress(totalUnitCount: 1) }
        let task = Task { try await NextContactPaste.read([provider]) }
        await Task.yield()
        task.cancel()
        do { _ = try await task.value; XCTFail("Canceled paste completed") }
        catch { XCTAssertTrue(error is CancellationError) }
    }

    func testCancellationBeforeContinuationRegistrationIsRetained() async {
        let reader = NextContactPaste.Reader()
        let provider = NSItemProvider()
        provider.registerDataRepresentation(forTypeIdentifier: UTType.utf8PlainText.identifier, visibility: .all) { _ in
            XCTFail("An already canceled read requested the provider")
            return Progress(totalUnitCount: 1)
        }
        reader.finish(.failure(CancellationError()))
        do {
            _ = try await reader.read(provider, timeout: .milliseconds(20))
            XCTFail("Early cancellation was lost")
        } catch { XCTAssertTrue(error is CancellationError) }
    }

    func testLateProviderResultCannotReplaceEarlyCancellation() async {
        let reader = NextContactPaste.Reader()
        let code = "lxmf://" + String(repeating: "d", count: 32)
        let provider = NSItemProvider(object: code as NSString)
        reader.finish(.failure(CancellationError()))
        reader.received("lxmf://" + String(repeating: "e", count: 32), failed: false)
        do {
            _ = try await reader.read(provider, timeout: .milliseconds(20))
            XCTFail("A late result replaced cancellation")
        } catch { XCTAssertTrue(error is CancellationError) }
    }

    func testStalledDataCanUseTheSameExplicitItemsStringWithinItsDeadline() async throws {
        let code = "lxmf://" + String(repeating: "f", count: 32)
        let provider = NSItemProvider(object: code as NSString)
        let data = Progress(totalUnitCount: 1), text = Progress(totalUnitCount: 1)
        var dataReads = 0, textReads = 0
        let reader = NextContactPaste.Reader(fallbackDelay: .milliseconds(10),
            dataLoad: { item, _ in
                XCTAssertTrue(item === provider); dataReads += 1; return data
            }, stringLoad: { item, completion in
                XCTAssertTrue(item === provider); textReads += 1
                completion(code, false); return text
            })
        let result = try await reader.read(provider, timeout: .seconds(2))
        XCTAssertEqual(result, code)
        XCTAssertEqual(dataReads, 1); XCTAssertEqual(textReads, 1)
        await requireCancellation([data, text])
        XCTAssertNil(reader.provider); XCTAssertNil(reader.continuation)
    }

    func testSuccessfulDataDoesNotRequestAnotherRepresentation() async throws {
        let code = "lxmf://" + String(repeating: "1", count: 32)
        let provider = NSItemProvider(object: code as NSString)
        var textReads = 0
        let reader = NextContactPaste.Reader(fallbackDelay: .milliseconds(10),
            dataLoad: { _, completion in
                completion(Data(code.utf8), false); return Progress(totalUnitCount: 1)
            }, stringLoad: { _, _ in textReads += 1; return Progress(totalUnitCount: 1) })
        let result = try await reader.read(provider, timeout: .seconds(2))
        try await Task.sleep(for: .milliseconds(30))
        XCTAssertEqual(result, code); XCTAssertEqual(textReads, 0)
    }

    func testCancellationStopsBothReadsAndRejectsALateStringFallback() async throws {
        let provider = NSItemProvider(object: "private fixture" as NSString)
        let data = Progress(totalUnitCount: 1), text = Progress(totalUnitCount: 1)
        let requested = expectation(description: "Same-item fallback requested")
        var late: ((String?, Bool) -> Void)?
        let reader = NextContactPaste.Reader(fallbackDelay: .milliseconds(10),
            dataLoad: { _, _ in data }, stringLoad: { _, completion in
                late = completion; requested.fulfill(); return text
            })
        let task = Task { try await reader.read(provider, timeout: .seconds(2)) }
        let ready = await XCTWaiter.fulfillment(of: [requested], timeout: 1)
        XCTAssertEqual(ready, .completed)
        task.cancel()
        do { _ = try await task.value; XCTFail("Canceled fallback was accepted") }
        catch { XCTAssertTrue(error is CancellationError) }
        await requireCancellation([data, text])
        late?("lxmf://" + String(repeating: "2", count: 32), false)
        await Task.yield()
        do { _ = try await reader.read(provider, timeout: .seconds(2)); XCTFail("Late fallback replaced cancellation") }
        catch { XCTAssertTrue(error is CancellationError) }
        XCTAssertNil(reader.provider); XCTAssertNil(reader.continuation)
    }
    func testUnavailableStringFallbackDoesNotDiscardValidPendingData() async throws {
        let code = "lxmf://" + String(repeating: "3", count: 32)
        let provider = NSItemProvider(object: code as NSString)
        var primary: ((Data?, Bool) -> Void)?
        let reader = NextContactPaste.Reader(fallbackDelay: .milliseconds(10),
            dataLoad: { _, completion in primary = completion; return Progress(totalUnitCount: 1) },
            stringLoad: { _, completion in
                completion(nil, true)
                primary?(Data(code.utf8), false)
                return Progress(totalUnitCount: 1)
            })
        let result = try await reader.read(provider, timeout: .seconds(2))
        XCTAssertEqual(result, code)
        XCTAssertNil(reader.provider)
    }

    func testProviderCancellationDoesNotRunOnTheUIThread() async throws {
        let code = "lxmf://" + String(repeating: "4", count: 32)
        let provider = NSItemProvider(object: code as NSString)
        let progress = Progress(totalUnitCount: 1)
        let canceled = expectation(description: "Provider cleanup completed")
        progress.cancellationHandler = {
            XCTAssertFalse(Thread.isMainThread, "Provider-owned cleanup must not run on the UI thread")
            canceled.fulfill()
        }
        let reader = NextContactPaste.Reader(dataLoad: { _, completion in
            completion(Data(code.utf8), false)
            return progress
        })
        let value = try await reader.read(provider, timeout: .seconds(2))
        XCTAssertEqual(value, code)
        let finished = await XCTWaiter.fulfillment(of: [canceled], timeout: 2)
        XCTAssertEqual(finished, .completed)
        XCTAssertTrue(progress.isCancelled)
        XCTAssertNil(reader.provider); XCTAssertNil(reader.continuation)
    }

    func testSlowCancellationDoesNotHoldTheReadResult() async throws {
        let code = "lxmf://" + String(repeating: "5", count: 32)
        let provider = NSItemProvider(object: code as NSString)
        let progress = Progress(totalUnitCount: 1)
        let resultObserved = DispatchSemaphore(value: 0)
        let canceled = expectation(description: "Slow provider cleanup completed")
        progress.cancellationHandler = {
            // The owner may need the UI result before its cancellation can
            // finish. The original inline cancel holds that result for five
            // seconds; a background cancel permits it to complete normally.
            let observed = resultObserved.wait(timeout: .now() + 5)
            XCTAssertEqual(observed, .success, "Cleanup held the contact result and UI")
            canceled.fulfill()
        }
        defer { resultObserved.signal() }
        let reader = NextContactPaste.Reader(dataLoad: { _, completion in
            completion(Data(code.utf8), false)
            return progress
        })
        let value = try await reader.read(provider, timeout: .seconds(2))
        XCTAssertEqual(value, code)
        resultObserved.signal()
        let finished = await XCTWaiter.fulfillment(of: [canceled], timeout: 2)
        XCTAssertEqual(finished, .completed)
        XCTAssertTrue(progress.isCancelled)
        XCTAssertNil(reader.provider); XCTAssertNil(reader.continuation)
    }

    func testExplicitActionStartsItsProviderBeforeWaitingForTheResult() async throws {
        let code = "lxmf://" + String(repeating: "6", count: 32)
        let provider = NSItemProvider(object: code as NSString)
        var requested = false
        var complete: ((Data?, Bool) -> Void)?
        let reader = NextContactPaste.Reader(dataLoad: { item, completion in
            XCTAssertTrue(item === provider)
            requested = true; complete = completion
            return Progress(totalUnitCount: 1)
        })
        try reader.start(provider, timeout: .seconds(2))
        XCTAssertTrue(requested, "Request the user-supplied provider before leaving the Paste action")
        complete?(Data(code.utf8), false)
        let result = try await reader.value()
        XCTAssertEqual(result, code)
        XCTAssertNil(reader.provider)
    }

    func testUnavailableDataImmediatelyUsesTheSameItemsValidString() async throws {
        let code = "lxmf://" + String(repeating: "7", count: 32)
        let provider = NSItemProvider(object: code as NSString)
        let data = Progress(totalUnitCount: 1), text = Progress(totalUnitCount: 1)
        var textReads = 0
        let reader = NextContactPaste.Reader(fallbackDelay: .seconds(10),
            dataLoad: { item, completion in
                XCTAssertTrue(item === provider); completion(nil, true); return data
            }, stringLoad: { item, completion in
                XCTAssertTrue(item === provider); textReads += 1
                completion(code, false); return text
            })
        let result = try await reader.read(provider, timeout: .seconds(2))
        XCTAssertEqual(result, code); XCTAssertEqual(textReads, 1)
        await requireCancellation([data, text])
        XCTAssertNil(reader.provider); XCTAssertNil(reader.continuation)
    }

    func testMalformedDataCanUseTheSameExplicitItemsValidString() async throws {
        let code = "lxmf://" + String(repeating: "8", count: 32)
        let provider = NSItemProvider(object: code as NSString)
        let reader = NextContactPaste.Reader(fallbackDelay: .seconds(10),
            dataLoad: { _, completion in
                completion(Data([0xff, 0xfe]), false); return Progress(totalUnitCount: 1)
            }, stringLoad: { item, completion in
                XCTAssertTrue(item === provider); completion(code, false)
                return Progress(totalUnitCount: 1)
            })
        let result = try await reader.read(provider, timeout: .seconds(2))
        XCTAssertEqual(result, code)
    }

    func testBothUnavailableRepresentationsReturnAVisibleFailure() async {
        let provider = NSItemProvider(object: "private fixture" as NSString)
        let reader = NextContactPaste.Reader(fallbackDelay: .seconds(10),
            dataLoad: { _, completion in completion(nil, true); return Progress(totalUnitCount: 1) },
            stringLoad: { _, completion in completion(nil, true); return Progress(totalUnitCount: 1) })
        do { _ = try await reader.read(provider, timeout: .seconds(2)); XCTFail("Unavailable providers were accepted") }
        catch { XCTAssertEqual(error.localizedDescription, NextContactPaste.Failure.unreadable.localizedDescription) }
        XCTAssertNil(reader.provider); XCTAssertNil(reader.continuation)
    }

    func testEarlierStringFailureIsRetainedWhenDataAlsoBecomesUnavailable() async {
        let provider = NSItemProvider(object: "private fixture" as NSString)
        var primary: ((Data?, Bool) -> Void)?
        let reader = NextContactPaste.Reader(fallbackDelay: .milliseconds(10),
            dataLoad: { _, completion in primary = completion; return Progress(totalUnitCount: 1) },
            stringLoad: { _, completion in
                completion(nil, true); primary?(nil, true)
                return Progress(totalUnitCount: 1)
            })
        do { _ = try await reader.read(provider, timeout: .seconds(2)); XCTFail("Both failed representations were accepted") }
        catch { XCTAssertEqual(error.localizedDescription, NextContactPaste.Failure.unreadable.localizedDescription) }
        XCTAssertNil(reader.provider); XCTAssertNil(reader.continuation)
    }

    func testUnavailableDataDoesNotExtendTheStalledStringDeadline() async {
        let provider = NSItemProvider(object: "private fixture" as NSString)
        var textReads = 0
        let reader = NextContactPaste.Reader(fallbackDelay: .seconds(10),
            dataLoad: { _, completion in completion(nil, true); return Progress(totalUnitCount: 1) },
            stringLoad: { _, _ in textReads += 1; return Progress(totalUnitCount: 1) })
        do { _ = try await reader.read(provider, timeout: .milliseconds(50)); XCTFail("Stalled alternate read was accepted") }
        catch { XCTAssertEqual(error.localizedDescription, NextContactPaste.Failure.timedOut.localizedDescription) }
        XCTAssertEqual(textReads, 1)
        XCTAssertNil(reader.provider); XCTAssertNil(reader.continuation)
    }

    private func requireCancellation(_ progresses: [Progress]) async {
        let end = ContinuousClock.now + .seconds(2)
        while progresses.contains(where: { !$0.isCancelled }) && ContinuousClock.now < end {
            try? await Task.sleep(for: .milliseconds(10))
        }
        for progress in progresses { XCTAssertTrue(progress.isCancelled) }
    }

}
