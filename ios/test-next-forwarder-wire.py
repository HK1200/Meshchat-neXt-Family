"""Crash/restart the real protected iOS forwarding server over private TCP."""

import argparse
import asyncio
import base64
import contextlib
import importlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "ios/NextRuntimeProbe"),
    os.environ["NEXT_TEST_BACKEND_SOURCE"],
    str(ROOT / "app/src/main/python"),
]
RNS, LXMF = importlib.import_module("RNS"), importlib.import_module("LXMF")
PHOTO = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
)
FIELDS = {
    LXMF.FIELD_FILE_ATTACHMENTS: [["private.bin", b"forward\x00exact bytes" * 250]],
    LXMF.FIELD_IMAGE: ["png", PHOTO],
}


def save(path, value):
    temporary = path.with_suffix(".pending")
    temporary.write_text(json.dumps(value))
    temporary.replace(path)


def peers(folder, port):
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "config").write_text(
        "[reticulum]\nshare_instance = No\nenable_transport = No\n[interfaces]\n[[Private forwarding test]]\ntype = TCPServerInterface\nenabled = Yes\nlisten_ip = 127.0.0.1\nlisten_port = "
        + str(port)
        + "\n"
    )
    RNS.Reticulum(configdir=str(folder), loglevel=1)
    routers = []
    destinations = []
    records = {"target": [], "sender": []}
    lock = threading.Lock()
    for name in ["sender", "target"]:
        identity = RNS.Identity()
        router = LXMF.LXMRouter(
            identity=identity, storagepath=str(folder / name), autopeer=False
        )
        destination = router.register_delivery_identity(identity, stamp_cost=0)
        routers.append(router)
        destinations.append(destination)

        def received(message, role=name):
            checks = dict(
                signed=message.signature_validated is True,
                content=message.content_as_string()
                == (
                    "Forward over private TCP"
                    if role == "target"
                    else "Private forwarded reply"
                ),
                files=message.fields.get(LXMF.FIELD_FILE_ATTACHMENTS)
                == FIELDS[LXMF.FIELD_FILE_ATTACHMENTS],
                image=message.fields.get(LXMF.FIELD_IMAGE) == FIELDS[LXMF.FIELD_IMAGE],
            )
            if not all(checks.values()):
                save(
                    folder / ("failed-" + role + ".json"),
                    dict(
                        checks=checks,
                        content=message.content_as_string(),
                        field_types={
                            str(k): type(v).__name__ for k, v in message.fields.items()
                        },
                    ),
                )
                raise AssertionError(checks)
            with lock:
                records[role].append(
                    dict(
                        hash=message.hash.hex(),
                        source=message.source_hash.hex(),
                        destination=message.destination_hash.hex(),
                        signed=True,
                        exact_attachments=True,
                        title=message.title.decode(),
                    )
                )
                save(folder / "received.json", records)
            return True

        router.register_delivery_callback(received, require_propagation_delivery=True)
    save(
        folder / "ready.json",
        {
            name: destination.hash.hex()
            for name, destination in zip(["sender", "target"], destinations)
        },
    )
    announced = {}
    original = reply = None
    end = time.monotonic() + 180
    try:
        while time.monotonic() < end and not (folder / "stop").exists():
            for interface in tuple(RNS.Transport.interfaces):
                assert interface.__class__.__name__ in (
                    "TCPServerInterface",
                    "TCPClientInterface",
                )
                interface.ingress_control = False
                if (
                    getattr(interface, "online", False)
                    and getattr(interface, "OUT", False)
                    and time.monotonic() - announced.get(id(interface), 0) > 3
                ):
                    for destination in destinations:
                        destination.announce(attached_interface=interface)
                    announced[id(interface)] = time.monotonic()
            request = folder / "send.json"
            if original is None and request.exists():
                own = bytes.fromhex(json.loads(request.read_text())["destination"])
                identity = RNS.Identity.recall(own)
                if identity and RNS.Transport.has_path(own):
                    destination = RNS.Destination(
                        identity,
                        RNS.Destination.OUT,
                        RNS.Destination.SINGLE,
                        "lxmf",
                        "delivery",
                    )
                    original = LXMF.LXMessage(
                        destination,
                        destinations[0],
                        "Forward over private TCP",
                        title="Forwarded title",
                        fields=FIELDS,
                        desired_method=LXMF.LXMessage.DIRECT,
                    )
                    routers[0].handle_outbound(original)
                else:
                    RNS.Transport.request_path(own)
            with lock:
                target_record = records["target"][0] if records["target"] else None
            if reply is None and target_record:
                target = bytes.fromhex(target_record["source"])
                identity = RNS.Identity.recall(target)
                if identity and RNS.Transport.has_path(target):
                    destination = RNS.Destination(
                        identity,
                        RNS.Destination.OUT,
                        RNS.Destination.SINGLE,
                        "lxmf",
                        "delivery",
                    )
                    reply = LXMF.LXMessage(
                        destination,
                        destinations[1],
                        "Private forwarded reply",
                        title="Reply title",
                        fields=FIELDS,
                        desired_method=LXMF.LXMessage.DIRECT,
                    )
                    routers[1].handle_outbound(reply)
                else:
                    RNS.Transport.request_path(target)
            time.sleep(0.05)
    finally:
        for router in routers:
            router.exit_handler()
        RNS.Reticulum.exit_handler()
        save(folder / "shutdown.json", dict(stopped=True, only_loopback_TCP=True))


async def app(folder, port, crash):
    from loopback_probe import serve
    from forwarder_runtime import ForwarderRuntime
    from native_lxmf_aliases import NativeAliasRouter

    folder.mkdir(parents=True, exist_ok=True)
    frontend = folder / "frontend"
    frontend.mkdir(exist_ok=True)
    (frontend / "index.html").write_text(
        "<!doctype html><title>Private forwarding server</title>"
    )
    fixture = folder / "peer.json"
    fixture.write_text(
        json.dumps(
            dict(peers=[dict(id="private", host="127.0.0.1", port=port, enabled=True)])
        )
    )
    active_runtime = []
    original_exit = NativeAliasRouter.exit_handler

    def observed_exit(self):
        outgoing = set(self.direct_links.values()) | set(
            self.backchannel_links.values()
        )
        primary = active_runtime[0].probe.router if active_runtime else None
        primary_links = (
            (
                set(primary.direct_links.values())
                | set(primary.backchannel_links.values())
            )
            if primary
            else set()
        )
        original_exit(self)
        save(
            folder / "alias-retirement.json",
            dict(
                alias_worker_stopped=self.native_worker is None
                or not self.native_worker.is_alive(),
                all_owned_links_closed=all(
                    link.status == RNS.Link.CLOSED for link in outgoing
                ),
                owned_links=len(outgoing),
                primary_links=len(primary_links),
                primary_links_preserved=all(
                    link.status != RNS.Link.CLOSED for link in primary_links
                ),
            ),
        )

    NativeAliasRouter.exit_handler = observed_exit

    def forwarder_factory(*arguments, **options):
        value = ForwarderRuntime(*arguments, **options)
        active_runtime.append(value)
        return value

    if crash:

        def stop_before_transport(self, message):
            save(
                folder / "committed-before-crash.json",
                dict(hash=message.hash.hex(), alias=message.source_hash.hex()),
            )
            os._exit(73)

        NativeAliasRouter.handle_outbound = stop_before_transport
    task = asyncio.create_task(
        serve(
            folder / "ready.txt", frontend, fixture, forwarder_factory=forwarder_factory
        )
    )
    try:
        while not (folder / "stop").exists():
            if task.done():
                await task
            await asyncio.sleep(0.05)
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
        RNS.Reticulum.exit_handler()


async def wait(check, label, seconds=75):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        result = check()
        if result:
            return result
        await asyncio.sleep(0.05)
    raise TimeoutError(label)


async def trial(folder, port, launch):
    from aiohttp import ClientSession

    peer_folder, app_folder = folder / "peers", folder / "app"
    peer = json.loads((peer_folder / "ready.json").read_text())
    first = launch("app", app_folder, crash=True)
    await wait(
        lambda: (app_folder / "ready.txt").exists(), "Protected server did not start"
    )
    info = json.loads((app_folder / "next-runtime-info.json").read_text())
    own = (app_folder / "ready.address").read_text()
    identity_path = app_folder / "reticulum-simulator/identity"
    identity_bytes = identity_path.read_bytes()
    async with ClientSession() as client:

        async def access():
            info = json.loads((app_folder / "next-runtime-info.json").read_text())
            headers = {"X-neXt-Session": info["capability"]}
            response = await client.get(
                info["origin"] + "/api/v1/auth/csrf", headers=headers
            )
            assert response.status == 200
            headers["X-CSRF-Token"] = (await response.json())["csrf_token"]
            return info["origin"], headers

        origin, headers = await access()
        endpoint = origin + "/api/v1/message-forwarder/rules"
        assert (await client.get(endpoint)).status == 403
        assert (
            await client.post(
                endpoint, headers={"X-neXt-Session": info["capability"]}, json={}
            )
        ).status == 403
        assert (
            await client.post(
                endpoint,
                headers={**headers, "Origin": "https://example.invalid"},
                json={},
            )
        ).status == 403
        response = await client.post(
            endpoint,
            headers=headers,
            json=dict(
                name="Private wire",
                forward_to_hash=peer["target"],
                source_filter_hash=peer["sender"],
            ),
        )
        assert response.status == 200, await response.text()
        rules = (await response.json())["rules"]
        assert len(rules) == 1 and rules[0]["is_active"] is True
        async with client.ws_connect(origin + "/ws", headers=headers) as ws:
            await ws.send_json(dict(type="lxmf.forwarding.rules.get"))
            async with asyncio.timeout(5):
                while True:
                    event = await ws.receive_json()
                    if event.get("type") == "lxmf.forwarding.rules":
                        assert event["rules"] == rules
                        break
        save(peer_folder / "send.json", dict(destination=own))
        await wait(
            lambda: first.poll() is not None,
            "Test process did not reach the pre-transport crash",
        )
        assert first.returncode == 73
        committed = json.loads((app_folder / "committed-before-crash.json").read_text())
        assert not (peer_folder / "received.json").exists(), (
            "Crash must precede all forwarding transport"
        )
        (app_folder / "ready.txt").unlink()
        second = launch("app", app_folder, crash=False)
        await wait(
            lambda: (app_folder / "ready.txt").exists(),
            "Restarted server did not become ready",
        )
        assert (
            second.poll() is None
            and (app_folder / "ready.address").read_text() == own
            and identity_path.read_bytes() == identity_bytes
        )

        def received():
            path = peer_folder / "received.json"
            value = json.loads(path.read_text()) if path.exists() else {}
            return value if value.get("target") and value.get("sender") else None

        received = await wait(
            received, "Signed forward and alias reply did not both arrive"
        )
        assert len(received["target"]) == len(received["sender"]) == 1
        forwarded, replied = received["target"][0], received["sender"][0]
        assert (
            forwarded["hash"] == committed["hash"]
            and forwarded["source"] == committed["alias"]
        )
        assert (
            forwarded["title"] == "Forwarded title"
            and replied["title"] == "Reply title"
        )
        assert replied["source"] == own and replied["destination"] == peer["sender"]
        origin, headers = await access()
        endpoint = origin + "/api/v1/message-forwarder/rules"
        value = None
        for _ in range(300):
            response = await client.get(endpoint, headers=headers)
            assert response.status == 200
            value = await response.json()
            if value["runtime"]["pending"] == 0:
                break
            await asyncio.sleep(0.05)
        assert (
            value["rules"] == rules
            and value["runtime"]["pending"] == 0
            and value["runtime"]["forwarded"] == value["runtime"]["replied"] == 1
        ), value
        response = await client.patch(
            endpoint + "/" + str(rules[0]["id"]), headers=headers
        )
        assert (
            response.status == 200
            and (await response.json())["rules"][0]["is_active"] is False
        )
        retired = json.loads((app_folder / "alias-retirement.json").read_text())
        assert retired["owned_links"] >= 1 and retired["primary_links"] >= 1, retired
        assert (
            retired["alias_worker_stopped"]
            and retired["all_owned_links_closed"]
            and retired["primary_links_preserved"]
        ), retired
        proof = dict(
            ok=True,
            actual_protected_ios_server=True,
            loopback_only=True,
            public_packets=False,
            owner_data_accessed=False,
            LXMF_version=LXMF.__version__,
            rules_and_identity_survive_real_process_restart=True,
            crash_after_durable_commit_before_transport=True,
            same_signed_hash_and_alias_after_restart=True,
            exact_file_and_photo_bytes_forward_and_reply=True,
            both_received_signatures_valid=True,
            session_and_CSRF_and_origin_enforced=True,
            websocket_rules_delivered=True,
            receipt_confirmed_counts=True,
            alias_stop_releases_links_and_preserves_primary_messaging=True,
        )
        save(folder / "proof.json", proof)
        print(json.dumps(proof), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--role", choices=["peers", "app"])
    parser.add_argument("--port", type=int)
    parser.add_argument("--crash", action="store_true")
    args = parser.parse_args()
    folder = args.folder.resolve()
    if args.role == "peers":
        peers(folder, args.port)
        return
    if args.role == "app":
        asyncio.run(app(folder, args.port, args.crash))
        return
    folder.mkdir(parents=True, exist_ok=False)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    processes = []
    logs = []

    def launch(role, child_folder, crash=False):
        log = (folder / (role + "-" + str(len(processes)) + "-private.log")).open("w")
        logs.append(log)
        command = [
            sys.executable,
            __file__,
            "--folder",
            str(child_folder),
            "--role",
            role,
            "--port",
            str(port),
        ]
        if crash:
            command.append("--crash")
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        processes.append(process)
        return process

    launch("peers", folder / "peers")
    try:
        deadline = time.monotonic() + 15
        while not (folder / "peers/ready.json").exists():
            assert processes[0].poll() is None, (
                "Private peers failed; inspect retained log"
            )
            assert time.monotonic() < deadline
            time.sleep(0.05)
        asyncio.run(trial(folder, port, launch))
    finally:
        for child in [folder / "peers", folder / "app"]:
            if child.exists():
                (child / "stop").touch()
        for process in processes:
            try:
                process.wait(timeout=12)
            except subprocess.TimeoutExpired:
                process.terminate()
                try:
                    process.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=4)
        for log in logs:
            log.close()


if __name__ == "__main__":
    main()
