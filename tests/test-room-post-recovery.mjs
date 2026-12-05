import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
import { test } from "node:test";

const context = vm.createContext({ performance, setTimeout });
vm.runInContext(fs.readFileSync(new URL("../app/src/main/assets/room-post-recovery.js", import.meta.url), "utf8"), context);
const post = context.familyRoomPostWithRecovery;
const unsent = () => ({ ok: false, retryable: "reticulum-room-reconnect", error: "reconnecting" });

test("explicitly unsent posts recover without replaying accepted posts", async () => {
    let attempts = 0, sleeps = 0;
    const accepted = { ok: true, roomRuntime: { 1: { joined: true } } };
    const reply = await post(() => ++attempts < 3 ? unsent() : accepted,
        { reticulum: true, now: () => 0, pause: async () => { sleeps++; } });
    assert.equal(reply, accepted);
    assert.equal(attempts, 3);
    assert.equal(sleeps, 2);
});

test("uncertain radio and network failures never replay", async () => {
    for (const reply of [{ ok: false, error: "connection lost" }, { ok: false, error: "not connected" }]) {
        let attempts = 0;
        assert.equal(await post(() => { attempts++; return reply; }, { reticulum: true }), reply);
        assert.equal(attempts, 1);
    }
    let attempts = 0;
    await assert.rejects(post(() => { attempts++; throw Error("transport closed"); }, { reticulum: true }), /transport closed/);
    assert.equal(attempts, 1);
});

test("MeshCore posts are never replayed by Reticulum recovery", async () => {
    let attempts = 0;
    const reply = unsent();
    assert.equal(await post(() => { attempts++; return reply; }, { reticulum: false }), reply);
    assert.equal(attempts, 1);
});

test("deadline stops before another transmission and preserves an error", async () => {
    let clock = 0, attempts = 0;
    const reply = await post(() => { attempts++; return unsent(); },
        { reticulum: true, now: () => clock, pause: async () => { clock = 30001; } });
    assert.equal(attempts, 1);
    assert.equal(reply.ok, false);
    assert.match(reply.error, /message was kept/);
});

test("guardian room change cancels before another attempt", async () => {
    let attempts = 0;
    const signal = { aborted: false };
    const reply = await post(() => { attempts++; return unsent(); },
        { reticulum: true, signal, now: () => 0, pause: async () => { signal.aborted = true; } });
    assert.equal(attempts, 1);
    assert.equal(reply.ok, false);
    assert.match(reply.error, /Room settings changed/);
});

test("an already cancelled post never reaches the bridge", async () => {
    let attempts = 0;
    const reply = await post(() => { attempts++; return { ok: true }; }, { reticulum: true, signal: { aborted: true } });
    assert.equal(reply.ok, false);
    assert.equal(attempts, 0);
});

test("cancellation after acceptance never reports failure or sends again", async () => {
    let attempts = 0;
    const signal = { aborted: false }, accepted = { ok: true };
    const reply = await post(() => { attempts++; signal.aborted = true; return accepted; }, { reticulum: true, signal });
    assert.equal(reply, accepted);
    assert.equal(attempts, 1);
});

test("unreadable responses are not treated as safe-to-retry", async () => {
    let attempts = 0;
    await assert.rejects(post(() => { attempts++; return null; }, { reticulum: true }), /could not be read/);
    assert.equal(attempts, 1);
});
