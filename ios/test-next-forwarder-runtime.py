"""Private rule controls and forwarding trust boundaries; no radios or public peers."""

import asyncio
import importlib
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

sys.path[:0] = [
    str(Path(__file__).resolve().parent / "NextRuntimeProbe"),
    os.environ["NEXT_TEST_BACKEND_SOURCE"],
    str(Path(__file__).resolve().parents[1] / "app/src/main/python"),
]
module = importlib.import_module("forwarder_runtime")
OWN, SENDER, TARGET, OTHER = (str(i) * 32 for i in range(1, 5))


class FakeManager:
    def __init__(self, db, folder, received):
        self.db = db
        self.received = received
        self.forwarding_destinations = {}
        self.forwarding_routers = {}
        self.stopped = False

    def load_aliases(self):
        self.restored = self.db.messages.get_all_forwarding_mappings()

    def teardown(self):
        self.stopped = True


def runtime(tmp_path, blocked=lambda _: False):
    events = []

    async def emit(value):
        events.append(value)

    accepted = []
    probe = SimpleNamespace(
        source=SimpleNamespace(hash=bytes.fromhex(OWN)),
        receive=lambda message: accepted.append(message) or True,
        router=None,
        reticulum=None,
    )
    value = module.ForwarderRuntime(
        probe, tmp_path / "forwarder", blocked, emit, manager_factory=FakeManager
    )
    return value, events, accepted


def test_real_private_http_controls_commit_then_survive_reopen(tmp_path):
    async def run():
        value, events, _ = runtime(tmp_path)
        app = web.Application()
        value.register(app.router)
        async with TestClient(TestServer(app)) as client:
            assert (await (await client.get(module.PREFIX)).json())["rules"] == []
            response = await client.post(
                module.PREFIX,
                json=dict(
                    name="Family", forward_to_hash=TARGET, source_filter_hash=SENDER
                ),
            )
            assert response.status == 200
            rule = (await response.json())["rules"][0]
            assert rule == dict(
                id=1,
                name="Family",
                identity_hash=OWN,
                forward_to_hash=TARGET,
                source_filter_hash=SENDER,
                is_active=True,
            )
            assert events[-1]["rules"] == [rule]
            response = await client.patch(module.PREFIX + "/1")
            assert (
                response.status == 200
                and (await response.json())["rules"][0]["is_active"] is False
            )
            response = await client.patch(module.PREFIX + "/1")
            assert (
                response.status == 200
                and (await response.json())["rules"][0]["is_active"] is True
            )
            assert (await client.patch(module.PREFIX + "/999")).status == 404
            assert (await client.patch(module.PREFIX + "/-1")).status == 400
        await value.close()
        value, _, _ = runtime(tmp_path)
        assert value.rules() == [rule]
        await value.configure("delete", 1)
        assert value.rules() == []
        await value.close()

    asyncio.run(run())


@pytest.mark.parametrize(
    "patch",
    [
        {"forward_to_hash": OWN},
        {"forward_to_hash": SENDER, "source_filter_hash": SENDER},
        {"forward_to_hash": "short"},
        {"forward_to_hash": True},
        {"source_filter_hash": "bad"},
        {"source_filter_hash": OWN},
        {"identity_hash": OTHER},
        {"is_active": 1},
        {"is_active": "yes"},
        {"name": "a" * 121},
        {"name": "bad\nname"},
        {"unknown": "ignored?"},
    ],
)
def test_invalid_rule_cannot_change_committed_rules(tmp_path, patch):
    async def run():
        value, _, _ = runtime(tmp_path)
        with pytest.raises(ValueError):
            await value.configure("add", dict(forward_to_hash=TARGET) | patch)
        assert value.rules() == []
        await value.close()

    asyncio.run(run())


def test_blocking_prevents_new_rules_and_reenabling_saved_rules(tmp_path):
    async def run():
        blocked = set()
        value, _, _ = runtime(tmp_path, blocked.__contains__)
        await value.configure("add", dict(forward_to_hash=TARGET))
        await value.configure("toggle", 1)
        blocked.add(TARGET)
        with pytest.raises(ValueError, match="blocked"):
            await value.configure("toggle", 1)
        assert value.rules()[0]["is_active"] is False
        with pytest.raises(ValueError, match="blocked"):
            await value.configure("add", dict(forward_to_hash=TARGET))
        await value.close()

    asyncio.run(run())


def test_only_the_expected_signed_recipient_can_reply_to_an_enabled_alias(tmp_path):
    async def run():
        value, _, accepted = runtime(tmp_path)
        await value.configure(
            "add", dict(forward_to_hash=TARGET, source_filter_hash=SENDER)
        )
        alias = "a" * 32
        mapping = dict(
            alias_identity_private_key="private fixture",
            alias_hash=alias,
            original_sender_hash=SENDER,
            final_recipient_hash=TARGET,
            original_destination_hash=OWN,
        )
        value.database.messages.create_forwarding_mapping(mapping)
        message = SimpleNamespace(
            source_hash=bytes.fromhex(OTHER),
            destination_hash=bytes.fromhex(alias),
            signature_validated=True,
        )
        assert value.alias_received(message) is False and accepted == []
        message.source_hash = bytes.fromhex(TARGET)
        message.signature_validated = False
        assert value.alias_received(message) is False and accepted == []
        message.signature_validated = True
        assert value.alias_received(message) is True and accepted == [message]
        await value.configure("toggle", 1)
        assert value.alias_received(message) is False
        assert value.manager.restored == []
        await value.close()

    asyncio.run(run())


@pytest.mark.parametrize(
    "fields,text",
    [
        ({module.LXMF.FIELD_TELEMETRY: b"private location"}, ""),
        ({module.LXMF.FIELD_TELEMETRY_STREAM: []}, ""),
        ({module.LXMF.FIELD_COMMANDS: []}, "control"),
        ({}, "!NFLOC1:private location"),
    ],
)
def test_private_location_and_control_packets_never_enter_the_forwarder(
    tmp_path, fields, text
):
    async def run():
        value, _, _ = runtime(tmp_path)
        called = []
        value.accept = called.append
        value.receive(
            SimpleNamespace(
                fields=fields, content_as_string=lambda: text, signature_validated=True
            )
        )
        await asyncio.sleep(0)
        assert called == []
        await value.close()

    asyncio.run(run())


def test_http_body_limit_and_malformed_json_keep_rules_unchanged(tmp_path):
    async def run():
        value, _, _ = runtime(tmp_path)
        app = web.Application()
        value.register(app.router)
        async with TestClient(TestServer(app)) as client:
            assert (await client.post(module.PREFIX, data="{")).status == 400
            assert (await client.post(module.PREFIX, data=b"x" * 65537)).status == 413
            assert (await client.post(module.PREFIX, json=[])).status == 400
        assert value.rules() == []
        await value.close()

    asyncio.run(run())
