"""Actual signed forwarding packets, restart and transaction recovery; no interfaces."""

import asyncio
import base64
import importlib
import os
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace

import pytest

sys.path[:0] = [
    str(Path(__file__).parent / "NextRuntimeProbe"),
    os.environ["NEXT_TEST_BACKEND_SOURCE"],
    str(Path(__file__).resolve().parents[1] / "app/src/main/python"),
]
module = importlib.import_module("forwarder_runtime")
journal_module = importlib.import_module("forwarder_journal")
LXMF, RNS = module.LXMF, module.RNS


def destination(identity=None):
    return RNS.Destination(
        identity or RNS.Identity(),
        RNS.Destination.OUT,
        RNS.Destination.SINGLE,
        "lxmf",
        "delivery",
    )


class Router:
    def __init__(self):
        self.sent = []
        self.pending_outbound = []

    def get_outbound_ticket(self, _):
        return None

    def cancel_outbound(self, _):
        pass

    def handle_outbound(self, message):
        self.sent.append(message)


class Aliases:
    def __init__(self, db, folder, callback):
        self.db, self.callback = db, callback
        self.forwarding_destinations, self.forwarding_routers = {}, {}

    def load_aliases(self):
        for row in self.db.messages.get_all_forwarding_mappings():
            if row["alias_hash"] not in self.forwarding_routers:
                own = RNS.Identity.from_bytes(
                    base64.b64decode(row["alias_identity_private_key"])
                )
                self.forwarding_destinations[row["alias_hash"]] = destination(own)
                self.forwarding_routers[row["alias_hash"]] = Router()

    def get_or_create_mapping(self, source, target, own):
        mapping = self.db.messages.get_forwarding_mapping(
            original_sender_hash=source, final_recipient_hash=target
        )
        if mapping is None:
            alias = destination()
            mapping = dict(
                alias_hash=alias.hash.hex(),
                original_sender_hash=source,
                final_recipient_hash=target,
                original_destination_hash=own,
                alias_identity_private_key=base64.b64encode(
                    alias.identity.get_private_key()
                ).decode(),
            )
            self.db.messages.create_forwarding_mapping(mapping)
        self.load_aliases()
        return dict(mapping)

    def teardown(self):
        pass


async def wait(check):
    deadline = asyncio.get_running_loop().time() + 4
    while asyncio.get_running_loop().time() < deadline:
        if check():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("Private forwarding stage did not complete")


async def setup(tmp_path, own=None, target=None):
    own, target = own or destination(), target or destination()
    probe = SimpleNamespace(
        source=own, router=Router(), receive=lambda _: True, reticulum=None
    )

    async def emit(_):
        pass

    runtime = module.ForwarderRuntime(
        probe, tmp_path / "forwarder", lambda _: False, emit, manager_factory=Aliases
    )

    async def resolve(raw, generation, source):
        assert raw == target.hash.hex()
        return target

    runtime.destination = resolve
    if not runtime.rules():
        await runtime.configure("add", dict(forward_to_hash=target.hash.hex()))
    return runtime, own, target


def signed(own, *, fields=None):
    sender = destination()
    message = LXMF.LXMessage(
        own,
        sender,
        "Private 🌲 forwarding fixture",
        title="Preserved title",
        fields=fields
        or {LXMF.FIELD_FILE_ATTACHMENTS: [["fixture.bin", b"exact\x00bytes"]]},
        desired_method=LXMF.LXMessage.DIRECT,
    )
    message.pack()
    message.signature_validated = True
    return message


def sent(runtime):
    return [
        message
        for router in runtime.manager.forwarding_routers.values()
        for message in router.sent
    ]


def test_same_signed_packet_and_alias_survive_restart_until_confirmed_delivery(
    tmp_path,
):
    async def run():
        value, own, target = await setup(tmp_path)
        original = signed(own)
        value.accept(original)
        await wait(lambda: len(sent(value)) == 1)
        before = sent(value)[0]
        (row,) = value.journal.rows()
        assert (
            row["output_packet"] == before.packed
            and row["output_hash"] == before.hash.hex()
        )
        assert (
            before.fields[LXMF.FIELD_FILE_ATTACHMENTS]
            == original.fields[LXMF.FIELD_FILE_ATTACHMENTS]
        )
        assert before.title == original.title and before.content == original.content
        alias, packed, key = before.source_hash, before.packed, row["key"]
        assert value.forwarded == 0
        await value.close()
        value, _, _ = await setup(tmp_path, own, target)
        await wait(lambda: len(sent(value)) == 1)
        after = sent(value)[0]
        assert (
            after.hash == before.hash
            and after.packed == packed
            and after.source_hash == alias
        )
        after.state = LXMF.LXMessage.DELIVERED
        value.completed(after, key, value.generation, False)
        value.completed(after, key, value.generation, False)
        assert value.forwarded == 1 and value.journal.rows() == []
        value.accept(original)
        await asyncio.sleep(0.3)
        assert len(sent(value)) == 1 and value.journal.rows() == []
        await value.close()

    asyncio.run(run())


def test_unconfirmed_delivery_retries_the_same_identifier(tmp_path):
    async def run():
        value, own, _ = await setup(tmp_path)
        value.accept(signed(own))
        await wait(lambda: len(sent(value)) == 1)
        before = sent(value)[0]
        (row,) = value.journal.rows()
        before.state = LXMF.LXMessage.FAILED
        value.completed(before, row["key"], value.generation, False)
        (row,) = value.journal.rows()
        assert row["attempts"] == 1 and row["retry_at"] > 0
        with value.journal.db:
            value.journal.db.execute("UPDATE next_forwarding_work SET retry_at = 0")
        await wait(lambda: len(sent(value)) == 2)
        assert sent(value)[1].hash == before.hash
        await value.close()

    asyncio.run(run())


def test_disabling_a_rule_cancels_saved_work_after_reopen(tmp_path):
    async def run():
        value, own, target = await setup(tmp_path)
        value.accept(signed(own))
        await value.configure("toggle", 1)
        await value.close()
        value, _, _ = await setup(tmp_path, own, target)
        await wait(lambda: value.journal.rows() == [])
        assert (
            sent(value) == []
            and value.journal.rows(pending_only=False)[0]["status"] == "cancelled"
        )
        await value.close()

    asyncio.run(run())


def test_forward_queue_joins_the_inbox_transaction_and_rolls_back_on_failure(tmp_path):
    async def run():
        value, own, _ = await setup(tmp_path)
        message = signed(own)
        with pytest.raises(OSError):
            with value.journal.db:
                value.journal.db.execute("BEGIN IMMEDIATE")
                value.accept(message, in_transaction=True)
                raise OSError("Inbox could not commit")
        assert value.journal.rows() == []
        await value.close()

    asyncio.run(run())


@pytest.mark.parametrize("change", ["signature", "public_key", "hash"])
def test_modified_saved_packet_cannot_be_forwarded(change):
    message = signed(destination())
    packet, key, expected = (
        message.packed,
        message.source.identity.get_public_key(),
        message.hash.hex(),
    )
    if change == "signature":
        packet = packet[:40] + bytes([packet[40] ^ 1]) + packet[41:]
    if change == "public_key":
        key = RNS.Identity().get_public_key()
    if change == "hash":
        expected = "ab" * 32
    with pytest.raises(ValueError):
        module.ForwarderRuntime.verified_packet(packet, key, expected)


def test_a_cycle_is_rejected_before_creating_or_restoring_an_alias(tmp_path):
    async def run():
        value, own, _ = await setup(tmp_path)
        message = signed(
            own,
            fields={
                module.LXMF_APP_EXTENSIONS_FIELD: {
                    module.EXTENSION: {"hops": [own.hash.hex()]}
                }
            },
        )
        value.accept(message)
        assert value.journal.rows() == []
        assert value.database.messages.get_all_forwarding_mappings() == []
        await value.close()

    asyncio.run(run())


def test_queue_limit_failure_preserves_existing_saved_packets(tmp_path, monkeypatch):
    database = sqlite3.connect(tmp_path / "queue.sqlite3")
    journal = journal_module.ForwardJournal(database)
    own, target = destination(), destination()
    first, second = signed(own), signed(own)
    with database:
        journal.enqueue(
            first.hash.hex(),
            first.packed,
            first.source.identity.get_public_key(),
            [(target.hash.hex(), False)],
        )
    before = journal.rows()
    monkeypatch.setattr(journal_module, "MAX_PENDING", 1)
    with pytest.raises(ValueError, match="queue is full"):
        with database:
            journal.enqueue(
                second.hash.hex(),
                second.packed,
                second.source.identity.get_public_key(),
                [(target.hash.hex(), False)],
            )
    assert journal.rows() == before
    database.close()


def test_full_optional_forwarder_keeps_the_real_inbox_message(tmp_path, monkeypatch):
    async def run():
        history_module = importlib.import_module("loopback_probe")
        history = history_module.ConversationHistory(tmp_path / "inbox.sqlite3")
        own, target = destination(), destination()
        probe = SimpleNamespace(
            source=own, router=Router(), receive=lambda _: True, reticulum=None
        )

        async def emit(_):
            pass

        value = module.ForwarderRuntime(
            probe,
            tmp_path / "forwarder",
            lambda _: False,
            emit,
            manager_factory=Aliases,
            journal_database=history.db,
        )
        await value.configure("add", dict(forward_to_hash=target.hash.hex()))
        message = signed(own)
        monkeypatch.setattr(journal_module, "MAX_PENDING", 0)
        row = history_module.record(message, "received")
        saved = history.save(
            message.source_hash.hex(),
            row,
            before_commit=lambda: value.accept(message, in_transaction=True),
        )
        assert saved["content"] == message.content_as_string()
        assert (
            history.message_record(message.hash.hex())["content"]
            == message.content_as_string()
        )
        assert value.journal.rows() == []
        assert value.failed == 1 and "Message saved" in value.last_error
        (failed,) = value.journal.rows(pending_only=False)
        assert failed["status"] == "failed" and failed["input_packet"] is None
        await value.close()
        value = module.ForwarderRuntime(
            probe,
            tmp_path / "forwarder",
            lambda _: False,
            emit,
            manager_factory=Aliases,
            journal_database=history.db,
        )
        assert value.failed == 1 and "queue is full" in value.last_error
        await value.close()
        history.close()

    asyncio.run(run())


def test_an_unrestorable_optional_alias_does_not_close_ordinary_settings(tmp_path):
    async def run():
        class Unavailable(Aliases):
            unavailable = True

            def load_aliases(self):
                if self.unavailable:
                    raise ValueError("Private fixture could not be restored")
                super().load_aliases()

        own = destination()

        async def emit(_):
            pass

        value = module.ForwarderRuntime(
            SimpleNamespace(source=own, router=Router(), receive=lambda _: True),
            tmp_path / "forwarder",
            lambda _: False,
            emit,
            manager_factory=Unavailable,
        )
        assert value.status()["rules"] == [] and "needs recovery" in value.last_error
        await value.configure("add", dict(forward_to_hash=destination().hash.hex()))
        assert len(value.rules()) == 1
        value.manager.unavailable = False
        await value.configure("toggle", value.rules()[0]["id"])
        assert value.last_error == ""
        await value.close()

    asyncio.run(run())
