import XCTest
import WebKit
import UIKit
@testable import NextRuntimeProbe

@MainActor
final class ModalPageTests: XCTestCase {
    override func setUp() {
        super.setUp()
        executionTimeAllowance = 120
    }
    /// A detached WKWebView may be suspended by iPadOS before navigation.
    /// Host real WebKit in a visible test-owned window; restore the app's key
    /// window afterward. This does not substitute a DOM mock or skip readiness.
    @MainActor private final class Host {
        let window: UIWindow
        let previous: UIWindow?
        init(_ view: WKWebView) throws {
            let scene = try XCTUnwrap(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
            previous = scene.windows.first(where: \.isKeyWindow)
            window = UIWindow(windowScene: scene)
            let controller = UIViewController()
            window.frame = scene.coordinateSpace.bounds
            window.rootViewController = controller
            controller.view.frame = window.bounds
            view.frame = controller.view.bounds
            view.autoresizingMask = [.flexibleWidth, .flexibleHeight]
            controller.view.addSubview(view)
            window.makeKeyAndVisible()
            controller.view.layoutIfNeeded()
            view.layoutIfNeeded()
        }
        func close() {
            window.isHidden = true; window.rootViewController = nil
            previous?.makeKeyAndVisible()
        }
    }

    private final class Navigation: NSObject, WKNavigationDelegate {
        let ready: XCTestExpectation
        var error: Error?
        private var finished = false
        init(_ ready: XCTestExpectation) { self.ready = ready }
        private func finish(_ error: Error? = nil) {
            guard !finished else { return }
            finished = true; self.error = error; ready.fulfill()
        }
        func webView(_ view: WKWebView, didFinish navigation: WKNavigation!) { finish() }
        func webView(_ view: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { finish(error) }
        func webView(_ view: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { finish(error) }
        func webViewWebContentProcessDidTerminate(_ view: WKWebView) { finish(URLError(.networkConnectionLost)) }
    }

    private func requireLoaded(_ navigation: Navigation, _ ready: XCTestExpectation) async throws {
        // The first WebKit extension launch on an ephemeral hosted simulator
        // can exceed 30 seconds. Keep a bounded wait, and never evaluate DOM
        // assertions on the blank document after a timeout or process failure.
        let result = await XCTWaiter.fulfillment(of: [ready], timeout: 90)
        XCTAssertEqual(result, .completed)
        guard result == .completed else { throw URLError(.timedOut) }
        XCTAssertNil(navigation.error)
        if let error = navigation.error { throw error }
    }

    private func javascript(_ view: WKWebView, _ script: String,
                            arguments: [String: Any] = [:], isolated: Bool = false) async throws -> Any {
        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Any, Error>) in
            view.callAsyncJavaScript(script, arguments: arguments, in: nil,
                                     in: isolated ? .defaultClient : .page) { result in
                continuation.resume(with: result)
            }
        }
    }

    func testInterfaceReadinessRequiresTheRenderedAppNotAnEmptyDocument() async throws {
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .nonPersistent()
        let view = WKWebView(frame: CGRect(x: 0, y: 0, width: 480, height: 640), configuration: configuration)
        let ready = expectation(description: "Synthetic app document loaded")
        let navigation = Navigation(ready)
        view.navigationDelegate = navigation
        let host = try Host(view)
        defer { host.close() }
        defer { view.stopLoading(); view.navigationDelegate = nil }
        view.loadHTMLString("<html><body><div id='app'></div></body></html>", baseURL: nil)
        try await requireLoaded(navigation, ready)
        let empty = try await javascript(view, NextWebLoadState.pageReadyScript)
        XCTAssertEqual(empty as? Bool, false)
        _ = try await javascript(view, "document.getElementById('app').appendChild(document.createElement('main')); return true;")
        let container = try await javascript(view, NextWebLoadState.pageReadyScript)
        XCTAssertEqual(container as? Bool, false, "An empty router container is not a usable interface")
        _ = try await javascript(view, "document.querySelector('#app main').textContent = 'Messages'; return true;")
        let rendered = try await javascript(view, NextWebLoadState.pageReadyScript)
        XCTAssertEqual(rendered as? Bool, true)
        _ = try await javascript(view, "document.getElementById('app').style.display = 'none'; return true;")
        let hiddenRoot = try await javascript(view, NextWebLoadState.pageReadyScript)
        XCTAssertEqual(hiddenRoot as? Bool, false)
        _ = try await javascript(view, "document.getElementById('app').style.display = 'block'; document.body.style.opacity = '0'; return true;")
        let hiddenAncestor = try await javascript(view, NextWebLoadState.pageReadyScript)
        XCTAssertEqual(hiddenAncestor as? Bool, false)
        _ = try await javascript(view, "document.body.style.opacity = '1'; document.getElementById('app').style.display = 'contents'; return true;")
        let contents = try await javascript(view, NextWebLoadState.pageReadyScript)
        XCTAssertEqual(contents as? Bool, true, "A display-contents wrapper may still have visible page content")
        _ = try await javascript(view, "const frame = document.createElement('iframe'); frame.srcdoc = '<p>Private page</p>'; frame.width = '120'; frame.height = '80'; document.getElementById('app').replaceChildren(frame); return true;")
        let frame = try await javascript(view, NextWebLoadState.pageReadyScript)
        XCTAssertEqual(frame as? Bool, true, "A visible Nomad page frame remains a valid app surface")
    }

    func testMountedAppBehindStartupSplashIsNotReadyUntilSplashDisappears() async throws {
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .nonPersistent()
        let view = WKWebView(frame: CGRect(x: 0, y: 0, width: 480, height: 640), configuration: configuration)
        let ready = expectation(description: "Synthetic startup document loaded")
        let navigation = Navigation(ready)
        view.navigationDelegate = navigation
        let host = try Host(view)
        defer { host.close() }
        defer { view.stopLoading(); view.navigationDelegate = nil }
        view.loadHTMLString("<html><body><div id='meshchatnext-boot-splash'>Getting things ready</div><div id='app'><main>Messages</main></div></body></html>", baseURL: nil)
        try await requireLoaded(navigation, ready)
        let stalled = try await javascript(view, NextWebLoadState.pageReadyScript)
        XCTAssertEqual(stalled as? Bool, false)
        _ = try await javascript(view, "document.getElementById('meshchatnext-boot-splash').hidden = true; return true;")
        let hidden = try await javascript(view, NextWebLoadState.pageReadyScript)
        XCTAssertEqual(hidden as? Bool, true)
        _ = try await javascript(view, "const splash = document.getElementById('meshchatnext-boot-splash'); splash.hidden = false; splash.setAttribute('data-state', 'error'); return true;")
        let failed = try await javascript(view, NextWebLoadState.pageReadyScript)
        XCTAssertEqual(failed as? Bool, false)
        _ = try await javascript(view, "document.getElementById('meshchatnext-boot-splash').remove(); return true;")
        let rendered = try await javascript(view, NextWebLoadState.pageReadyScript)
        XCTAssertEqual(rendered as? Bool, true)
    }

    func testLoadingDocumentStaysHiddenUntilNativeReadyWithoutBlockingReadiness() async throws {
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .nonPersistent()
        configuration.userContentController.addUserScript(
            WKUserScript(source: NextModalPage.loadingScript, injectionTime: .atDocumentStart,
                         forMainFrameOnly: true, in: .defaultClient)
        )
        let view = WKWebView(frame: CGRect(x: 0, y: 0, width: 480, height: 640), configuration: configuration)
        let ready = expectation(description: "Concealed startup document loaded")
        let navigation = Navigation(ready)
        view.navigationDelegate = navigation
        let host = try Host(view)
        defer { host.close() }
        defer { view.stopLoading(); view.navigationDelegate = nil }
        view.loadHTMLString("<html><body><div id='meshchatnext-boot-splash'>Loading</div><div id='app'><textarea id='draft'>Private draft</textarea></div></body></html>", baseURL: nil)
        try await requireLoaded(navigation, ready)
        let initiallyHidden = try await javascript(view, "return document.documentElement.inert && document.documentElement.getAttribute('aria-hidden') === 'true';")
        XCTAssertEqual(initiallyHidden as? Bool, true)
        let loading = try await javascript(view, NextWebLoadState.pageReadyScript)
        XCTAssertEqual(loading as? Bool, false)
        _ = try await javascript(view, "document.getElementById('meshchatnext-boot-splash').remove(); return true;")
        let renderedWhileHidden = try await javascript(view, NextWebLoadState.pageReadyScript)
        XCTAssertEqual(renderedWhileHidden as? Bool, true)
        // A native sheet can still own interaction after the app has mounted.
        _ = try await javascript(view, NextModalPage.script, arguments: ["active": true], isolated: true)
        let modalHidden = try await javascript(view, "return document.documentElement.inert;")
        XCTAssertEqual(modalHidden as? Bool, true)
        _ = try await javascript(view, NextModalPage.script, arguments: ["active": false], isolated: true)
        let restored = try await javascript(view, "return !document.documentElement.inert && !document.documentElement.hasAttribute('aria-hidden') && document.getElementById('draft').value === 'Private draft';")
        XCTAssertEqual(restored as? Bool, true)
    }

    func testStartupRemainsConcealedUntilRealWebKitRestoresInteraction() async throws {
        try await verifyNativeReveal()
    }

    func testModalOpenedDuringStartupKeepsTheRenderedPageConcealed() async throws {
        try await verifyNativeReveal(openModal: true)
    }

    func testOldWebKitAcknowledgmentCannotReadyANewerNavigation() async throws {
        try await verifyNativeReveal(newNavigation: true)
    }

    private func verifyNativeReveal(openModal: Bool = false, newNavigation: Bool = false) async throws {
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .nonPersistent()
        configuration.userContentController.addUserScript(
            WKUserScript(source: NextRuntimeProbe.NextModalPage.loadingScript, injectionTime: .atDocumentStart,
                         forMainFrameOnly: true, in: .defaultClient)
        )
        let view = WKWebView(frame: CGRect(x: 0, y: 0, width: 480, height: 640), configuration: configuration)
        view.accessibilityElementsHidden = true
        let loaded = expectation(description: "Private startup interaction fixture loaded")
        let navigation = Navigation(loaded)
        view.navigationDelegate = navigation
        let host = try Host(view)
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: folder) }
        defer { view.stopLoading(); view.navigationDelegate = nil; host.close() }
        view.loadHTMLString("<html><body><div id='app'><textarea id='draft'>Preserved draft</textarea></div></body></html>", baseURL: nil)
        try await requireLoaded(navigation, loaded)
        let state = NextRuntimeProbe.NextWebLoadState()
        let generation = state.begin()
        let coordinator = NextRuntimeProbe.ProbeWebView.NavigationGuard(
            url: try XCTUnwrap(URL(string: "http://127.0.0.1:12345/")), loadState: state,
            onExport: { _ in XCTFail("Startup cannot export files") },
            onError: { _ in XCTFail("Startup cannot report an export error") },
            onPreferencesError: { _ in XCTFail("The isolated preferences must remain valid") },
            onExternalLink: { _ in XCTFail("Startup cannot open an external link") },
            preferencesFolder: folder
        )
        coordinator.rendered(generation, in: view)
        XCTAssertTrue(state.loading, "A queued JavaScript request is not an acknowledged ready page")
        XCTAssertTrue(view.accessibilityElementsHidden)
        if openModal { coordinator.setModal(true, on: view) }
        if newNavigation {
            let newer = state.begin()
            _ = try await javascript(view, "return true;", isolated: true)
            XCTAssertEqual(state.generation, newer)
            XCTAssertTrue(state.loading, "A retired acknowledgment must not reveal the new navigation")
            XCTAssertTrue(view.accessibilityElementsHidden)
            return
        }
        let deadline = Date().addingTimeInterval(20)
        while state.loading && Date() < deadline { try await Task.sleep(for: .milliseconds(20)) }
        XCTAssertFalse(state.loading, "The actual WebKit acknowledgment must complete")
        XCTAssertEqual(view.accessibilityElementsHidden, openModal)
        let result = try await javascript(view, "return {inert:document.documentElement.inert, aria:document.documentElement.getAttribute('aria-hidden'), draft:document.getElementById('draft').value};")
        let value = try XCTUnwrap(result as? [String: Any])
        XCTAssertEqual(value["inert"] as? Bool, openModal)
        if openModal { XCTAssertEqual(value["aria"] as? String, "true") }
        else { XCTAssertTrue(value["aria"] is NSNull) }
        XCTAssertEqual(value["draft"] as? String, "Preserved draft")
    }

    func testNativeModalHidesPageWithoutLosingDraftAndRestoresIt() async throws {
        try await verify(attributes: "", expectedAria: NSNull(), expectedInert: false)
    }

    func testNativeModalRestoresPreexistingAccessibilityAndInertState() async throws {
        try await verify(attributes: "aria-hidden='false' inert", expectedAria: "false", expectedInert: true)
    }

    private func verify(attributes: String, expectedAria: Any, expectedInert: Bool) async throws {
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .nonPersistent()
        let view = WKWebView(frame: CGRect(x: 0, y: 0, width: 480, height: 640), configuration: configuration)
        let ready = expectation(description: "Synthetic modal page loaded")
        let navigation = Navigation(ready)
        view.navigationDelegate = navigation
        let host = try Host(view)
        defer { host.close() }
        defer { view.stopLoading(); view.navigationDelegate = nil }
        view.loadHTMLString("<html \(attributes)><body><textarea id='draft'>Unsent private draft</textarea></body></html>", baseURL: nil)
        try await requireLoaded(navigation, ready)
        for _ in 0..<2 {
            let active = try await javascript(view, NextModalPage.script, arguments: ["active": true], isolated: true)
            XCTAssertEqual(active as? Bool, true)
        }
        let hiddenValue = try await javascript(view,
            "return {aria: document.documentElement.getAttribute('aria-hidden'), inert: document.documentElement.inert, draft: document.getElementById('draft').value};")
        let hidden = try XCTUnwrap(hiddenValue as? [String: Any])
        XCTAssertEqual(hidden["aria"] as? String, "true")
        XCTAssertEqual(hidden["inert"] as? Bool, true)
        XCTAssertEqual(hidden["draft"] as? String, "Unsent private draft")
        for _ in 0..<2 {
            _ = try await javascript(view, NextModalPage.script, arguments: ["active": false], isolated: true)
        }
        let restoredValue = try await javascript(view,
            "return {aria: document.documentElement.getAttribute('aria-hidden'), inert: document.documentElement.inert, draft: document.getElementById('draft').value};")
        let restored = try XCTUnwrap(restoredValue as? [String: Any])
        if expectedAria is NSNull { XCTAssertTrue(restored["aria"] is NSNull) }
        else { XCTAssertEqual(restored["aria"] as? String, expectedAria as? String) }
        XCTAssertEqual(restored["inert"] as? Bool, expectedInert)
        XCTAssertEqual(restored["draft"] as? String, "Unsent private draft")
    }
    func testPrivateMapTilesRetainSessionWithoutChangingOtherRequests() async throws {
        let base = try XCTUnwrap(URL(string: "http://127.0.0.1:12345/"))
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .nonPersistent()
        let view = WKWebView(frame: CGRect(x: 0, y: 0, width: 480, height: 640), configuration: configuration)
        let ready = expectation(description: "Private map policy document loaded")
        let navigation = Navigation(ready)
        view.navigationDelegate = navigation
        let host = try Host(view)
        defer { view.stopLoading(); view.navigationDelegate = nil; host.close() }
        view.loadHTMLString("<html><body>Private map session fixture</body></html>", baseURL: base)
        try await requireLoaded(navigation, ready)
        let origin = try await javascript(view, "return location.origin;")
        XCTAssertEqual(origin as? String, "http://127.0.0.1:12345")
        _ = try await javascript(view, """
            globalThis.__mapPolicyCalls = [];
            globalThis.fetch = function(input, init) {
                const credentials = init?.credentials ?? (input instanceof Request ? input.credentials : undefined);
                __mapPolicyCalls.push({credentials, redirect:init?.redirect ?? null});
                return Promise.resolve({status:credentials === 'same-origin' ? 200 : 403});
            };
            return true;
            """)
        let script = try XCTUnwrap(NextMapTileAccess.script(for: base))
        _ = try await javascript(view, script + "; return true;")
        let value = try await javascript(view, """
            const tile = await fetch('/api/v1/map/tiles/2/2/2.png', {credentials:'omit'});
            const request = await fetch(new Request('http://127.0.0.1:12345/api/v1/map/tiles/9/81/176.png', {credentials:'omit'}));
            const external = await fetch('https://tiles.example.invalid/2/2/2.png', {credentials:'omit'});
            const otherPort = await fetch('http://127.0.0.1:12346/api/v1/map/tiles/2/2/2.png', {credentials:'omit'});
            const settings = await fetch('/api/v1/config', {credentials:'omit'});
            const write = await fetch('/api/v1/map/tiles/2/2/2.png', {method:'POST', credentials:'omit'});
            return [tile.status,request.status,external.status,otherPort.status,settings.status,write.status];
            """)
        XCTAssertEqual(value as? [Int], [200,200,403,403,403,403])
    }

}
