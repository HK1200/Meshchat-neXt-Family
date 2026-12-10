import SwiftUI
import UIKit
import WebKit

@main
struct FamilyPreviewApp: App {
    @StateObject private var readiness = PreviewReadiness()

    var body: some Scene {
        WindowGroup {
            VStack(spacing: 0) {
                Text("iOS preview · Sample data only")
                    .font(.footnote.weight(.semibold))
                    .padding(.horizontal, 12)
                    .padding(.vertical, 8)
                    .frame(maxWidth: .infinity)
                    .background(.thinMaterial)
                    .accessibilityAddTraits(.isHeader)

                if let assets = Bundle.main.url(forResource: "assets", withExtension: nil) {
                    if readiness.ready {
                        Text("Sample interface ready")
                            .font(.caption)
                            .accessibilityIdentifier("family-preview-interface-ready")
                    } else if let failure = readiness.failure {
                        Text(failure).font(.caption).foregroundStyle(.red)
                            .accessibilityIdentifier("family-preview-interface-error")
                    } else {
                        Text("Loading sample interface…").font(.caption)
                            .accessibilityIdentifier("family-preview-interface-loading")
                    }
                    FamilyWebView(assets: assets, readiness: readiness)
                } else {
                    ContentUnavailableView(
                        "Family interface unavailable",
                        systemImage: "folder",
                        description: Text("The preview bundle is missing its Family assets.")
                    )
                }
            }
        }
    }
}

private final class PreviewReadiness: ObservableObject {
    @Published var ready = false
    @Published var failure: String?

    func receive(_ body: Any) {
        guard let value = body as? [String: String], let state = value["state"] else { return }
        switch state {
        case "ready": ready = true; failure = nil
        case "error":
            ready = false
            failure = String((value["detail"] ?? "Sample interface could not load").prefix(180))
        default: break
        }
    }
}

private struct FamilyWebView: UIViewRepresentable {
    let assets: URL
    @ObservedObject var readiness: PreviewReadiness

    func makeCoordinator() -> Coordinator {
        Coordinator(assets: assets, readiness: readiness)
    }

    func makeUIView(context: Context) -> WKWebView {
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .default()
        configuration.userContentController.add(context.coordinator, name: "previewTheme")
        configuration.userContentController.add(context.coordinator, name: "previewReadiness")
        configuration.userContentController.addUserScript(WKUserScript(
            source: Self.readinessScript,
            injectionTime: .atDocumentStart,
            forMainFrameOnly: true
        ))
        let savedTheme = UserDefaults.standard.string(forKey: "previewTheme")
        let theme = savedTheme == "night" ? "night" : savedTheme == "day" ? "day" : ""
        configuration.userContentController.addUserScript(WKUserScript(
            source: "try { localStorage.setItem('next-family-theme', '\(theme)'); } catch {}",
            injectionTime: .atDocumentStart,
            forMainFrameOnly: true
        ))
        configuration.setURLSchemeHandler(context.coordinator, forURLScheme: FamilyAssets.scheme)
        configuration.preferences.javaScriptCanOpenWindowsAutomatically = false
        configuration.defaultWebpagePreferences.preferredContentMode = .mobile
        if let script = Self.layoutScript() {
            configuration.userContentController.addUserScript(script)
        }

        let webView = WKWebView(frame: .zero, configuration: configuration)
        webView.navigationDelegate = context.coordinator
        webView.uiDelegate = context.coordinator
        webView.scrollView.contentInsetAdjustmentBehavior = .never
        webView.load(URLRequest(url: FamilyAssets.entryPoint))
        return webView
    }

    func updateUIView(_ webView: WKWebView, context: Context) {}

    // Observe the real sample DOM before XCTest asks WebKit for its tree.
    // This does not create contacts, change theme or synthesize a button.
    private static let readinessScript = #"""
        (() => {
            if (location.href !== 'family://bundle/index.html') return;
            let finished = false, observer, timer;
            const report = (state, detail = '') => {
                if (finished) return;
                finished = true;
                observer?.disconnect();
                clearInterval(timer);
                window.webkit.messageHandlers.previewReadiness.postMessage({state, detail});
            };
            addEventListener('error', event => report('error', String(event.message || 'Script error')));
            addEventListener('unhandledrejection', () => report('error', 'Sample script rejected a promise'));
            const inspect = () => {
                if (finished) return;
                const button = document.querySelector('button[aria-label="Text Mom"]');
                if (!button || document.readyState !== 'complete') return;
                const rect = button.getBoundingClientRect();
                if (rect.width > 0 && rect.height > 0 && !button.disabled) report('ready');
            };
            addEventListener('DOMContentLoaded', () => {
                if (finished) return;
                observer = new MutationObserver(inspect);
                observer.observe(document.documentElement, {subtree: true, childList: true, attributes: true});
                timer = setInterval(inspect, 250);
                inspect();
            }, {once: true});
            addEventListener('load', inspect, {once: true});
            setTimeout(() => report('error', 'Sample interface did not become ready within three minutes'), 180000);
        })();
        """#

    private static func layoutScript() -> WKUserScript? {
        guard let url = Bundle.main.url(forResource: "FamilyPreview", withExtension: "css"),
              let css = try? String(contentsOf: url, encoding: .utf8),
              let encoded = try? JSONEncoder().encode(css),
              let literal = String(data: encoded, encoding: .utf8) else {
            return nil
        }
        let source = """
            if (location.href === "family://bundle/index.html") {
                const style = document.createElement("style");
                style.textContent = \(literal);
                document.head.appendChild(style);
                document.getElementById("theme-toggle").addEventListener("click", () => {
                    window.webkit.messageHandlers.previewTheme.postMessage(document.documentElement.dataset.theme);
                });
            }
            """
        return WKUserScript(source: source, injectionTime: .atDocumentEnd, forMainFrameOnly: true)
    }

    final class Coordinator: NSObject, WKNavigationDelegate, WKUIDelegate, WKURLSchemeHandler, WKScriptMessageHandler {
        private let assets: FamilyAssets
        private let readiness: PreviewReadiness

        init(assets: URL, readiness: PreviewReadiness) {
            self.assets = FamilyAssets(directory: assets)
            self.readiness = readiness
        }

        func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
            if message.name == "previewReadiness" {
                guard message.frameInfo.isMainFrame,
                      message.frameInfo.request.url == FamilyAssets.entryPoint else { return }
                readiness.receive(message.body)
                return
            }
            guard message.name == "previewTheme", message.frameInfo.isMainFrame,
                  message.frameInfo.request.url == FamilyAssets.entryPoint,
                  let theme = message.body as? String, ["day", "night"].contains(theme) else {
                return
            }
            UserDefaults.standard.set(theme, forKey: "previewTheme")
        }

        func webView(
            _ webView: WKWebView,
            decidePolicyFor navigationAction: WKNavigationAction,
            decisionHandler: @escaping (WKNavigationActionPolicy) -> Void
        ) {
            let allowed = navigationAction.targetFrame?.isMainFrame == true
                && navigationAction.request.url == FamilyAssets.entryPoint
            decisionHandler(allowed ? .allow : .cancel)
        }

        func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
            readiness.receive(["state": "error", "detail": error.localizedDescription])
        }

        func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
            readiness.receive(["state": "error", "detail": error.localizedDescription])
        }

        func webView(
            _ webView: WKWebView,
            runJavaScriptAlertPanelWithMessage message: String,
            initiatedByFrame frame: WKFrameInfo,
            completionHandler: @escaping () -> Void
        ) {
            guard frame.isMainFrame, frame.request.url == FamilyAssets.entryPoint,
                  let presenter = webView.window?.rootViewController,
                  presenter.presentedViewController == nil else {
                completionHandler()
                return
            }
            let alert = UIAlertController(title: nil, message: message, preferredStyle: .alert)
            alert.addAction(UIAlertAction(title: "OK", style: .default) { _ in completionHandler() })
            presenter.present(alert, animated: true)
        }

        func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
            do {
                let (response, data) = try assets.response(to: task.request)
                task.didReceive(response)
                task.didReceive(data)
                task.didFinish()
            } catch {
                task.didFailWithError(error)
            }
        }

        func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {
            // The handler completes each local read before returning.
        }
    }
}
