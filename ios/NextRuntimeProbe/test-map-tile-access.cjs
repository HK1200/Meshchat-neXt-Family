// SPDX-License-Identifier: 0BSD
// Run the production Swift raw script in a real JS engine; no network requests.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const text = fs.readFileSync(path.join(__dirname, "App/NextMapTileAccess.swift"), "utf8");
const match = text.match(/static let template = #"""([\s\S]*?)"""#/);
assert.ok(match, "Require the actual production script");
const own = "http://127.0.0.1:12345";
const script = match[1].replace("__NEXT_MAP_TILE_ORIGIN__", JSON.stringify(own));
let passed = 0;
function context(origin = own) {
    const calls = [];
    const original = function(input, init) {
        calls.push({input, init});
        return Promise.resolve({status: init?.credentials === "same-origin" ? 200 : 403});
    };
    const value = {URL, Request, location: {origin, href: origin + "/#/map"}, fetch: original};
    value.globalThis = value;
    if (!process.argv.includes("--without-repair")) vm.runInNewContext(script, value);
    return {value, calls, original};
}
(async () => {
    for (const input of ["/api/v1/map/tiles/2/2/2.png", own + "/api/v1/map/tiles/0/0/0", new URL(own + "/api/v1/map/tiles/22/1/2.png"), new Request(own + "/api/v1/map/tiles/9/81/176.png", {credentials:"omit"})]) {
        const {value, calls} = context();
        const signal = new AbortController().signal;
        const headers = {"X-Test": "private fixture"};
        const options = {credentials:"omit", cache:"no-store", signal, headers};
        const response = await value.fetch(input, options);
        assert.equal(response.status, 200, "Own map tiles must keep the document's private session");
        assert.equal(calls.length, 1); assert.equal(calls[0].input, input);
        assert.equal(calls[0].init.credentials, "same-origin");
        assert.equal(calls[0].init.redirect, "error");
        assert.equal(calls[0].init.signal, signal); assert.equal(calls[0].init.headers, headers);
        assert.equal(calls[0].init.cache, "no-store"); assert.equal(options.credentials, "omit");
        passed++;
    }
    const {value, calls} = context();
    for (const [input, method] of [["https://tiles.example.invalid/2/2/2.png","GET"], ["http://127.0.0.1:12346/api/v1/map/tiles/2/2/2.png","GET"], ["http://localhost:12345/api/v1/map/tiles/2/2/2.png","GET"], [own + "/api/v1/config","GET"], [own + "/api/v1/map/tiles/2/2/2.png","POST"], [own + "/api/v1/map/tiles/23/0/0.png","GET"], [own + "/api/v1/map/tiles/2/2/2.png/other","GET"], ["http://user@127.0.0.1:12345/api/v1/map/tiles/2/2/2.png","GET"], [own + "/api/v1/map/%74iles/2/2/2.png","GET"], [own + "/api/v1/map/tiles/2/2/2.png","DELETE"]]) {
        const options = {credentials:"omit", method};
        const response = await value.fetch(input, options);
        assert.equal(response.status, 403);
        assert.equal(calls.at(-1).init, options, "Unrelated requests retain the exact caller options");
        passed++;
    }
    const foreign = context("https://other.example.invalid");
    assert.equal(foreign.value.fetch, foreign.original, "Never install the bridge in a foreign document"); passed++;
    console.log(JSON.stringify({ok:true,passed_cases:passed,network_used:false}));
})().catch(error => { console.error(error); process.exitCode = 1; });
