// SPDX-License-Identifier: 0BSD
import Foundation
import UniformTypeIdentifiers
import XCTest
@testable import NextRuntimeProbe

@MainActor
final class ContactPasteTests: XCTestCase {
    func testExplicitTextProviderIsReadWithoutChangingIt() async throws {
        let code = "lxmf://" + String(repeating: "a", count: 32)
        let provider = NSItemProvider(object: code as NSString)
        let result = try await NextContactPaste.read([provider])
        XCTAssertEqual(result, code)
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
}
