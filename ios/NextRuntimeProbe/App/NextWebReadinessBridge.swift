import Foundation
import WebKit

/// A late render can recover the native fallback without reloading a draft.
/// The isolated script sends one constant hint; native code rechecks the page.
@MainActor
final class NextWebReadinessBridge: NSObject, WKScriptMessageHandler {
    static let handler = "nextPageReady"
    static let installScript = """
        (() => {
            let sent = false;
            const rendered = () => { \(NextWebLoadState.pageReadyScript) };
            const check = () => {
                if (sent || !rendered()) return;
                sent = true;
                observer.disconnect();
                removeEventListener('load', check);
                removeEventListener('transitionend', check);
                removeEventListener('animationend', check);
                globalThis.webkit.messageHandlers.nextPageReady.postMessage('ready');
            };
            const observer = new MutationObserver(check);
            observer.observe(document, {subtree: true, childList: true, attributes: true,
                attributeFilter: ['hidden', 'class', 'style']});
            addEventListener('load', check, {once: true});
            addEventListener('transitionend', check);
            addEventListener('animationend', check);
            check();
        })();
        """
    private let base: URL
    private let onReady: (WKWebView) -> Void

    init(base: URL, onReady: @escaping (WKWebView) -> Void) {
        self.base = base; self.onReady = onReady
        super.init()
    }

    func install(in configuration: WKWebViewConfiguration) {
        configuration.userContentController.add(self, contentWorld: .defaultClient, name: Self.handler)
        configuration.userContentController.addUserScript(WKUserScript(source: Self.installScript,
            injectionTime: .atDocumentStart, forMainFrameOnly: true, in: .defaultClient))
    }

    static func accepts(mainFrame: Bool, scheme: String, host: String, port: Int,
                        base: URL, body: Any) -> Bool {
        mainFrame && scheme == "http" && host == "127.0.0.1" &&
        base.scheme == scheme && base.host == host && base.port == port &&
        (body as? String) == "ready"
    }

    func userContentController(_ userContentController: WKUserContentController,
                               didReceive message: WKScriptMessage) {
        let origin = message.frameInfo.securityOrigin
        guard Self.accepts(mainFrame: message.frameInfo.isMainFrame, scheme: origin.protocol,
                           host: origin.host, port: origin.port, base: base, body: message.body),
              let view = message.webView else { return }
        onReady(view)
    }
}
