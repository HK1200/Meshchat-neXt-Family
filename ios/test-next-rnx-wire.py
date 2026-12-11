"""The mobile RNX client vs the unchanged SDK handler on private loopback only."""

import argparse
import asyncio
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
BACKEND = Path(os.environ["NEXT_TEST_BACKEND_SOURCE"]).resolve()
sys.path[:0] = [str(ROOT / "ios/NextRuntimeProbe"), str(BACKEND)]
import RNS


def network(folder, server, port):
    folder.mkdir(parents=True, exist_ok=False)
    kind = "TCPServerInterface" if server else "TCPClientInterface"
    endpoint = (
        "listen_ip = 127.0.0.1\nlisten_port = "
        if server
        else "target_host = 127.0.0.1\ntarget_port = "
    )
    (folder / "config").write_text(
        "[reticulum]\nshare_instance = No\nenable_transport = No\n[interfaces]\n[[Private RNX proof]]\ntype = "
        + kind
        + "\nenabled = Yes\n"
        + endpoint
        + str(port)
        + "\n"
    )
    reticulum = RNS.Reticulum(configdir=str(folder), loglevel=1)
    for interface in tuple(RNS.Transport.interfaces):
        interface.ingress_control = False
    return reticulum


def commands():
    import shlex

    return [
        shlex.join(
            [
                sys.executable,
                "-c",
                "import sys;sys.stdout.write('Private RNX ready ☃\\n');sys.stderr.write('fixture stderr\\n');sys.exit(7)",
            ]
        ),
        shlex.join(
            [sys.executable, "-c", "import sys;sys.stdout.write('Unicode ☃ ' * 8000)"]
        ),
    ]


async def peer(folder, port, allowed):
    from RNS.Utilities import rnx

    network(folder / "rns", True, port)
    identity = RNS.Identity()
    accepted = []
    destination = RNS.Destination(
        identity, RNS.Destination.IN, RNS.Destination.SINGLE, "rnx", "execute"
    )
    whitelist = {bytes.fromhex(allowed)}

    def command(path, data, request_id, remote_identity, requested_at):
        assert remote_identity is not None and remote_identity.hash in whitelist
        assert (
            isinstance(data, list) and len(data) == 5 and data[0].decode() in commands()
        )
        accepted.append(
            dict(
                identity_verified=True, command_index=commands().index(data[0].decode())
            )
        )
        (folder / "observed.json").write_text(json.dumps(accepted))
        return rnx.execute_received_command(
            path, data, request_id, remote_identity, requested_at
        )

    destination.register_request_handler(
        "command",
        command,
        allow=RNS.Destination.ALLOW_LIST,
        allowed_list=list(whitelist),
    )
    (folder / "ready.json").write_text(
        json.dumps(dict(destination=destination.hash.hex()))
    )
    stop = asyncio.Event()
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, stop.set)
    announced = set()
    try:
        while not stop.is_set():
            for interface in tuple(RNS.Transport.interfaces):
                if (
                    getattr(interface, "online", False)
                    and getattr(interface, "OUT", False)
                    and id(interface) not in announced
                ):
                    interface.ingress_control = False
                    destination.announce(attached_interface=interface)
                    announced.add(id(interface))
            await asyncio.sleep(0.05)
    finally:
        RNS.Reticulum.exit_handler()


async def client(folder, port, identity, target):
    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer
    from rnx_runtime import RemoteExecutionRuntime

    reticulum = network(folder / "client-rns", False, port)
    events = []

    async def publish(event):
        events.append(event)

    runtime = RemoteExecutionRuntime(
        SimpleNamespace(reticulum=reticulum, source=SimpleNamespace(identity=identity)),
        folder / "client-rnx",
        lambda address: False,
        publish,
    )
    app = web.Application()
    runtime.register(app.router)

    async def wait(check, seconds=30):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            value = check()
            if value:
                return value
            await asyncio.sleep(0.05)
        raise TimeoutError("Private RNX condition timed out")

    async with TestClient(TestServer(app)) as http:
        try:
            response = await http.post(
                "/api/v1/rnx/sessions",
                json={
                    **target,
                    "remote_command": commands()[0],
                    "mirror": True,
                    "timeout": 10,
                },
            )
            result = await response.json()
            assert response.status == 200, result
            identifier = result["session"]["id"]
            session = runtime.sessions[identifier]
            await wait(lambda: session.worker.done())
            row = session.record()
            assert (
                row["status"] == "failed"
                and row["remote_exit_code"] == row["last_exit_code"] == 7
            ), row
            assert (
                "Private RNX ready ☃\n" in row["output_text"]
                and "fixture stderr\n" in row["output_text"]
            )
            assert row["last_command"] == commands()[0]
            response = await http.post(
                "/api/v1/rnx/sessions",
                json={
                    **target,
                    "mode": "interactive",
                    "stdout_limit": 120000,
                    "stderr_limit": 0,
                    "timeout": 10,
                },
            )
            result = await response.json()
            assert response.status == 200, result
            interactive = runtime.sessions[result["session"]["id"]]

            def connected():
                if interactive.status == "failed":
                    raise AssertionError(interactive.last_error)
                return "Enter commands below" in interactive.record()["output_text"]

            await wait(connected)
            response = await http.post(
                "/api/v1/rnx/sessions/" + interactive.id + "/input",
                json={"text": commands()[1], "newline": True},
            )
            assert response.status == 200, await response.text()
            await wait(lambda: interactive.remote_exit_code is not None)
            expected = "Unicode ☃ " * 8000
            full_output = "".join(row["text"] for row in interactive.output)
            assert interactive.remote_exit_code == 0 and expected in full_output
            assert full_output.endswith(expected + "\r\nRemote exit status: 0\r\n")
            assert interactive.record()["output_text"] == full_output[-50000:]
            assert len(interactive.record()["output_text"]) == 50000
            assert interactive.status == "running"
            assert interactive.record()["last_command"] == commands()[1]
            await interactive.stop()
            assert interactive.status == "stopped" and not interactive.input
            await runtime.tick()
            saved = runtime.state.read_bytes()
            observed = json.loads((folder / "peer/observed.json").read_text())
            assert len(observed) == 2 and all(x["identity_verified"] for x in observed)
            await runtime.close()
            reopened = RemoteExecutionRuntime(
                SimpleNamespace(
                    reticulum=reticulum, source=SimpleNamespace(identity=identity)
                ),
                folder / "client-rnx",
                lambda address: False,
                publish,
            )
            assert not reopened.error and all(
                s.worker is None and s.status == "stopped"
                for s in reopened.sessions.values()
            )
            assert reopened.state.read_bytes() == saved
            assert reopened.sessions[identifier].record()["last_command"] == commands()[0]
            assert reopened.sessions[interactive.id].record()["last_command"] == commands()[1]
            await reopened.close()
            await asyncio.sleep(0.2)
            assert len(json.loads((folder / "peer/observed.json").read_text())) == 2, (
                "Restart must not repeat a command"
            )
            proof = dict(
                ok=True,
                private_loopback_only=True,
                standard_RNS_RNX_response_handler=True,
                approved_identity_authenticated=True,
                remote_exit_status7_preserved=True,
                unicode_result_received_as_standard_resource=True,
                interactive_second_command_passed=True,
                sessions_restored_stopped_without_replay=True,
                actual_accepted_command_headers_preserved=True,
                interactive_latest_command_header_preserved=True,
                remote_commands=2,
                local_client_shell_execution=False,
                actual_iPad=False,
                public_packets_sent=False,
            )
            (folder / "proof.json").write_text(json.dumps(proof, indent=2) + "\n")
            print(json.dumps(proof))
        finally:
            await runtime.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--port", type=int)
    parser.add_argument("--allowed")
    args = parser.parse_args()
    folder = args.folder.resolve()
    if args.port is not None:
        asyncio.run(peer(folder, args.port, args.allowed))
        return
    folder.mkdir(parents=True, exist_ok=False)
    identity = RNS.Identity()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with (folder / "peer.log").open("w") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                __file__,
                "--folder",
                str(folder / "peer"),
                "--port",
                str(port),
                "--allowed",
                identity.hash.hex(),
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            end = time.monotonic() + 20
            while not (folder / "peer/ready.json").exists():
                assert process.poll() is None, "Private standard RNX listener failed"
                assert time.monotonic() < end
                time.sleep(0.05)
            target = json.loads((folder / "peer/ready.json").read_text())
            asyncio.run(asyncio.wait_for(client(folder, port, identity, target), 100))
        finally:
            process.terminate()
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()
