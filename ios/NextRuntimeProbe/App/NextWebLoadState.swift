import Foundation
import Combine

/// A native fallback remains usable if WebKit cannot provide its remote tree.
@MainActor
final class NextWebLoadState: ObservableObject {
    static let pageReadyScript = """
        const painted = element => {
            if (!element || !Array.from(element.getClientRects()).some(rect => rect.width > 0 && rect.height > 0)) return false;
            for (let current = element; current; current = current.parentElement) {
                const style = getComputedStyle(current);
                if (current.hidden || style.display === 'none' || style.visibility === 'hidden'
                    || style.visibility === 'collapse' || Number(style.opacity) === 0) return false;
            }
            return true;
        };
        const app = document.getElementById('app');
        if (document.readyState !== 'complete' || !app || app.childElementCount === 0
            || painted(document.getElementById('meshchatnext-boot-splash'))) return false;
        // A mounted Vue root can still contain only an empty router container.
        // Ignore inert/aria-hidden: the native loading overlay sets those until
        // this read-only check has recognized actual painted page content.
        const nodes = document.createTreeWalker(app, NodeFilter.SHOW_ELEMENT);
        for (let count = 0, element; count < 4096 && (element = nodes.nextNode()); count++) {
            if (!painted(element)) continue;
            if (element.matches('button,input,textarea,select,img,svg,canvas,iframe,progress,video,audio,[role="button"],[role="status"],[role="alert"]')
                || Array.from(element.childNodes).some(node => node.nodeType === Node.TEXT_NODE && node.nodeValue.trim().length > 0)) return true;
        }
        return false;
        """
    // Store only bounded failure categories. Never collect error messages,
    // stack traces, URLs, DOM text, addresses or conversation contents.
    static let diagnosticsInstallScript = """
        (() => {
            const state = {resources: 0, errors: []};
            globalThis.__nextBootDiagnostics = state;
            addEventListener('error', event => {
                if (event.target !== globalThis) {
                    state.resources = Math.min(99, state.resources + 1);
                    return;
                }
                const allowed = ['Error','TypeError','SyntaxError','RangeError','ReferenceError','URIError','EvalError','AggregateError'];
                const name = allowed.includes(event.error?.name) ? event.error.name : 'Error';
                if (state.errors.length < 4) state.errors.push(name);
            }, true);
        })();
        """
    static let diagnosticsSnapshotScript = """
        const state = globalThis.__nextBootDiagnostics;
        const allowed = ['Error','TypeError','SyntaxError','RangeError','ReferenceError','URIError','EvalError','AggregateError'];
        return JSON.stringify({
            ready: ['loading','interactive','complete'].includes(document.readyState) ? document.readyState : 'unknown',
            appChildren: Math.min(999, document.getElementById('app')?.childElementCount ?? 0),
            resources: Number.isInteger(state?.resources) ? Math.max(0, Math.min(99, state.resources)) : 0,
            errors: Array.isArray(state?.errors) ? state.errors.filter(name => allowed.includes(name)).slice(0,4) : []
        });
        """
    @Published private(set) var loading = true
    @Published private(set) var problem: String?
    @Published private(set) var retryRequest = 0
    private(set) var generation = 0
    private var automaticRetryUsed = false

    var accessibilityValue: String {
        if loading { return "Loading interface" }
        return problem == nil ? "Interface ready" : "Interface unavailable"
    }

    /// A stalled boot and a renderer crash share one automatic recovery budget.
    func startupStalled(_ expected: Int) -> Bool {
        guard expected == generation, loading else { return false }
        guard !automaticRetryUsed else { failed(expected); return false }
        automaticRetryUsed = true
        return true
    }

    @discardableResult
    func begin() -> Int {
        generation += 1
        loading = true
        problem = nil
        return generation
    }

    func ready(_ expected: Int) {
        guard expected == generation else { return }
        loading = false
        problem = nil
        automaticRetryUsed = false
    }

    func failed(_ expected: Int) {
        guard expected == generation else { return }
        loading = false
        problem = "The interface could not load. Your saved conversations and connections are still available."
    }

    func rendererTerminated() -> Bool {
        guard !automaticRetryUsed else { failed(generation); return false }
        automaticRetryUsed = true
        return true
    }

    func retry() {
        automaticRetryUsed = false
        retryRequest += 1
    }
}
