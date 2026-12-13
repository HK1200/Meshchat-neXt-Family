import XCTest
import SwiftUI
import WebKit
import Network
@testable import NextRuntimeProbe

/// Exercise the real UIViewRepresentable and its navigation coordinator in an
/// owned simulator. These are routing checks, not physical notification proof.
private final class NativeRouteHTTPServer: @unchecked Sendable {
    let listener: NWListener
    let capability = String(repeating: "A", count: 43)
    private let queue = DispatchQueue(label: "next-native-route-private-http")
    private let html = """
        <!doctype html><html><body><div id="app">
        <main><button>Private chat fixture</button>
        <textarea id="draft">Initial private draft</textarea></main>
        </div></body></html>
        """
    init(ready: XCTestExpectation) throws {
        let parameters = NWParameters.tcp
        parameters.requiredLocalEndpoint = .hostPort(host: "127.0.0.1", port: .any)
        listener = try NWListener(using: parameters)
        listener.stateUpdateHandler = { state in
            if case .ready = state { ready.fulfill() }
        }
        listener.newConnectionHandler = { [weak self] connection in
            guard let self else { connection.cancel(); return }
            connection.start(queue: self.queue)
            self.receive(connection, bytes: Data())
        }
        listener.start(queue: queue)
    }
    private func receive(_ connection: NWConnection, bytes: Data) {
        connection.receive(minimumIncompleteLength: 1, maximumLength: 16_384) { [weak self] chunk, _, complete, error in
            guard let self, error == nil else { connection.cancel(); return }
            var request = bytes
            if let chunk { request.append(chunk) }
            guard request.count <= 16_384 else { connection.cancel(); return }
            guard request.range(of: Data("\r\n\r\n".utf8)) != nil else {
                if complete { connection.cancel() }
                else { self.receive(connection, bytes: request) }
                return
            }
            let headers = String(decoding: request, as: UTF8.self)
            let lower = headers.lowercased()
            let authorized = lower.contains("x-next-session: " + self.capability.lowercased())
                || lower.contains("next_route_fixture=" + self.capability.lowercased())
            let body: String
            let type: String
            let status: String
            if !authorized {
                body = "Private fixture authorization required"; type = "text/plain"; status = "403 Forbidden"
            } else if headers.hasPrefix("GET /api/v1/status ") {
                body = "{}"; type = "application/json"; status = "200 OK"
            } else {
                body = self.html; type = "text/html; charset=utf-8"; status = "200 OK"
            }
            let response = "HTTP/1.1 \(status)\r\nContent-Type: \(type)\r\nContent-Length: \(body.utf8.count)\r\nCache-Control: no-store\r\nSet-Cookie: next_route_fixture=\(self.capability); Path=/; HttpOnly; SameSite=Strict\r\nConnection: close\r\n\r\n" + body
            connection.send(content: Data(response.utf8), completion: .contentProcessed { _ in connection.cancel() })
        }
    }
    func close() {
        listener.newConnectionHandler = nil
        listener.stateUpdateHandler = nil
        listener.cancel()
    }
}


@MainActor
final class NativeNotificationRouteTests: XCTestCase {
    @MainActor private final class Model: ObservableObject {
        @Published var url: URL
        let loadState = NextRuntimeProbe.NextWebLoadState()
        let preferencesFolder: URL
        let http: NextRuntimeProbe.NextHTTP
        var errors: [String] = []
        init(url: URL, preferencesFolder: URL, http: NextRuntimeProbe.NextHTTP) {
            self.url = url; self.preferencesFolder = preferencesFolder; self.http = http
        }
    }

    @MainActor private struct Page: View {
        @ObservedObject var model: Model
        var body: some View {
            NextRuntimeProbe.ProbeWebView(url: model.url, appActive: true,
                modalPresented: false, loadState: model.loadState,
                onExport: { _ in model.errors.append("Unexpected export") },
                onExportError: { model.errors.append($0) },
                onPreferencesError: { model.errors.append($0) },
                onExternalLink: { _ in model.errors.append("Unexpected external route") },
                preferencesFolder: model.preferencesFolder, http: model.http)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    private func javascript(_ view: WKWebView, _ source: String,
                            arguments: [String: Any] = [:]) async throws -> Any {
        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Any, Error>) in
            view.callAsyncJavaScript(source, arguments: arguments, in: nil, in: .page) {
                continuation.resume(with: $0)
            }
        }
    }

    private func waitFor(_ seconds: TimeInterval,
                         _ condition: @MainActor () async throws -> Bool) async throws -> Bool {
        let end = ContinuousClock.now.advanced(by: .milliseconds(Int64(seconds * 1000)))
        while ContinuousClock.now < end {
            try Task.checkCancellation()
            if try await condition() { return true }
            try await Task.sleep(for: .milliseconds(100))
        }
        return false
    }

    private func webViews(_ root: UIView) -> [WKWebView] {
        var pending = [root], result: [WKWebView] = [], count = 0
        while let view = pending.popLast(), count < 4096 {
            count += 1
            if let web = view as? WKWebView { result.append(web) }
            pending.append(contentsOf: view.subviews)
        }
        return result
    }

    private func usable(_ view: WKWebView, model: Model) async -> Bool {
        guard !model.loadState.loading, model.loadState.problem == nil,
              !view.accessibilityElementsHidden else { return false }
        return (try? await javascript(view, """
            const root = document.querySelector('#app');
            const input = document.querySelector('#draft');
            return document.readyState === 'complete' && !!root && !!input
                && root.getBoundingClientRect().width > 0
                && input.getBoundingClientRect().height > 0
                && !document.documentElement.inert
                && document.documentElement.getAttribute('aria-hidden') !== 'true';
            """)) as? Bool == true
    }

    private func exerciseRoute(alreadyOpenInPage: Bool, retryAfterRoute: Bool = false) async throws {
        executionTimeAllowance = 240
        #if targetEnvironment(simulator)
        XCTAssertTrue(NextRuntimeProbe.NextNativeModelHost.active)
        guard NextRuntimeProbe.NextNativeModelHost.active else { throw URLError(.unsupportedURL) }
        #else
        XCTFail("This fixture may run only in a disposable simulator")
        throw URLError(.unsupportedURL)
        #endif

        // This case owns a separate authenticated client and settings folder.
        // It never starts CPython or reconfigures the shared app's runtime.
        let http = NextRuntimeProbe.NextHTTP()

        let listening = expectation(description: "Private native-route HTTP fixture ready")
        let server = try NativeRouteHTTPServer(ready: listening)
        defer { server.close() }
        let listeningResult = await XCTWaiter.fulfillment(of: [listening], timeout: 10)
        XCTAssertEqual(listeningResult, .completed)
        guard listeningResult == .completed else { throw URLError(.timedOut) }
        let port = try XCTUnwrap(server.listener.port)
        let origin = try XCTUnwrap(URL(string: "http://127.0.0.1:\(port.rawValue)"))
        var initial = URLComponents(url: origin, resolvingAgainstBaseURL: false)!
        initial.path = "/"; initial.fragment = "/messages/first-private-fixture"
        let first = try XCTUnwrap(initial.url)
        let data = try JSONSerialization.data(withJSONObject: ["version": 1, "generation": next_probe_listener_generation(),
            "pid": ProcessInfo.processInfo.processIdentifier, "origin": origin.absoluteString,
            "instance": String(repeating: "b", count: 32), "capability": server.capability])
        try http.configure(data, for: first)

        let preferences = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: preferences, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: preferences) }
        let model = Model(url: first, preferencesFolder: preferences, http: http)
        let scene = try XCTUnwrap(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
            .first(where: { $0.activationState == .foregroundActive }))
        let previous = scene.windows.first(where: \.isKeyWindow)
        let window = UIWindow(windowScene: scene)
        window.frame = scene.coordinateSpace.bounds
        let controller = UIHostingController(rootView: Page(model: model))
        window.rootViewController = controller
        window.makeKeyAndVisible(); controller.view.layoutIfNeeded()
        defer {
            for view in webViews(controller.view) { view.stopLoading() }
            window.isHidden = true; window.rootViewController = nil
            previous?.makeKeyAndVisible()
        }
        var page: WKWebView?
        let firstLoaded = try await waitFor(90) {
            controller.view.layoutIfNeeded()
            let candidates = self.webViews(controller.view)
            guard candidates.count == 1 else { return false }
            page = candidates[0]
            return await self.usable(candidates[0], model: model)
        }
        XCTAssertTrue(firstLoaded, "The actual native view must finish its initial page before routing")
        guard firstLoaded else { return }
        let view = try XCTUnwrap(page)
        let draft = "Unsent private route fixture"
        _ = try await javascript(view, "document.querySelector('#draft').value = value; return true;", arguments: ["value": draft])
        let initialGeneration = model.loadState.generation
        var target = URLComponents(url: first, resolvingAgainstBaseURL: false)!
        target.fragment = "/messages?meshcore=" + String(repeating: "7", count: 64) + "&meshcoreRadio=default"
        let destination = try XCTUnwrap(target.url)
        if alreadyOpenInPage {
            // Vue can already be at the target while the native requestedURL
            // still names its first conversation. This changes no document.
            _ = try await javascript(view, "history.replaceState(null, '', target); return location.hash;",
                                     arguments: ["target": destination.absoluteString])
        }
        model.url = destination
        let becameUsable = try await waitFor(15) {
            guard view.url?.fragment == destination.fragment,
                  model.loadState.generation > initialGeneration else { return false }
            return await self.usable(view, model: model)
        }
        XCTAssertTrue(becameUsable,
            "Native chat routing must clear loading and both input/accessibility suppression within fifteen seconds")
        guard becameUsable else { return }
        XCTAssertEqual(view.url?.fragment, destination.fragment)
        XCTAssertTrue(model.errors.isEmpty)
        let savedDraft = try await javascript(view, "return document.querySelector('#draft').value;")
        XCTAssertEqual(savedDraft as? String, draft, "Changing a native chat route must preserve its draft")
        if retryAfterRoute {
            let previousGeneration = model.loadState.generation
            model.loadState.retry()
            let reloaded = try await waitFor(15) {
                guard model.loadState.generation > previousGeneration else { return false }
                return await self.usable(view, model: model)
            }
            XCTAssertTrue(reloaded, "An explicit Retry must still reload and release the interface")
            let newDraft = try await javascript(view, "return document.querySelector('#draft').value;")
            XCTAssertEqual(newDraft as? String, "Initial private draft", "Retry must recreate the document rather than silently becoming a fragment-only change")
        }
    }

    func testNativeFragmentRouteLeavesTheRealChatViewUsable() async throws {
        try await exerciseRoute(alreadyOpenInPage: false)
    }
    func testNativeRouteToAlreadyOpenChatPreservesInputAndDraft() async throws {
        try await exerciseRoute(alreadyOpenInPage: true)
    }
    func testExplicitNativeRetryStillReloadsTheDocument() async throws {
        try await exerciseRoute(alreadyOpenInPage: true, retryAfterRoute: true)
    }
    func testFragmentRoutingCannotChangeTheOriginOrDocument() throws {
        let base = try XCTUnwrap(URL(string: "http://127.0.0.1:39821/#/messages/first"))
        let target = try XCTUnwrap(URL(string: "http://127.0.0.1:39821/#/messages/second"))
        XCTAssertTrue(ProbeWebView.NavigationGuard.canChangeFragment(from: base, to: target))
        XCTAssertTrue(ProbeWebView.NavigationGuard.canChangeFragment(from: target, to: target))
        XCTAssertFalse(ProbeWebView.NavigationGuard.canChangeFragment(from: nil, to: target))
        for value in ["http://127.0.0.1:39822/#/messages/second",
                      "http://localhost:39821/#/messages/second",
                      "https://127.0.0.1:39821/#/messages/second",
                      "http://127.0.0.1:39821/other#/messages/second",
                      "http://127.0.0.1:39821/?other=1#/messages/second",
                      "http://test@127.0.0.1:39821/#/messages/second",
                      "http://test:private@127.0.0.1:39821/#/messages/second",
                      "https://example.invalid/#/messages/second"] {
            let other = try XCTUnwrap(URL(string: value))
            XCTAssertFalse(ProbeWebView.NavigationGuard.canChangeFragment(from: base, to: other))
            XCTAssertFalse(ProbeWebView.NavigationGuard.canChangeFragment(from: other, to: target))
        }
    }
}
