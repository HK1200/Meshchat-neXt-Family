import XCTest
import WebKit
import Network
import UIKit

/// A private loopback page exercises the actual WebKit/native bridge, rather
/// than treating the separately passing JavaScript and file tests as proof.
@MainActor
final class WebPreferencesBridgeTests: XCTestCase {
    private final class Navigation: NSObject, WKNavigationDelegate {
        let finished: XCTestExpectation
        private(set) var completed = false
        var error: Error?
        init(_ finished: XCTestExpectation) { self.finished = finished }
        private func complete(_ error: Error? = nil) {
            guard !completed else { return }
            self.error = error; completed = true; finished.fulfill()
        }
        func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) { complete() }
        func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { complete(error) }
        func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { complete(error) }
        func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
            complete(NSError(domain: "NextPrivateWebKitTest", code: 1,
                userInfo: [NSLocalizedDescriptionKey: "Web content process terminated before the private page loaded"]))
        }
    }
    private var pages: [(view: WKWebView, window: UIWindow, navigation: Navigation)] = []
    private func loopbackPage(body: String = "<!doctype html><html><body>Private preference bridge</body></html>") async throws -> (NWListener, URL) {
        let parameters = NWParameters.tcp
        parameters.requiredLocalEndpoint = .hostPort(host: "127.0.0.1", port: .any)
        let listener = try NWListener(using: parameters)
        let ready = expectation(description: "Private HTTP fixture listening")
        listener.stateUpdateHandler = { state in if case .ready = state { ready.fulfill() } }
        listener.newConnectionHandler = { connection in
            connection.start(queue: DispatchQueue(label: "next-preferences-private-http"))
            connection.receive(minimumIncompleteLength: 1, maximumLength: 8192) { _, _, _, _ in
                let response = "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: \(body.utf8.count)\r\nConnection: close\r\n\r\n" + body
                connection.send(content: Data(response.utf8), completion: .contentProcessed { _ in connection.cancel() })
            }
        }
        listener.start(queue: DispatchQueue(label: "next-preferences-private-listener"))
        await fulfillment(of: [ready], timeout: 10)
        let port = try XCTUnwrap(listener.port)
        return (listener, try XCTUnwrap(URL(string: "http://127.0.0.1:\(port.rawValue)/")))
    }
    private func page(_ url: URL, folder: URL, readiness: NextWebReadinessBridge? = nil) async throws -> WKWebView {
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .nonPersistent()
        let bridge = NextWebPreferencesBridge(base: url, folder: folder, onError: {})
        try bridge.install(in: configuration)
        readiness?.install(in: configuration)
        let view = WKWebView(frame: CGRect(x: 0, y: 0, width: 480, height: 640), configuration: configuration)
        let loaded = expectation(description: "Private page loaded")
        let navigation = Navigation(loaded)
        view.navigationDelegate = navigation
        let scene = try XCTUnwrap(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
            .first(where: { $0.activationState == .foregroundActive }))
        let window = UIWindow(windowScene: scene)
        window.frame = scene.coordinateSpace.bounds
        let controller = UIViewController(); controller.view = view
        window.rootViewController = controller
        pages.append((view, window, navigation))
        window.makeKeyAndVisible()
        controller.view.frame = window.bounds
        controller.view.setNeedsLayout(); controller.view.layoutIfNeeded()
        XCTAssertGreaterThan(view.bounds.width, 0)
        XCTAssertGreaterThan(view.bounds.height, 0)
        view.load(URLRequest(url: url))
        await fulfillment(of: [loaded], timeout: 90)
        guard navigation.completed else { throw URLError(.timedOut) }
        if let error = navigation.error { throw error }
        return view
    }
    private func javascript(_ view: WKWebView, _ source: String, arguments: [String: Any] = [:]) async throws -> Any {
        // Force the completion-handler overload. With its default nil callback,
        // Swift can otherwise select the Void method even beside try/await.
        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Any, Error>) in
            view.callAsyncJavaScript(source, arguments: arguments, in: nil, in: .page) { result in
                continuation.resume(with: result)
            }
        }
    }
    func testLateRenderedPageClearsFallbackWithoutReloadingItsDraft() async throws {
        executionTimeAllowance = 240
        let previousWindow = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
            .flatMap(\.windows).first(where: \.isKeyWindow)
        defer {
            for page in pages {
                page.view.stopLoading()
                page.view.configuration.userContentController.removeScriptMessageHandler(forName: "nextPreferences", contentWorld: .page)
                page.view.configuration.userContentController.removeScriptMessageHandler(forName: NextWebReadinessBridge.handler, contentWorld: .defaultClient)
                page.view.navigationDelegate = nil
                page.window.isHidden = true; page.window.rootViewController = nil
            }
            pages.removeAll(); previousWindow?.makeKey()
        }
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: folder) }
        let body = "<!doctype html><html><body><div id='meshchatnext-boot-splash'>Loading</div><div id='app'><textarea id='draft'>Unsent private draft</textarea></div></body></html>"
        let (listener, url) = try await loopbackPage(body: body)
        defer { listener.cancel() }
        let state = NextWebLoadState()
        let generation = state.begin()
        let recovered = expectation(description: "Late rendered document notifies native fallback")
        var signals = 0
        let readiness = NextWebReadinessBridge(base: url) { _ in
            signals += 1
            state.ready(generation)
            recovered.fulfill()
        }
        let view = try await page(url, folder: folder, readiness: readiness)
        XCTAssertEqual(signals, 0, "A visible startup splash is not a ready interface")
        state.failed(generation)
        XCTAssertEqual(state.accessibilityValue, "Interface unavailable")
        let privateBridge = try await javascript(view, "return typeof globalThis.webkit?.messageHandlers?.nextPageReady === 'undefined';")
        XCTAssertEqual(privateBridge as? Bool, true, "The page world cannot forge the isolated readiness hint")
        _ = try await javascript(view, "document.getElementById('draft').value = 'Preserved after slow startup'; document.getElementById('meshchatnext-boot-splash').remove(); return true;")
        await fulfillment(of: [recovered], timeout: 30)
        XCTAssertEqual(state.accessibilityValue, "Interface ready")
        XCTAssertNil(state.problem)
        XCTAssertEqual(view.url, url)
        let draft = try await javascript(view, "document.getElementById('app').className = 'ready'; return document.getElementById('draft').value;")
        XCTAssertEqual(draft as? String, "Preserved after slow startup")
        XCTAssertEqual(signals, 1)
    }

    func testStructuralDiagnosticsDistinguishVisibleHiddenAndEmptyPagesWithoutPrivateContents() async throws {
        executionTimeAllowance = 240
        let previousWindow = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
            .flatMap(\.windows).first(where: \.isKeyWindow)
        defer {
            for page in pages {
                page.view.stopLoading()
                page.view.configuration.userContentController.removeScriptMessageHandler(forName: "nextPreferences", contentWorld: .page)
                page.view.navigationDelegate = nil
                page.window.isHidden = true; page.window.rootViewController = nil
            }
            pages.removeAll(); previousWindow?.makeKey()
        }
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: folder) }
        let body = "<!doctype html><html><body><div id='app'><textarea id='draft'>PRIVATE-DRAFT-NEVER-LOG</textarea><button>Private recipient</button></div></body></html>"
        let (listener, url) = try await loopbackPage(body: body)
        defer { listener.cancel() }
        let view = try await page(url, folder: folder)
        let raw = try await javascript(view, NextWebViewDiagnostics.snapshotScript)
        let first = try XCTUnwrap(NextWebViewDiagnostics.Snapshot.decode(raw))
        XCTAssertEqual(first.ready, "complete")
        XCTAssertEqual(first.appChildren, 2)
        XCTAssertTrue(first.appVisible)
        XCTAssertGreaterThan(first.appWidth, 0)
        XCTAssertGreaterThan(first.appHeight, 0)
        XCTAssertEqual(first.visibleControls, 2)
        XCTAssertFalse((raw as? String)?.contains("PRIVATE-DRAFT") ?? true)
        let draft = try await javascript(view, "return document.getElementById('draft').value;")
        XCTAssertEqual(draft as? String, "PRIVATE-DRAFT-NEVER-LOG", "Diagnostics must not alter an unsent draft")
        _ = try await javascript(view, "document.getElementById('app').style.display = 'none'; return true;")
        let hidden = try await javascript(view, NextWebViewDiagnostics.snapshotScript)
        let second = try XCTUnwrap(NextWebViewDiagnostics.Snapshot.decode(hidden))
        XCTAssertFalse(second.appVisible)
        XCTAssertEqual(second.visibleControls, 0)
        XCTAssertEqual(second.appChildren, 2)
        _ = try await javascript(view, "document.getElementById('app').replaceChildren(); return true;")
        let empty = try await javascript(view, NextWebViewDiagnostics.snapshotScript)
        XCTAssertEqual(try XCTUnwrap(NextWebViewDiagnostics.Snapshot.decode(empty)).appChildren, 0)
    }

    func testReadinessSignalRequiresTheExactLocalMainFrame() throws {
        let base = try XCTUnwrap(URL(string: "http://127.0.0.1:17893/"))
        func accepts(_ main: Bool = true, _ scheme: String = "http", _ host: String = "127.0.0.1",
                     _ port: Int = 17893, _ body: Any = "ready") -> Bool {
            NextWebReadinessBridge.accepts(mainFrame: main, scheme: scheme, host: host,
                                          port: port, base: base, body: body)
        }
        XCTAssertTrue(accepts())
        XCTAssertFalse(accepts(false))
        XCTAssertFalse(accepts(true, "https"))
        XCTAssertFalse(accepts(true, "http", "localhost"))
        XCTAssertFalse(accepts(true, "http", "127.0.0.1", 17894))
        XCTAssertFalse(accepts(true, "http", "127.0.0.1", 17893, ["ready": true]))
        XCTAssertFalse(accepts(true, "http", "127.0.0.1", 17893, true))
    }

    func testRealWebKitBridgePersistsRestoresAndRejectsChildFrames() async throws {
        executionTimeAllowance = 240
        let previousWindow = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
            .flatMap(\.windows).first(where: \.isKeyWindow)
        defer {
            for page in pages {
                page.view.stopLoading()
                page.view.configuration.userContentController.removeScriptMessageHandler(forName: "nextPreferences", contentWorld: .page)
                page.view.navigationDelegate = nil
                page.window.isHidden = true; page.window.rootViewController = nil
            }
            pages.removeAll(); previousWindow?.makeKey()
        }
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent("next-webkit-preferences-" + UUID().uuidString)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: folder) }
        let (server, url) = try await loopbackPage()
        defer { server.cancel() }
        let view = try await page(url, folder: folder)
        let features = "{\"reticulum\":true,\"meshcore\":false,\"sip\":false}"
        _ = try await javascript(view, "localStorage.setItem(key, value); return true;", arguments: ["key": NextWebPreferences.featureKey, "value": features])
        var persisted = false
        for _ in 0..<200 {
            if (try? NextWebPreferences(folder: folder).values[NextWebPreferences.featureKey]) == features { persisted = true; break }
            try await Task.sleep(for: .milliseconds(25))
        }
        XCTAssertTrue(persisted, "The real WebKit write was not acknowledged into the private preference file")
        let (secondServer, secondURL) = try await loopbackPage()
        defer { secondServer.cancel() }
        XCTAssertNotEqual(url.port, secondURL.port)
        let restored = try await page(secondURL, folder: folder)
        let value = try await javascript(restored, "return localStorage.getItem(key);", arguments: ["key": NextWebPreferences.featureKey])
        XCTAssertEqual(value as? String, features)
        let child = try await javascript(restored, """
            return await new Promise((resolve, reject) => {
                const child = document.createElement('iframe');
                const deadline = setTimeout(() => reject(new Error('No child bridge reply')), 5000);
                window.addEventListener('message', event => {
                    if (event.source === child.contentWindow && ['accepted','rejected'].includes(event.data)) {
                        clearTimeout(deadline); child.remove(); resolve(event.data);
                    }
                });
                child.srcdoc = '<script>window.webkit.messageHandlers.nextPreferences.postMessage({op:"clear"}).then(()=>parent.postMessage("accepted","*"),()=>parent.postMessage("rejected","*"));<\\/script>';
                document.body.appendChild(child);
            });
            """)
        XCTAssertEqual(child as? String, "rejected", "A child frame must not change private native preferences")
        XCTAssertEqual(try NextWebPreferences(folder: folder).values[NextWebPreferences.featureKey], features)
    }
}
