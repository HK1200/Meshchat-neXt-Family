// SPDX-License-Identifier: 0BSD
import Foundation

/// Local map images use the same private session as the app document.
/// Remote tile services and every other request retain their caller's policy.
enum NextMapTileAccess {
    static func script(for base: URL) -> String? {
        guard base.scheme == "http", base.host == "127.0.0.1",
              base.user == nil, base.password == nil,
              let port = base.port, (1...65535).contains(port),
              let data = try? JSONEncoder().encode("http://127.0.0.1:\(port)"),
              let origin = String(data: data, encoding: .utf8) else { return nil }
        return template.replacingOccurrences(of: "__NEXT_MAP_TILE_ORIGIN__", with: origin)
    }

    static let template = #"""
        (() => {
            const origin = __NEXT_MAP_TILE_ORIGIN__;
            if (location.origin !== origin || typeof globalThis.fetch !== "function") return;
            const original = globalThis.fetch;
            globalThis.fetch = function(input, init) {
                let url;
                try { url = new URL(input instanceof Request ? input.url : input, location.href); }
                catch { return original.call(this, input, init); }
                const method = String(init?.method ?? (input instanceof Request ? input.method : "GET")).toUpperCase();
                const tile = /^\/api\/v1\/map\/tiles\/(?:[0-9]|1[0-9]|2[0-2])\/[0-9]+\/[0-9]+(?:\.png)?$/;
                if (method === "GET" && url.origin === origin && !url.username && !url.password && tile.test(url.pathname)) {
                    return original.call(this, input, {...init, credentials: "same-origin", redirect: "error"});
                }
                return original.call(this, input, init);
            };
        })();
        """#
}
