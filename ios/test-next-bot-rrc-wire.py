"""Native room bot versus the unchanged released hub, private TCP only."""
import argparse
import asyncio
from contextlib import suppress
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import socket
import sys
import time
from types import SimpleNamespace
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WHEEL_SHA = "87ac5348839a81a0d4d87802ee7b17e505c174de125541bb479f41770f24d7f8"


def paths(reference=None):
    sys.path[:0] = ([str(reference)] if reference else []) + [
        str(ROOT / "ios/NextRuntimeProbe"), os.environ["NEXT_TEST_BACKEND_SOURCE"],
        str(ROOT / "app/src/main/python")]


def wait(check, seconds=35):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return
        time.sleep(0.03)
    raise TimeoutError("A private room-wire stage did not complete")


def hub(folder, reference, port, pipe):
    paths(reference)
    import RNS
    from meshchatnext.src.backend.rrc.server import RRCServerManager
    from meshchatnext.src.backend.rrc.manager import RRCManager
    from meshchatnext.src.backend.rrc import protocol
    assert protocol.cborx.__name__ == "cborx"
    folder.mkdir()
    (folder / "config").write_text("[reticulum]\nshare_instance=No\nenable_transport=No\n[interfaces]\n[[Private room bot]]\ntype=TCPServerInterface\nenabled=Yes\nlisten_ip=127.0.0.1\nlisten_port=" + str(port) + "\n")
    RNS.Reticulum(configdir=str(folder), loglevel=1)
    servers = RRCServerManager(str(folder / "server"))
    server = servers.create_hub(name="Private room bot", announce=False)
    assert servers.create_room(server.hub_id, "general")
    identity = RNS.Identity()
    client = RRCManager(identity, str(folder / "client"), get_nickname=lambda: "Fixture")
    client.set_server_manager(servers)
    session = client.add_hub(server.dest_hash, name="Private room bot")
    session.connect()
    wait(lambda: session.to_dict()["connected"])
    session.join_room("general")
    wait(lambda: session.welcomed and identity.hash in session.get_members("general"))
    seen = []
    client.set_message_callback(lambda _, message: seen.append(message.text) if message.kind == "msg" else None)
    pipe.send(dict(hub=server.dest_hash.hex(), sender=identity.hash.hex()))
    try:
        while True:
            command = pipe.recv()
            if command == "stop":
                break
            if command == "announce":
                server.announce_now()
                pipe.send(True)
            elif command == "ping":
                session.send_message("general", "@NativeBot !ping")
                pipe.send(True)
            elif command == "seen":
                pipe.send(list(seen))
    finally:
        client.shutdown()
        servers.shutdown()


def bot(folder, port, info, pipe):
    paths()
    import LXMF
    import RNS
    from bot_runtime import NativeBotHost
    from lxmfy.rrc import envelope
    assert envelope.cborx.__name__ == "cbor2", "The staged native bot must use the actual pure-Python codec"
    folder.mkdir()
    config = folder / "reticulum"
    config.mkdir()
    (config / "config").write_text("[reticulum]\nshare_instance=No\nenable_transport=No\n[interfaces]\n[[Private room bot]]\ntype=TCPClientInterface\nenabled=Yes\ntarget_host=127.0.0.1\ntarget_port=" + str(port) + "\n")
    reticulum = RNS.Reticulum(configdir=str(config), loglevel=1)
    primary = LXMF.LXMRouter(identity=RNS.Identity(), storagepath=str(folder / "primary"), autopeer=False)
    source = primary.register_delivery_identity(primary.identity)
    primary_handlers = tuple(RNS.Transport.announce_handlers)
    blocked = set()

    async def run():
        host = NativeBotHost(SimpleNamespace(source=source, reticulum=reticulum, router=primary,
                                              receive=lambda _: False), folder / "bots", blocked.__contains__)
        identifier = "a" * 32
        host.start(dict(id=identifier, template_id="rrc", name="NativeBot",
                        lxmf_config=dict(announce_enabled=False, announce_immediately=False),
                        rrc=dict(hub=info["hub"], rooms=["general"], nick="NativeBot",
                                 prefix="!", mention_only=True, rate_seconds=0)))
        template = host.active[identifier]["instance"]
        core = template.bot
        assert core.config.test_mode is False and not core._owns_reticulum
        seen = []
        core.on_rrc()(lambda event, client, payload: seen.append(payload) if event == "msg" else None)
        pipe.send(dict(ready_for_announce=True))
        joined = False
        try:
            while True:
                for interface in tuple(RNS.Transport.interfaces):
                    assert interface.__class__.__name__ in ("TCPClientInterface", "TCPServerInterface")
                    interface.ingress_control = False
                await host.tick()
                session = core.rrc.get(info["hub"])
                if (not joined and session is not None and session.welcomed
                        and core.identity.hash in session.members.get("general", set())):
                    pipe.send(dict(joined=True))
                    joined = True
                if pipe.poll():
                    command = pipe.recv()
                    if command == "stop":
                        break
                    if command == "block":
                        blocked.add(info["sender"])
                        pipe.send(True)
                    elif command == "unblock":
                        blocked.clear()
                        pipe.send(True)
                    elif command == "seen":
                        pipe.send(len([m for m in seen if m.src.hex() == info["sender"]]))
                await asyncio.sleep(0.02)
        finally:
            await host.close()
            assert tuple(RNS.Transport.announce_handlers) == primary_handlers
            assert source in RNS.Transport.destinations and not primary.exit_handler_running
            assert core.router.native_worker is None or not core.router.native_worker.is_alive()
            cache = dict(template._last_reply)
            incoming = [message for message in seen if message.src.hex() == info["sender"]]
            assert incoming, "The retired-callback check requires an actual remote packet"
            template._handle_rrc_event("msg", core.rrc.get(info["hub"]), incoming[-1])
            assert template._last_reply == cache, "A retired room callback must not execute"
            pipe.send(dict(clean=True, primary_preserved=True, all_owned_listeners_removed=True))
    asyncio.run(run())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--wheel", type=Path, required=True)
    args = parser.parse_args()
    folder = args.folder.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    assert hashlib.file_digest(args.wheel.open("rb"), "sha256").hexdigest() == WHEEL_SHA
    reference = folder / "reference"
    with zipfile.ZipFile(args.wheel) as archive:
        for name in archive.namelist():
            path = Path(name)
            assert not path.is_absolute() and ".." not in path.parts
            if path.parts[0] == "meshchatnext" and path.suffix in (".py", ".json", ".txt", ".md"):
                out = reference / path
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(archive.read(name))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    ctx = mp.get_context("spawn")
    hp, hc = ctx.Pipe()
    bp, bc = ctx.Pipe()
    h = ctx.Process(target=hub, args=(folder / "hub", reference, port, hc))
    h.start()
    b = None

    def receive(pipe, seconds=45):
        end = time.monotonic() + seconds
        while not pipe.poll(0.05):
            assert h.exitcode in (None, 0)
            assert b is None or b.exitcode in (None, 0)
            assert time.monotonic() < end, "A private fixture did not answer"
        return pipe.recv()

    def request(pipe, command):
        pipe.send(command)
        return receive(pipe)

    def received_count(pipe, command, minimum):
        wait(lambda: request(pipe, command) >= minimum)

    try:
        info = receive(hp)
        b = ctx.Process(target=bot, args=(folder / "bot", port, info, bc))
        b.start()
        assert receive(bp)["ready_for_announce"]
        assert request(hp, "announce") is True
        assert receive(bp)["joined"]
        assert request(hp, "ping") is True
        received_count(bp, "seen", 1)
        wait(lambda: request(hp, "seen").count("@Fixture pong") == 1)
        assert request(bp, "block") is True
        assert request(hp, "ping") is True
        received_count(bp, "seen", 2)
        time.sleep(0.3)
        assert request(hp, "seen").count("@Fixture pong") == 1
        assert request(bp, "unblock") is True
        assert request(hp, "ping") is True
        received_count(bp, "seen", 3)
        wait(lambda: request(hp, "seen").count("@Fixture pong") == 2)
        bp.send("stop")
        clean = receive(bp)
        assert clean["clean"] and clean["primary_preserved"] and clean["all_owned_listeners_removed"]
        b.join(8)
        assert b.exitcode == 0
        proof = dict(ok=True, unchanged_released_hub=True, actual_native_bot_host=True,
                     actual_identified_room_session=True, actual_room_replies=2,
                     blocked_message_observed_without_reply=True, native_pure_Python_codec=True,
                     all_owned_listeners_removed=True, retired_callbacks_cannot_execute=True,
                     private_loopback_TCP_only=True, owner_data_accessed=False,
                     app_interface_and_physical_tests_required=True, public_release_qualified=False)
        (folder / "proof.json").write_text(json.dumps(proof,indent=2)+"\n")
        print(json.dumps(proof), flush=True)
    finally:
        for process, pipe in ((b, bp), (h, hp)):
            if process is None:
                continue
            if process.is_alive():
                with suppress(BrokenPipeError, EOFError):
                    pipe.send("stop")
                process.join(5)
            if process.is_alive():
                process.terminate()
                process.join(5)
            if process.is_alive():
                process.kill()
                process.join(5)
            assert not process.is_alive()


if __name__ == "__main__":
    main()
