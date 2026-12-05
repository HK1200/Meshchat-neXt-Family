/* Retry only a Reticulum room post explicitly rejected before transmission. */
async function familyRoomPostWithRecovery(request, options = {}) {
    const now = options.now || (() => performance.now());
    const pause = options.pause || (ms => new Promise(resolve => setTimeout(resolve, ms)));
    const deadline = now() + 30000;
    let previous = null;
    for (;;) {
        if (options.signal?.aborted) {
            return { ok: false, error: "Room settings changed. Your message was kept." };
        }
        if (previous && now() >= deadline) {
            return { ...previous, error: "The room is still reconnecting. Your message was kept." };
        }
        const result = await request();
        if (!result || typeof result !== "object") throw Error("The room response could not be read.");
        if (result.ok || !options.reticulum || result.retryable !== "reticulum-room-reconnect") {
            return result;
        }
        previous = result;
        if (now() >= deadline) continue;
        await pause(500);
    }
}
