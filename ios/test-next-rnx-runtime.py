"""Mobile RNX protocol, persistence, revocation and receiving boundaries."""

import asyncio
import importlib.util
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
import pytest

ROOT = Path(__file__).resolve().parents[1]
BACKEND = Path(os.environ["NEXT_TEST_BACKEND_SOURCE"]).resolve()
sys.path[:0] = [str(ROOT / "ios/NextRuntimeProbe"), str(BACKEND)]
import rnx_runtime as module

ADDRESS = "ab" * 16


def config(**values):
    return module.configuration(
        dict(destination=ADDRESS, remote_command="printf fixture", **values)
    )


@pytest.mark.parametrize(
    "values",
    [
        None,
        [],
        {"destination": "invalid"},
        {"destination": ADDRESS, "mode": "listen"},
        {"destination": ADDRESS, "remote_command": ""},
        {"destination": ADDRESS, "remote_command": False},
        {"destination": ADDRESS, "remote_command": "x" * 4097},
        {"destination": ADDRESS, "remote_command": "x\0y"},
        {"destination": ADDRESS, "mode": "interactive", "config_path": "/private"},
        {"destination": ADDRESS, "mode": "interactive", "identity_path": "/private"},
        {"destination": ADDRESS, "mode": "interactive", "no_auth": True},
        {"destination": ADDRESS, "mode": "interactive", "no_id": "true"},
        {"destination": ADDRESS, "mode": "interactive", "stdout_limit": -1},
        {"destination": ADDRESS, "mode": "interactive", "stdout_limit": "1.5"},
        {"destination": ADDRESS, "mode": "interactive", "stderr_limit": 131073},
        {"destination": ADDRESS, "mode": "interactive", "timeout": True},
        {"destination": ADDRESS, "mode": "interactive", "timeout": "nan"},
        {"destination": ADDRESS, "mode": "interactive", "result_timeout": float("inf")},
    ],
)
def test_invalid_or_local_execution_options_are_refused(values):
    with pytest.raises(ValueError):
        module.configuration(values)


def test_numeric_form_limits_are_preserved_and_bounded():
    c = config(
        timeout="17.5",
        result_timeout="20",
        stdout_limit="0",
        stderr_limit="2048",
        rows=31,
        cols=89,
    )
    assert [
        c[k]
        for k in [
            "timeout",
            "result_timeout",
            "stdout_limit",
            "stderr_limit",
            "rows",
            "cols",
        ]
    ] == [17.5, 20, 0, 2048, 31, 89]


@pytest.mark.parametrize(
    "result",
    [
        [True, 0, b"out", b"", 2, 0, 1, 2],
        [True, True, b"", b"", 0, 0, 1, 2],
        [True, 0, "not bytes", b"", 9, 0, 1, 2],
        [True, 0, b"x" * 9, b"", 9, 0, 1, 2],
        [True, 0, b"", b"", -1, 0, 1, 2],
        [True, 0, b"", b"", 0, 0, float("nan"), 2],
        [True, 0, b"", b"", 0, 0, 1, -1],
        [True, 0],
        {"executed": True},
    ],
)
def test_invalid_or_oversized_remote_results_are_rejected(result):
    with pytest.raises(ValueError):
        module.verified_result(result, config(stdout_limit=8))


def test_standard_result_and_remote_failure_are_distinct():
    assert module.verified_result(
        [True, 7, b"out", b"err", 100, 3, 1, None], config()
    ) == (7, b"out", b"err", 100, 3)
    with pytest.raises(RuntimeError):
        module.verified_result([False, None, None, None, None, None, 1, None], config())


async def http(runtime, operation):
    app = web.Application()
    runtime.register(app.router)
    async with TestClient(TestServer(app)) as client:
        try:
            return await operation(client)
        finally:
            await runtime.close()


def runtime(folder, *, blocked=lambda address: False):
    return module.RemoteExecutionRuntime(
        SimpleNamespace(reticulum=object(), source=SimpleNamespace(identity=object())),
        folder,
        blocked,
        AsyncMock(),
    )


def test_real_client_routes_persist_and_restore_without_running_commands(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        module.RNS.Transport,
        "request_path",
        lambda *a: pytest.fail("Restart must not execute"),
    )

    async def run():
        value = runtime(tmp_path)

        async def check(client):
            assert (await client.get("/api/v1/rnsh/sessions")).status == 404
            assert (await client.get("/api/v1/rnx/sessions")).status == 200
            rejected = await client.post(
                "/api/v1/rnx/sessions", json=dict(destination=ADDRESS, mode="listen")
            )
            assert rejected.status == 400 and not value.sessions
            response = await client.post(
                "/api/v1/rnx/sessions",
                json=dict(
                    destination=ADDRESS,
                    remote_command="printf fixture",
                    autostart=False,
                ),
            )
            assert response.status == 200
            row = (await response.json())["session"]
            assert row["mode"] == "execute"
            assert row["last_command"] is None, "A saved but unstarted session has no accepted command"
            session = value.sessions[row["id"]]
            session.append("Unicode ☃ retained\r\n")
            session.config.update(rows=31, cols=89)
            await value.tick()
            saved = value.state.read_bytes()
            assert value.state.stat().st_mode & 0o777 == 0o600
            return row["id"], saved

        identifier, saved = await http(value, check)
        reopened = runtime(tmp_path)
        assert not reopened.error
        session = reopened.sessions[identifier]
        assert (
            session.worker is None
            and session.link is None
            and session.status == "stopped"
        )
        assert session.record()["output_text"] == "Unicode ☃ retained\r\n"
        assert (session.config["rows"], session.config["cols"]) == (31, 89)
        assert reopened.state.read_bytes() == saved
        await reopened.close()

    asyncio.run(run())


def test_failed_persistence_never_starts_a_remote_command(tmp_path, monkeypatch):
    async def run():
        value = runtime(tmp_path)
        monkeypatch.setattr(
            module.RemoteSession,
            "start",
            lambda self: pytest.fail("No execution before persistence"),
        )

        def failed():
            raise OSError("fixture storage failure")

        monkeypatch.setattr(value, "save", failed)

        async def check(client):
            result = await client.post(
                "/api/v1/rnx/sessions",
                json=dict(destination=ADDRESS, remote_command="printf fixture"),
            )
            assert result.status == 507 and not value.sessions

        await http(value, check)

    asyncio.run(run())


def test_blocked_peer_never_opens_a_remote_session(tmp_path):
    async def run():
        value = runtime(tmp_path, blocked=lambda destination: True)

        async def check(client):
            result = await client.post(
                "/api/v1/rnx/sessions",
                json=dict(destination=ADDRESS, remote_command="printf fixture"),
            )
            assert (
                result.status == 400 and not value.sessions and not value.state.exists()
            )

        await http(value, check)

    asyncio.run(run())


@pytest.mark.parametrize(
    "mirror,close_after_result", [(False, False), (True, False), (True, True)]
)
def test_encrypted_request_contract_and_verified_result_survive_peer_close(
    tmp_path, monkeypatch, mirror, close_after_result
):
    identity = module.RNS.Identity()
    destination = module.RNS.Destination.hash_from_name_and_identity(
        "rnx.execute", identity
    ).hex()
    calls = []
    links = []

    class Link:
        ACTIVE = 1
        CLOSED = 2

        def __init__(self, remote):
            self.status = 1
            self.rtt = 0.01
            links.append(self)

        def identify(self, source):
            calls.append(("identify", source))

        def request(self, path, data, **kwargs):
            calls.append(("request", path, data, kwargs["max_response_size"]))
            receipt = SimpleNamespace(
                status=module.RNS.RequestReceipt.READY,
                response=[True, 7, b"out", b"err", 3, 3, 1, 2],
            )
            kwargs["response_callback"](receipt)
            if close_after_result:
                self.status = self.CLOSED
            return receipt

        def teardown(self):
            self.status = self.CLOSED

    monkeypatch.setattr(module.RNS, "Link", Link)
    monkeypatch.setattr(module.RNS.Identity, "recall", lambda address: identity)
    monkeypatch.setattr(module.RNS.Transport, "has_path", lambda address: True)
    monkeypatch.setattr(module, "link_establishment_window", lambda *a: 1)

    async def run():
        value = runtime(tmp_path)
        cfg = module.configuration(
            dict(
                destination=destination,
                remote_command="printf fixture",
                mirror=mirror,
                stdin="fixture input",
                stdout_limit=100,
                stderr_limit=80,
            )
        )
        session = module.RemoteSession(value, "aa" * 16, cfg)
        value.sessions[session.id] = session
        session.start()
        await session.worker
        assert calls[0][0] == "identify" and calls[1][1:] == (
            "command",
            [b"printf fixture", 60, 100, 80, b"fixture input"],
            100 + 80 + 65536,
        )
        assert session.remote_exit_code == 7 and session.last_exit_code == (
            7 if mirror else 0
        )
        assert session.status == ("failed" if mirror else "stopped")
        assert "outerr" in session.record()["output_text"]
        assert session.record()["last_command"] == "printf fixture"
        assert links[0].status == Link.CLOSED
        await value.close()

    asyncio.run(run())


def test_frontend_preserves_remote_actions_and_has_no_listener_tab():
    spec = importlib.util.spec_from_file_location(
        "rnx_frontend", ROOT / "ios/NextRuntimeProbe/rnx_frontend.py"
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    source = (
        "remote_execute;"
        + m.LISTENER
        + ";"
        + m.DESCRIPTION
        + ";interactive_client;"
        + ";".join(
            'placeholder:e.$t("rnx.' + key + '")'
            for key in [
                "name_placeholder",
                "name_placeholder",
                "destination_placeholder",
                "command_placeholder",
            ]
        )
    )
    result = m.rewrite(source)
    assert (
        m.LISTENER not in result
        and "remote_execute;" in result
        and "interactive_client" in result
    )
    assert "remote command may continue" in result
    with pytest.raises(ValueError):
        m.rewrite(source + m.LISTENER)


def pending_network(monkeypatch):
    identity = module.RNS.Identity()
    destination = module.RNS.Destination.hash_from_name_and_identity(
        "rnx.execute", identity
    ).hex()
    state = {"calls": [], "links": []}

    class Link:
        ACTIVE = 1
        CLOSED = 2

        def __init__(self, remote):
            self.status = 1
            self.rtt = 0.01
            state["links"].append(self)

        def identify(self, source):
            state["identified"] = source

        def request(self, path, data, **kwargs):
            state["calls"].append((path, data))
            state["callbacks"] = kwargs
            state["receipt"] = SimpleNamespace(
                status=module.RNS.RequestReceipt.SENT, response=None
            )
            return state["receipt"]

        def teardown(self):
            self.status = self.CLOSED

    monkeypatch.setattr(module.RNS, "Link", Link)
    monkeypatch.setattr(module.RNS.Identity, "recall", lambda address: identity)
    monkeypatch.setattr(module.RNS.Transport, "has_path", lambda address: True)
    monkeypatch.setattr(module, "link_establishment_window", lambda *a: 1)
    state["destination"] = destination
    return state


async def started(value, state):
    cfg = module.configuration(
        dict(destination=state["destination"], remote_command="printf fixture")
    )
    session = module.RemoteSession(value, "aa" * 16, cfg)
    value.sessions[session.id] = session
    session.start()
    async with asyncio.timeout(2):
        while not state["calls"]:
            if session.worker.done():
                await session.worker
                raise AssertionError(session.last_error)
            await asyncio.sleep(0.01)
    return session


def test_cancel_discards_late_result_and_never_replays_input(tmp_path, monkeypatch):
    state = pending_network(monkeypatch)

    async def run():
        value = runtime(tmp_path)
        session = await started(value, state)
        session.input.extend(b"unsent input\n")
        await session.stop()
        assert session.status == "stopped" and not session.input
        state["receipt"].status = module.RNS.RequestReceipt.READY
        state["receipt"].response = [True, 0, b"late output", b"", 11, 0, 1, 2]
        state["callbacks"]["response_callback"](state["receipt"])
        await asyncio.sleep(0.03)
        assert (
            "late output" not in session.record()["output_text"]
            and len(state["calls"]) == 1
        )
        assert state["links"][0].status == module.RNS.Link.CLOSED
        await value.close()

    asyncio.run(run())


def test_revocation_while_awaiting_result_closes_the_link(tmp_path, monkeypatch):
    state = pending_network(monkeypatch)
    denied = [False]

    async def run():
        value = runtime(tmp_path, blocked=lambda address: denied[0])
        session = await started(value, state)
        denied[0] = True
        async with asyncio.timeout(2):
            await session.worker
        assert session.status == "failed" and "blocked" in session.last_error
        assert state["links"][0].status == module.RNS.Link.CLOSED
        await value.close()

    asyncio.run(run())


def test_oversized_advertised_response_is_rejected_without_output(
    tmp_path, monkeypatch
):
    state = pending_network(monkeypatch)

    async def run():
        value = runtime(tmp_path)
        session = await started(value, state)
        state["receipt"].response_transfer_size = (
            state["callbacks"]["max_response_size"] + 1
        )
        state["callbacks"]["progress_callback"](state["receipt"])
        async with asyncio.timeout(2):
            await session.worker
        assert session.status == "failed" and "capacity" in session.last_error
        assert (
            session.remote_exit_code is None
            and state["links"][0].status == module.RNS.Link.CLOSED
        )
        await value.close()

    asyncio.run(run())


def test_unbound_remembered_identity_never_creates_a_link(tmp_path, monkeypatch):
    state = pending_network(monkeypatch)
    wrong = module.RNS.Identity()
    monkeypatch.setattr(module.RNS.Identity, "recall", lambda address: wrong)

    async def run():
        value = runtime(tmp_path)
        session = module.RemoteSession(
            value,
            "aa" * 16,
            module.configuration(
                dict(destination=state["destination"], remote_command="printf fixture")
            ),
        )
        session.start()
        await session.worker
        assert session.status == "failed" and "verified RNX host" in session.last_error
        assert not state["links"] and not state["calls"]
        await value.close()

    asyncio.run(run())


def test_accepted_command_header_survives_restart_without_reexecuting(tmp_path, monkeypatch):
    state = pending_network(monkeypatch)

    async def run():
        value = runtime(tmp_path)
        try:
            session = await started(value, state)
            assert session.record()["last_command"] == "printf fixture"
            await value.close()
            recorded = list(state["calls"])
            reopened = runtime(tmp_path)
            try:
                assert not reopened.error
                restored = reopened.sessions[session.id]
                assert restored.record()["last_command"] == "printf fixture"
                assert restored.status == "stopped" and restored.worker is None
                await asyncio.sleep(0.05)
                assert state["calls"] == recorded, "Opening saved history must not repeat a remote command"
            finally:
                await reopened.close()
        finally:
            if not value.closed:
                await value.close()

    asyncio.run(run())


@pytest.mark.parametrize(
    "bad", [False, 3, [], {}, "bad\0command", "☃" * 1366],
    ids=["boolean", "number", "list", "object", "nul", "oversized-utf8"],
)
def test_invalid_saved_command_header_preserves_file_and_cannot_execute(tmp_path, monkeypatch, bad):
    import json
    state = pending_network(monkeypatch)

    async def run():
        value = runtime(tmp_path)
        session = module.RemoteSession(value, "aa" * 16, config(autostart=False))
        value.sessions[session.id] = session
        value.dirty = True
        value.save()
        await value.close()
        rows = json.loads(value.state.read_text())
        rows[0]["last_command"] = bad
        original = json.dumps(rows).encode()
        value.state.write_bytes(original)
        reopened = runtime(tmp_path)
        try:
            assert reopened.error and not reopened.sessions
            assert reopened.state.read_bytes() == original
            assert not state["calls"] and not state["links"]
        finally:
            await reopened.close()
        assert reopened.state.read_bytes() == original

    asyncio.run(run())


def test_legacy_history_without_command_header_opens_without_replay(tmp_path, monkeypatch):
    import json
    state = pending_network(monkeypatch)

    async def run():
        value = runtime(tmp_path)
        session = module.RemoteSession(value, "aa" * 16, config(autostart=False))
        value.sessions[session.id] = session
        session.append("Legacy command output retained\r\n")
        value.save()
        await value.close()
        rows = json.loads(value.state.read_text())
        rows[0].pop("last_command")
        legacy = json.dumps(rows).encode()
        value.state.write_bytes(legacy)
        reopened = runtime(tmp_path)
        try:
            assert not reopened.error
            restored = reopened.sessions[session.id]
            assert restored.record()["last_command"] is None
            assert restored.record()["output_text"] == "Legacy command output retained\r\n"
            assert restored.worker is None and restored.status == "stopped"
            assert reopened.state.read_bytes() == legacy
            assert not state["calls"] and not state["links"]
        finally:
            await reopened.close()
        assert reopened.state.read_bytes() == legacy

    asyncio.run(run())


@pytest.mark.parametrize("rejected", [False, None])
def test_rejected_request_does_not_claim_a_command_was_accepted(tmp_path, monkeypatch, rejected):
    state = pending_network(monkeypatch)
    monkeypatch.setattr(module.RNS.Link, "request", lambda *args, **kwargs: rejected)

    async def run():
        value = runtime(tmp_path)
        try:
            session = module.RemoteSession(
                value, "aa" * 16,
                module.configuration(dict(destination=state["destination"], remote_command="printf fixture")),
            )
            session.start()
            await session.worker
            assert session.status == "failed" and "could not be requested" in session.last_error
            assert session.record()["last_command"] is None
        finally:
            await value.close()

    asyncio.run(run())
