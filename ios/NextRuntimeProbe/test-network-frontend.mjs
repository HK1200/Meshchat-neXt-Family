// SPDX-License-Identifier: 0BSD
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';

const adapter = fs.readFileSync(new URL('./network_frontend.py', import.meta.url), 'utf8');
const pins = [...adapter.matchAll(/^CHUNK = ['"](assets\/RNPathPage-[A-Za-z0-9_-]{8}\.js)['"]$/gm)];
assert.equal(pins.length, 1, 'The production network adapter must pin exactly one reviewed asset');
const file = path.join(process.argv[2], pins[0][1]);
const source = fs.readFileSync(file, 'utf8');
const start = source.indexOf('async dropPath(');
const end = source.indexOf(',calculateRate(', start);
assert(start > 0 && end > start);
const mutations = [], notices = [], confirmations = [];
const methods = vm.runInNewContext('({' + source.slice(start, end) + '})', {
    window: { api: { post: async (route, payload) => { mutations.push([route, payload]); return { data: { success: true } }; } } },
    r: value => value,
    i: { error: message => notices.push(message), success: () => {} },
    t: { confirm: async message => { confirmations.push(message); return true; } },
});
const context = { remoteHash: ' ab'.padEnd(34, 'a'), requestHash: 'b'.repeat(32), dropViaHash: 'c'.repeat(32),
    $t: value => value, refreshAll: () => {} };
for (const method of ['dropPath', 'requestPath', 'dropAllVia', 'dropAnnounceQueues']) {
    await methods[method].call(context, 'd'.repeat(32));
}
assert.equal(mutations.length, 0, 'A remote-table action changed local state');
assert.equal(confirmations.length, 0, 'A local destructive confirmation was shown for a remote row');
assert.equal(notices.length, 4);
assert(notices.every(message => /local/.test(message)));
context.remoteHash = '   ';
for (const method of ['dropPath', 'requestPath', 'dropAllVia', 'dropAnnounceQueues']) {
    await methods[method].call(context, 'd'.repeat(32));
}
assert.deepEqual(mutations.map(row => row[0]), ['/rnpath/drop', '/rnpath/request', '/rnpath/drop-via', '/rnpath/drop-queues']);
assert.equal(confirmations.length, 3);
console.log('Released RNS path actions preserve local operations and reject mutations from the remote view.');
