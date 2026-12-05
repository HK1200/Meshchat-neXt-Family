import Foundation
import WebKit

/// A bounded local renderer report contains structure, never page contents.
/// It cannot execute a command supplied over the network or alter a draft.
@MainActor
enum NextWebViewDiagnostics {
    enum Phase: String, Codable { case loaded, rendered, foreground, settled, stalled }
    struct Snapshot: Codable, Equatable {
        let ready: String
        let appChildren: Int
        let appWidth: Int
        let appHeight: Int
        let viewportWidth: Int
        let viewportHeight: Int
        let visibleControls: Int
        let appVisible: Bool
        let rootInert: Bool
        let rootAriaHidden: Bool
        let splashVisible: Bool
        let resources: Int
        let errors: [String]

        static func decode(_ value: Any) -> Self? {
            guard let raw = value as? String, raw.utf8.count <= 4096,
                  let data = raw.data(using: .utf8), let result = try? JSONDecoder().decode(Self.self, from: data),
                  ["loading", "interactive", "complete", "unknown"].contains(result.ready),
                  [result.appChildren, result.appWidth, result.appHeight, result.viewportWidth,
                   result.viewportHeight, result.visibleControls].allSatisfy({ (0...10000).contains($0) }),
                  (0...99).contains(result.resources), result.errors.count <= 4,
                  result.errors.allSatisfy({ ["Error", "TypeError", "SyntaxError", "RangeError", "ReferenceError",
                                            "URIError", "EvalError", "AggregateError"].contains($0) }) else { return nil }
            return result
        }
    }
    struct Entry: Codable {
        let phase: Phase
        let generation: Int
        let snapshot: Snapshot?
        let evaluationFailed: Bool
        let evaluationPending: Bool
        let recordedAt: TimeInterval?
        init(phase: Phase, generation: Int, snapshot: Snapshot?, evaluationFailed: Bool, evaluationPending: Bool = false) {
            self.phase = phase; self.generation = generation; self.snapshot = snapshot
            self.evaluationFailed = evaluationFailed; self.evaluationPending = evaluationPending
            self.recordedAt = Date().timeIntervalSince1970
        }
    }
    static let snapshotScript = """
        const app = document.getElementById('app');
        const root = document.documentElement;
        const splash = document.getElementById('meshchatnext-boot-splash');
        const visible = element => {
            if (!element || element.getClientRects().length === 0) return false;
            for (let current = element; current; current = current.parentElement) {
                const style = getComputedStyle(current);
                if (current.hidden || style.display === 'none' || style.visibility === 'hidden'
                    || style.visibility === 'collapse' || Number(style.opacity) === 0) return false;
            }
            return true;
        };
        const size = value => Number.isFinite(value) ? Math.max(0, Math.min(10000, Math.round(value))) : 0;
        const rect = app?.getBoundingClientRect();
        let controls = 0;
        let inspected = 0;
        if (app) {
            for (const element of app.querySelectorAll('button,input,textarea,a,select')) {
                if (inspected++ >= 10000) break;
                if (visible(element)) controls++;
                if (controls >= 10000) break;
            }
        }
        const state = globalThis.__nextBootDiagnostics;
        const allowed = ['Error','TypeError','SyntaxError','RangeError','ReferenceError','URIError','EvalError','AggregateError'];
        return JSON.stringify({
            ready: ['loading','interactive','complete'].includes(document.readyState) ? document.readyState : 'unknown',
            appChildren: Math.min(10000, app?.childElementCount ?? 0),
            appWidth: size(rect?.width), appHeight: size(rect?.height),
            viewportWidth: size(innerWidth), viewportHeight: size(innerHeight),
            visibleControls: controls, appVisible: visible(app),
            rootInert: root?.inert === true, rootAriaHidden: root?.getAttribute('aria-hidden') === 'true',
            splashVisible: visible(splash),
            resources: Number.isInteger(state?.resources) ? Math.max(0, Math.min(99, state.resources)) : 0,
            errors: Array.isArray(state?.errors) ? state.errors.filter(name => allowed.includes(name)).slice(0,4) : []
        });
        """

    static func record(_ entry: Entry, at file: URL) throws {
        let attributes = try? FileManager.default.attributesOfItem(atPath: file.path)
        let size = (attributes?[.size] as? NSNumber)?.intValue ?? 0
        var entries: [Entry] = []
        if size <= 32768 {
            entries = (try? JSONDecoder().decode([Entry].self, from: Data(contentsOf: file))) ?? []
        }
        entries = Array(entries.suffix(7)); entries.append(entry)
        let data = try JSONEncoder().encode(entries)
        try data.write(to: file, options: .atomic)
        try FileManager.default.setAttributes([.posixPermissions: 0o600,
            .protectionKey: FileProtectionType.completeUntilFirstUserAuthentication], ofItemAtPath: file.path)
        var url = file
        var values = URLResourceValues(); values.isExcludedFromBackup = true
        try url.setResourceValues(values)
    }

    static func capture(_ phase: Phase, generation: Int, in view: WKWebView) {
        func persist(_ snapshot: Snapshot?, pending: Bool) {
            let entry = Entry(phase: phase, generation: generation, snapshot: snapshot,
                evaluationFailed: snapshot == nil && !pending, evaluationPending: pending)
            do {
                let folder = try FileManager.default.url(for: .applicationSupportDirectory,
                    in: .userDomainMask, appropriateFor: nil, create: true)
                try record(entry, at: folder.appendingPathComponent("next-interface-state.json"))
            } catch { print("neXt interface structural report unavailable") }
        }
        // A renderer that never answers must still leave an honest pending
        // observation, distinguishable from a completed evaluation failure.
        persist(nil, pending: true)
        view.callAsyncJavaScript(snapshotScript, arguments: [:], in: nil, in: .page) { result in
            persist((try? result.get()).flatMap(Snapshot.decode), pending: false)
        }
    }
}
