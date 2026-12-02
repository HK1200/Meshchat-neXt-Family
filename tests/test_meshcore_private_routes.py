"""Exercise real send/expiry/guard paths with a standard companion command fixture."""
import asyncio
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app/src/main/python"))
from family_meshcore import FamilyMeshCore

PEER = "cd" * 32
OWNER = "ef" * 32
TYPES = SimpleNamespace(ERROR=1, MSG_SENT=2, OK=3)


def manager(monkeypatch, *, route=1):
    monkeypatch.setitem(sys.modules, "meshcore", SimpleNamespace(EventType=TYPES))
    radio = FamilyMeshCore.__new__(FamilyMeshCore)
    radio.state = {"contacts": [{"id": 1, "name": "Approved", "addresses": {"meshcore": PEER}}],
        "meshcore": {"enabled": True, "receive": True, "publicKey": OWNER},
        "messages": [{"id": "message", "peer": PEER, "owner": OWNER,
            "service": "meshcore", "text": "Private test", "incoming": False,
            "status": "Sending to MeshCore companion"}]}
    radio.lock = threading.RLock()
    radio.save = Mock()
    radio.owner, radio.revision, radio.connected = OWNER, 7, True
    radio.contacts = {PEER: {"type": 1, "public_key": PEER}}
    radio.rooms = None
    radio._acks, radio._pending = {}, {}
    radio._direct_routes, radio._direct_retries, radio._receipt_history = {}, {}, {}
    radio._flood_tasks = set()
    radio._ambiguous_receipts = set()
    radio._path_write = None
    calls = []
    async def reset_path(peer):
        radio._guard_send(7, b"\x0d" + bytes.fromhex(peer), lambda: calls.append(("reset", peer)))
        return SimpleNamespace(type=TYPES.OK, payload={})
    async def send_msg(peer, text, *, timestamp, attempt):
        packet = b"\x02\x00" + bytes([attempt]) + timestamp.to_bytes(4, "little") + bytes.fromhex(peer)[:6] + text.encode()
        radio._guard_send(7, packet, lambda: calls.append(("send", attempt, timestamp)))
        return SimpleNamespace(type=TYPES.MSG_SENT,
            payload={"expected_ack": b"first"[:4] if attempt == 0 else b"next",
                "suggested_timeout": 1000, "type": route if attempt == 0 else 1})
    commands = SimpleNamespace(reset_path=AsyncMock(side_effect=reset_path), send_msg=AsyncMock(side_effect=send_msg))
    radio.session = SimpleNamespace(_lock=asyncio.Lock(), _client=SimpleNamespace(commands=commands), is_connected=True)
    return radio, calls


@pytest.mark.parametrize("age", [None, 301])
def test_initial_send_clears_missing_or_stale_direct_route(monkeypatch, age):
    async def run():
        radio, calls = manager(monkeypatch)
        if age is not None:
            radio._direct_routes[PEER] = time.monotonic() - age
        await radio._send("message", PEER, "Private test")
        assert [c[0] for c in calls] == ["reset", "send"]
        assert calls[1][1] == 0
        assert radio.state["messages"][0]["status"].endswith("awaiting receipt")
        assert radio._path_write is None
    asyncio.run(run())


def test_only_recent_path_event_allows_initial_direct_send(monkeypatch):
    async def run():
        radio, calls = manager(monkeypatch, route=0)
        radio._path_update(SimpleNamespace(payload={"public_key": PEER}))
        await radio._send("message", PEER, "Private test")
        assert [c[0] for c in calls] == ["send"]
        assert radio._direct_retries
    asyncio.run(run())


def test_failed_direct_attempt_retries_once_on_flood_before_fallback(monkeypatch):
    async def run():
        radio, calls = manager(monkeypatch, route=0)
        radio._direct_routes[PEER] = time.monotonic()
        failure = Mock(return_value=False)
        await radio._send("message", PEER, "Private test", failure)
        _, deadline, _ = radio._pending[b"firs".hex()]
        with patch("family_meshcore.time.time", return_value=deadline + 1):
            radio._expire_receipts()
            await asyncio.gather(*radio._flood_tasks)
        assert [c[:2] for c in calls] == [("send", 0), ("reset", PEER), ("send", 1)]
        assert calls[0][2] == calls[-1][2]
        failure.assert_not_called()
        assert not radio._direct_retries
        final_deadline = max(v[1] for v in radio._pending.values())
        with patch("family_meshcore.time.time", return_value=final_deadline + 1):
            radio._expire_receipts()
            radio._expire_receipts()
        assert failure.call_count == 1
        assert len([c for c in calls if c[0] == "send"]) == 2
    asyncio.run(run())


@pytest.mark.parametrize("ack", [b"firs", b"next"])
def test_either_attempt_receipt_completes_one_message(monkeypatch, ack):
    async def run():
        radio, _ = manager(monkeypatch, route=0)
        radio._direct_routes[PEER] = time.monotonic()
        failure = Mock(return_value=False)
        await radio._send("message", PEER, "Private test", failure)
        _, deadline, _ = radio._pending[b"firs".hex()]
        with patch("family_meshcore.time.time", return_value=deadline + 1):
            radio._expire_receipts()
            await asyncio.gather(*radio._flood_tasks)
            radio._ack(SimpleNamespace(payload={"code": ack}, attributes={}))
        assert radio.state["messages"][0]["status"] == "Delivered · MeshCore receipt"
        assert not radio._pending
        failure.assert_not_called()
    asyncio.run(run())


def test_late_flood_receipt_repairs_unconfirmed_status_without_resending(monkeypatch):
    async def run():
        radio, calls = manager(monkeypatch)
        await radio._send("message", PEER, "Private test")
        _, deadline, _ = radio._pending[b"firs".hex()]
        with patch("family_meshcore.time.time", return_value=deadline + 1):
            radio._expire_receipts()
            assert "timed out" in radio.state["messages"][0]["status"]
            radio._ack(SimpleNamespace(payload={"code": b"firs"}, attributes={}))
        assert radio.state["messages"][0]["status"] == "Delivered · MeshCore receipt"
        assert len([c for c in calls if c[0] == "send"]) == 1
    asyncio.run(run())


@pytest.mark.parametrize("change", ["revoked", "disabled", "owner", "session"])
def test_direct_retry_rechecks_approval_and_connection_before_radio_write(monkeypatch, change):
    async def run():
        radio, calls = manager(monkeypatch, route=0)
        radio._direct_routes[PEER] = time.monotonic()
        await radio._send("message", PEER, "Private test")
        _, deadline, _ = radio._pending[b"firs".hex()]
        if change == "revoked":
            radio.state["contacts"].clear()
        elif change == "disabled":
            radio.state["meshcore"]["enabled"] = False
        elif change == "owner":
            radio.owner = "12" * 32
        else:
            radio.session = SimpleNamespace(_lock=asyncio.Lock(), is_connected=True)
        with patch("family_meshcore.time.time", return_value=deadline + 1):
            radio._expire_receipts()
            await asyncio.gather(*radio._flood_tasks)
        assert [c[0] for c in calls] == ["send"]
    asyncio.run(run())


def test_reset_without_private_operation_permit_is_denied(monkeypatch):
    radio, _ = manager(monkeypatch)
    write = Mock()
    with pytest.raises(ValueError):
        radio._guard_send(7, b"\x0d" + bytes.fromhex(PEER), write)
    write.assert_not_called()


def test_reset_rejection_prevents_sending_on_unconfirmed_route(monkeypatch):
    async def run():
        radio, calls = manager(monkeypatch)
        radio.session._client.commands.reset_path = AsyncMock(return_value=SimpleNamespace(type=TYPES.ERROR))
        await radio._send("message", PEER, "Private test")
        assert not calls
        assert radio.state["messages"][0]["status"].startswith("Failed")
        assert radio._path_write is None
    asyncio.run(run())


@pytest.mark.parametrize("change", ["expiry", "owner", "message"])
def test_stale_receipts_cannot_confirm_a_different_context(monkeypatch, change):
    async def run():
        radio, _ = manager(monkeypatch)
        await radio._send("message", PEER, "Private test")
        _, deadline, _ = radio._pending[b"firs".hex()]
        now = deadline + (radio.RECEIPT_RETENTION + 1 if change == "expiry" else 1)
        with patch("family_meshcore.time.time", return_value=now):
            radio._expire_receipts()
            if change == "owner":
                radio.owner = "12" * 32
            elif change == "message":
                radio.state["messages"][0]["meshcoreTimestamp"] += 1
            radio._ack(SimpleNamespace(payload={"code": b"firs"}, attributes={}))
        assert not radio.state["messages"][0]["status"].startswith("Delivered")
    asyncio.run(run())


def test_ack_before_scheduled_retry_prevents_second_transmission(monkeypatch):
    async def run():
        radio, calls = manager(monkeypatch, route=0)
        radio._direct_routes[PEER] = time.monotonic()
        await radio._send("message", PEER, "Private test")
        _, deadline, _ = radio._pending[b"firs".hex()]
        with patch("family_meshcore.time.time", return_value=deadline + 1):
            radio._expire_receipts()
            radio._ack(SimpleNamespace(payload={"code": b"firs"}, attributes={}))
            await asyncio.gather(*radio._flood_tasks)
        assert [c[0] for c in calls] == ["send"]
        assert radio.state["messages"][0]["status"].startswith("Delivered")
    asyncio.run(run())


def test_late_receipt_preserves_overall_delivery_after_cross_service_fallback(monkeypatch):
    async def run():
        radio, _ = manager(monkeypatch)
        await radio._send("message", PEER, "Private test")
        _, deadline, _ = radio._pending[b"firs".hex()]
        row = radio.state["messages"][0]
        with patch("family_meshcore.time.time", return_value=deadline + 1):
            radio._expire_receipts()
            row["fallbackFrom"] = {"service": "meshcore", "owner": OWNER, "peer": PEER}
            row.update(service="reticulum", owner="", peer="ab" * 16, status="Finding path")
            radio._ack(SimpleNamespace(payload={"code": b"firs"}, attributes={}))
        assert row["status"] == "Delivered · MeshCore receipt"
        assert row["fallbackFrom"]["status"] == "Delivered · MeshCore receipt"
        assert row["peer"] == "ab" * 16
    asyncio.run(run())


def test_ambiguous_receipt_token_does_not_confirm_either_message(monkeypatch):
    async def run():
        radio, _ = manager(monkeypatch)
        await radio._send("message", PEER, "Private test")
        radio.state["messages"].append({"id": "second", "peer": PEER, "owner": OWNER,
            "service": "meshcore", "text": "Different", "status": "Sending"})
        await radio._send("second", PEER, "Different")
        radio._ack(SimpleNamespace(payload={"code": b"firs"}, attributes={}))
        assert all(not row["status"].startswith("Delivered") for row in radio.state["messages"])
    asyncio.run(run())


def test_room_or_unapproved_path_event_does_not_enable_direct_routing(monkeypatch):
    radio, _ = manager(monkeypatch)
    radio._path_update(SimpleNamespace(payload={"public_key": "12" * 32}))
    radio.contacts[PEER]["type"] = 3
    radio._path_update(SimpleNamespace(payload={"public_key": PEER}))
    assert not radio._direct_routes
