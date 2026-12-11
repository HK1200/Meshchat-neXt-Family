"""Actual signed native bot hosting, private storage and repeated lifecycle proof."""

import asyncio
from copy import copy
import importlib
import json
import os
from pathlib import Path
import signal
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "NextRuntimeProbe"),
                os.environ["NEXT_TEST_BACKEND_SOURCE"],
                str(ROOT.parent / "app/src/main/python")]
import LXMF
import RNS
from bot_runtime import NativeBotHost

folder = Path(sys.argv[1]).resolve()
folder.mkdir(mode=0o700, parents=True, exist_ok=False)
config = folder / "reticulum"
config.mkdir()
(config / "config").write_text("[reticulum]\nshare_instance=No\nenable_transport=No\n[interfaces]\n")
reticulum = RNS.Reticulum(configdir=str(config), loglevel=1)
assert not RNS.Transport.interfaces
primary = LXMF.LXMRouter(identity=RNS.Identity(), storagepath=str(folder / "primary"), autopeer=False)
source = primary.register_delivery_identity(primary.identity)
RNS.Identity.remember(packet_hash=None, destination_hash=source.hash,
                      public_key=source.identity.get_public_key(), app_data=None)
primary_handlers = tuple(RNS.Transport.announce_handlers)
signals = {key: signal.getsignal(key) for key in (signal.SIGINT, signal.SIGTERM)}
received = []
blocked = set()
probe = SimpleNamespace(source=source, reticulum=reticulum, router=primary,
                         receive=lambda m: received.append(m) or True)
identifiers = {kind: str(n) * 32 for n, kind in enumerate(("echo", "note", "reminder", "custom"), 1)}
workers = []
checks = []


def entry(kind):
    result = dict(id=identifiers[kind], template_id=kind, name="Private " + kind,
                  lxmf_config=dict(announce_enabled=False, announce_immediately=False,
                                   first_message_enabled=False, rate_limit=1000, cooldown=0))
    if kind == "custom":
        result["custom"] = {"commands":[dict(name="weather", response="Private clear skies")]}
    return result


def send(host, address, content, sender=source):
    peer = RNS.Identity.recall(bytes.fromhex(address))
    destination = RNS.Destination(peer, RNS.Destination.OUT, RNS.Destination.SINGLE, "lxmf", "delivery")
    message = LXMF.LXMessage(destination, sender, content, desired_method=LXMF.LXMessage.DIRECT)
    message.pack()
    states = []
    message.register_delivery_callback(lambda m: states.append(m.state))
    assert host.send_local(message) is True
    assert message.state == LXMF.LXMessage.DELIVERED and states == [LXMF.LXMessage.DELIVERED]
    return message


async def run():
    host = NativeBotHost(probe, folder / "bots", blocked.__contains__)
    addresses = {}
    for kind in identifiers:
        addresses[kind] = host.start(entry(kind))
        core = host.active[identifiers[kind]]["instance"].bot
        assert core.config.test_mode is False and not core._owns_reticulum
        assert core.scheduler.background_tasks == []
        assert core.config.cogs_enabled is False and core.config.hot_reloading is False
        assert "loadext" not in core.commands and "reloadext" not in core.commands
        workers.append(core.router.native_worker)
    assert len(set(addresses.values())) == 4 and source.hash.hex() not in addresses.values()
    checks.append("All four unchanged private templates attach in real non-test mode, without bot or scheduler threads")
    send(host, addresses["echo"], "echo Actual signed local echo")
    await host.tick()
    assert received[-1].content_as_string() == "Actual signed local echo"
    assert received[-1].signature_validated is True
    assert received[-1].source_hash.hex() == addresses["echo"] and received[-1].destination_hash == source.hash
    checks.append("Owner-to-local-bot and signed reply use the actual LXMF pack/unpack path")
    send(host, addresses["note"], "/note Private persistent note")
    await host.tick()
    assert "saved" in received[-1].content_as_string().lower()
    send(host, addresses["note"], "/notes")
    await host.tick()
    assert "Private persistent note" in received[-1].content_as_string()
    note_address = addresses["note"]
    assert host.stop(identifiers["note"])
    assert host.start(entry("note")) == note_address
    send(host, note_address, "/notes")
    await host.tick()
    assert "Private persistent note" in received[-1].content_as_string()
    checks.append("Stopping/restarting keeps the same bot identity and actual saved notes")
    send(host, addresses["custom"], "!weather")
    await host.tick()
    assert received[-1].content_as_string() == "Private clear skies"
    checks.append("Actual configured canned command replies are signed")
    send(host, addresses["reminder"], "/remind 1m Private reminder")
    await host.tick()
    core = host.active[identifiers["reminder"]]["instance"].bot
    pending = core.storage.get("reminders", [])
    assert len(pending) == 1
    pending[0]["time"] = time.time() - 1
    core.storage.set("reminders", pending)
    # Fixture data only; neither the OS clock nor real user reminders change.
    host.active[identifiers["reminder"]]["instance"]._check_reminders()
    await host.tick()
    assert received[-1].content_as_string() == "Reminder: Private reminder"
    checks.append("A due fixture reminder arrives signed through the primary inbox")
    bot_id = identifiers["echo"]
    item = host.active[bot_id]
    message = send(host, addresses["echo"], "echo Guarded reply")
    decoded = host._verified(message)
    decoded.signature_validated = False
    assert host._receive((bot_id, item["generation"], decoded)) is False
    decoded.signature_validated = True
    assert host._receive((bot_id, item["generation"] + 100, decoded)) is False
    blocked.add(source.hash.hex())
    assert host._receive((bot_id, item["generation"], decoded)) is False
    blocked.clear()
    tampered = copy(message)
    tampered.packed = message.packed[:32] + bytes([message.packed[32] ^ 1]) + message.packed[33:]
    try:
        host.send_local(tampered)
        raise AssertionError("A forged packet was accepted")
    except ValueError:
        pass
    checks.append("Invalid signatures, retired generations and blocked senders cannot run bot commands")
    other_identity = RNS.Identity()
    other = RNS.Destination(other_identity, RNS.Destination.IN, RNS.Destination.SINGLE, "lxmf", "delivery")
    RNS.Identity.remember(packet_hash=None, destination_hash=other.hash,
                          public_key=other_identity.get_public_key(), app_data=None)
    dest = RNS.Destination(RNS.Identity.recall(bytes.fromhex(addresses["echo"])), RNS.Destination.OUT, RNS.Destination.SINGLE, "lxmf", "delivery")
    foreign = LXMF.LXMessage(dest, other, "Foreign sender", desired_method=LXMF.LXMessage.DIRECT)
    foreign.pack()
    try:
        host.send_local(foreign)
        raise AssertionError("Another identity used the app's local sender")
    except ValueError:
        pass
    checks.append("Only the primary owner may use the app's local-send bridge")
    try:
        await asyncio.to_thread(host.start, entry("echo"))
        raise AssertionError("A background thread constructed a bot")
    except RuntimeError:
        pass
    checks.append("Bot construction and controls stay on the Python owner loop")
    for identifier in tuple(host.active):
        host.stop(identifier)
    assert tuple(RNS.Transport.announce_handlers) == primary_handlers
    for index in range(12):
        address = host.start(entry("echo"))
        core = host.active[bot_id]["instance"].bot
        generation = host.active[bot_id]["generation"]
        deadline = time.monotonic() + 2
        while core.router.native_worker is None and time.monotonic() < deadline:
            await asyncio.sleep(0.01)
        assert core.router.native_worker is not None and core.router.native_worker.is_alive()
        workers.append(core.router.native_worker)
        assert host.stop(bot_id)
        assert host._receive((bot_id, generation, decoded)) is False
        assert tuple(RNS.Transport.announce_handlers) == primary_handlers
        assert core.local not in RNS.Transport.destinations
        assert core.router.native_worker is None or not core.router.native_worker.is_alive()
        assert RNS.Reticulum.get_instance() is reticulum and not primary.exit_handler_running
        assert {key: signal.getsignal(key) for key in signals} == signals
    checks.append("Twelve real start/stop cycles remove all bot/router listeners, destinations and workers while preserving primary messaging")
    (folder / "outside").mkdir()
    unsafe = host.folder / ("f" * 32)
    unsafe.symlink_to(folder / "outside", target_is_directory=True)
    try:
        host.start(dict(entry("echo"), id="f" * 32))
        raise AssertionError("A substituted storage directory was followed")
    except ValueError:
        pass
    checks.append("Substituted bot storage paths are rejected without following them")
    await host.close()
    await host.close()
    assert not host.active and host.closed and host.inbox.closed.is_set()
    assert all(worker is None or not worker.is_alive() for worker in workers)
    assert tuple(RNS.Transport.announce_handlers) == primary_handlers
    assert source in RNS.Transport.destinations and not RNS.Transport.interfaces
    checks.append("Closing is idempotent, bounded and leaves the shared Reticulum instance and original routes intact")
    proof = dict(ok=True, checks=checks, real_LXMF=LXMF.__version__, real_RNS=RNS.__version__,
                 actual_signed_template_roundtrips=4, start_stop_cycles=12,
                 radio_and_TCP_interfaces=0, owner_data_accessed=False,
                 public_release_qualified=False, application_API_in_scope=False)
    (folder / "proof.json").write_text(json.dumps(proof, indent=2) + "\n")
    print(json.dumps(proof), flush=True)

asyncio.run(run())
