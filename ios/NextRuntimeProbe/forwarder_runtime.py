# SPDX-License-Identifier: 0BSD
"""Explicit Reticulum forwarding rules with the released LXMF alias protocol."""

import asyncio
import contextlib
import copy
import os
from pathlib import Path
import re
import time
from types import SimpleNamespace

from aiohttp import web
import LXMF
import RNS

from meshchatnext.src.backend.database import Database
from native_lxmf_aliases import NativeAliases
from forwarder_journal import ForwardJournal, QueueFullError
from RNS.vendor import umsgpack
from meshchatnext.src.backend.http.uploads import (
    read_json_limited,
    PayloadTooLargeError,
)
from meshchatnext.src.backend.lxmf_utils import LXMF_APP_EXTENSIONS_FIELD
from meshchatnext.src.backend.path_utils import path_response_window

PREFIX = "/api/v1/message-forwarder/rules"
MAX_RULES = 64
MAX_JOBS = 4
MAX_HOPS = 4
EXTENSION = "next_forwarding"


def address(raw, *, optional=False):
    if optional and raw in (None, ""):
        return None
    if not isinstance(raw, str) or not re.fullmatch(r"[a-fA-F0-9]{32}", raw.strip()):
        raise ValueError("Enter a 32-character Reticulum messaging address")
    return raw.strip().lower()


def rule_id(raw):
    if type(raw) is not int or raw < 1:
        raise ValueError("Choose an existing forwarding rule")
    return raw


def settings(raw, own, blocked):
    allowed = {
        "name",
        "forward_to_hash",
        "source_filter_hash",
        "is_active",
        "identity_hash",
    }
    if not isinstance(raw, dict) or set(raw) - allowed:
        raise ValueError("Invalid forwarding rule")
    identity = address(raw.get("identity_hash"), optional=True)
    if identity not in (None, own):
        raise ValueError("Use this app's messaging identity")
    target = address(raw.get("forward_to_hash"))
    source = address(raw.get("source_filter_hash"), optional=True)
    active = raw.get("is_active", True)
    name = raw.get("name", "")
    if type(active) is not bool:
        raise ValueError("A forwarding rule must be enabled or disabled")
    if not isinstance(name, str) or len(name) > 120 or any(ord(c) < 32 for c in name):
        raise ValueError("Choose a rule name up to 120 characters")
    if target == own or source == own or target == source:
        raise ValueError("Choose a different forwarding destination and sender")
    if blocked(target) or source is not None and blocked(source):
        raise ValueError("That destination is blocked")
    return dict(
        identity_hash=own,
        forward_to_hash=target,
        source_filter_hash=source,
        is_active=active,
        name=name.strip(),
    )


class AliasMessages:
    """Restore only mappings that still have an enabled rule."""

    def __init__(self, runtime):
        self.runtime = runtime

    def __getattr__(self, name):
        return getattr(self.runtime.database.messages, name)

    def get_all_forwarding_mappings(self):
        return [
            dict(row)
            for row in self.runtime.database.messages.get_all_forwarding_mappings()
            if self.runtime.mapping_enabled(dict(row))
        ]


class ForwarderRuntime:
    def __init__(
        self,
        probe,
        folder,
        blocked,
        broadcast,
        *,
        manager_factory=NativeAliases,
        journal_database=None,
    ):
        self.probe, self.blocked, self.broadcast = probe, blocked, broadcast
        self.loop = asyncio.get_running_loop()
        self.folder = Path(folder)
        if self.folder.is_symlink():
            raise ValueError("Forwarder storage cannot be a symbolic link")
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        db_path = self.folder / "forwarder.sqlite3"
        if db_path.is_symlink():
            raise ValueError("Forwarder storage cannot be a symbolic link")
        self.database = Database(str(db_path))
        self.database.initialize()
        os.chmod(db_path, 0o600)
        self.own = probe.source.hash.hex()
        self.closed = False
        self.generation = 0
        self.jobs = set()
        self.inflight = {}
        self.active_keys = set()
        self.journal = ForwardJournal(
            journal_database or self.database.provider.connection
        )
        results = self.journal.rows(pending_only=False, packets=False)
        self.forwarded = sum(
            row["status"] == "delivered" and not row["reply"] for row in results
        )
        self.replied = sum(
            row["status"] == "delivered" and bool(row["reply"]) for row in results
        )
        self.failed = sum(row["status"] == "failed" for row in results)
        self.last_error = next(
            (row["error"] for row in reversed(results) if row["error"]), ""
        )
        self.manager_factory = manager_factory
        self.manager = None
        self.refresh()
        self.worker = asyncio.create_task(self.work())

    def rules(self):
        return [
            {
                key: (bool(row[key]) if key == "is_active" else row[key])
                for key in (
                    "id",
                    "name",
                    "identity_hash",
                    "forward_to_hash",
                    "source_filter_hash",
                    "is_active",
                )
            }
            for row in self.database.misc.get_forwarding_rules()
        ]

    def matching(self, source, target):
        return [
            r
            for r in self.snapshot
            if r["is_active"]
            and r["identity_hash"] == self.own
            and r["forward_to_hash"] == target
            and r["source_filter_hash"] in (None, "", source)
        ]

    def mapping_enabled(self, mapping):
        return mapping["original_destination_hash"] == self.own and bool(
            self.matching(
                mapping["original_sender_hash"], mapping["final_recipient_hash"]
            )
        )

    def refresh(self):
        self.generation += 1
        for task in tuple(self.jobs):
            task.cancel()
        for message, router in self.inflight.values():
            with contextlib.suppress(Exception):
                router.cancel_outbound(message.message_id)
        self.inflight.clear()
        self.snapshot = self.rules()
        if self.manager is None:
            self.manager = self.manager_factory(
                SimpleNamespace(messages=AliasMessages(self)),
                str(self.folder),
                self.alias_received,
            )
        try:
            self.manager.load_aliases()
        except Exception:
            # An optional forwarding identity must never prevent ordinary
            # messaging or the settings page from opening for recovery.
            self.last_error = "A forwarding identity needs recovery. Disable its rule and check the private backup."
        else:
            if (
                self.last_error
                == "A forwarding identity needs recovery. Disable its rule and check the private backup."
            ):
                self.last_error = ""

    def status(self):
        return dict(
            type="lxmf.forwarding.rules",
            rules=self.rules(),
            runtime=dict(
                forwarded=self.forwarded,
                replied=self.replied,
                failed=self.failed,
                pending=len(self.journal.rows(packets=False)),
                last_error=self.last_error,
            ),
        )

    async def announce_status(self):
        if not self.closed:
            await self.broadcast(self.status())

    async def configure(self, operation, payload):
        if self.closed:
            raise ValueError("The forwarder is stopping")
        if operation == "add":
            if len(self.snapshot) >= MAX_RULES:
                raise ValueError("Remove an unused forwarding rule first")
            value = settings(payload, self.own, self.blocked)
            with self.database.provider:
                self.database.misc.create_forwarding_rule(**value)
        else:
            identifier = rule_id(payload)
            selected = [r for r in self.snapshot if r["id"] == identifier]
            if not selected:
                raise KeyError("The forwarding rule is unavailable")
            if operation == "toggle":
                current = selected[0]
                if not current["is_active"]:
                    settings(
                        {k: v for k, v in current.items() if k != "id"},
                        self.own,
                        self.blocked,
                    )
                with self.database.provider:
                    self.database.misc.toggle_forwarding_rule(identifier)
            elif operation == "delete":
                with self.database.provider:
                    self.database.misc.delete_forwarding_rule(identifier)
            else:
                raise ValueError("Invalid forwarding action")
        self.refresh()
        await self.announce_status()
        return self.status()

    def alias_received(self, message):
        if self.closed or message.signature_validated is not True:
            return False
        mapping = self.database.messages.get_forwarding_mapping(
            alias_hash=message.destination_hash.hex()
        )
        # A published alias belongs to one sender/recipient pair. Another
        # signed sender must not use it to impersonate the original recipient.
        if not mapping or message.source_hash.hex() != mapping["final_recipient_hash"]:
            return False
        if not self.mapping_enabled(dict(mapping)):
            return False
        return self.probe.receive(message)

    def receive(self, message):
        """Called after the ordinary inbox has committed a verified message."""
        if self.closed or message.signature_validated is not True:
            return
        fields = message.fields if isinstance(message.fields, dict) else {}
        text = message.content_as_string()
        if text.startswith("!NFLOC1:") or any(
            key in fields
            for key in (
                LXMF.FIELD_TELEMETRY,
                LXMF.FIELD_TELEMETRY_STREAM,
                LXMF.FIELD_COMMANDS,
            )
        ):
            return
        if not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self.accept, message)

    @staticmethod
    def verified_packet(packet, public_key, expected_hash):
        if not isinstance(packet, bytes) or not 96 < len(packet) <= 11_000_000:
            raise ValueError("The saved forwarding packet is invalid")
        if not isinstance(public_key, bytes) or len(public_key) != 64:
            raise ValueError("The original sender's public key is unavailable")
        identity = RNS.Identity(create_keys=False)
        identity.load_public_key(public_key)
        if (
            RNS.Destination.hash_from_name_and_identity("lxmf.delivery", identity)
            != packet[16:32]
        ):
            raise ValueError("The forwarding sender does not match its public key")
        payload = umsgpack.unpackb(packet[96:])
        if not isinstance(payload, list) or len(payload) not in (4, 5):
            raise ValueError("The forwarding payload is invalid")
        signed = packet[:32] + umsgpack.packb(payload[:4])
        if not identity.validate(
            packet[32:96], signed + RNS.Identity.full_hash(signed)
        ):
            raise ValueError("The forwarding signature is invalid")
        message = LXMF.LXMessage.unpack_from_bytes(packet)
        if message.hash.hex() != expected_hash:
            raise ValueError("The saved forwarding identifier has changed")
        message.signature_validated = True
        return message

    def fields(self, original):
        fields = original.fields if isinstance(original.fields, dict) else {}
        if original.content_as_string().startswith("!NFLOC1:") or any(
            key in fields
            for key in (
                LXMF.FIELD_TELEMETRY,
                LXMF.FIELD_TELEMETRY_STREAM,
                LXMF.FIELD_COMMANDS,
            )
        ):
            return None
        copied = copy.deepcopy(
            {
                key: value
                for key, value in fields.items()
                if key
                in (
                    LXMF.FIELD_IMAGE,
                    LXMF.FIELD_AUDIO,
                    LXMF.FIELD_FILE_ATTACHMENTS,
                    LXMF.FIELD_REPLY_TO,
                    LXMF.FIELD_REPLY_QUOTE,
                    LXMF_APP_EXTENSIONS_FIELD,
                )
            }
        )
        extensions = copied.get(LXMF_APP_EXTENSIONS_FIELD, {})
        if not isinstance(extensions, dict):
            return None
        route = extensions.get(EXTENSION, {})
        if not isinstance(route, dict):
            return None
        hops = route.get("hops", [])
        if (
            not isinstance(hops, list)
            or len(hops) >= MAX_HOPS
            or self.own in hops
            or any(
                not isinstance(v, str) or not re.fullmatch(r"[a-f0-9]{32}", v)
                for v in hops
            )
        ):
            return None
        extensions[EXTENSION] = dict(hops=[*hops, self.own])
        copied[LXMF_APP_EXTENSIONS_FIELD] = extensions
        return copied

    def plans(self, message):
        source, destination = message.source_hash.hex(), message.destination_hash.hex()
        if self.blocked(source) or self.fields(message) is None:
            return []
        mapping = self.database.messages.get_forwarding_mapping(alias_hash=destination)
        if mapping:
            mapping = dict(mapping)
            if source == mapping["final_recipient_hash"] and self.mapping_enabled(
                mapping
            ):
                target = mapping["original_sender_hash"]
                return [] if self.blocked(target) else [(target, True)]
            return []
        if destination != self.own:
            return []
        return list(
            dict.fromkeys(
                (rule["forward_to_hash"], False)
                for rule in self.snapshot
                if rule["is_active"]
                and rule["identity_hash"] == self.own
                and rule["source_filter_hash"] in (None, "", source)
                and rule["forward_to_hash"] != source
                and not self.blocked(rule["forward_to_hash"])
            )
        )

    def accept(self, message, *, in_transaction=False):
        """Save forwarding work alongside the verified ordinary inbox record."""
        if self.closed or message.signature_validated is not True:
            return
        plans = self.plans(message)
        if not plans:
            return
        identity = getattr(getattr(message, "source", None), "identity", None)
        identity = identity or RNS.Identity.recall(message.source_hash)
        public_key = identity.get_public_key() if identity else None
        original = self.verified_packet(message.packed, public_key, message.hash.hex())
        try:
            if in_transaction:
                if not self.journal.db.in_transaction:
                    raise RuntimeError(
                        "Forwarding must join the active inbox transaction"
                    )
                self.journal.enqueue(
                    original.hash.hex(), message.packed, public_key, plans
                )
            else:
                with self.journal.db:
                    if not self.journal.db.in_transaction:
                        self.journal.db.execute("BEGIN IMMEDIATE")
                    self.journal.enqueue(
                        original.hash.hex(), message.packed, public_key, plans
                    )
        except QueueFullError:
            self.failed += len(plans)
            self.last_error = "Message saved, but the forwarding queue is full. The original remains in the inbox."
            self.journal.record_capacity_failure(
                original.hash.hex(), plans, self.last_error
            )
            asyncio.create_task(self.announce_status())

    async def work(self):
        while not self.closed:
            try:
                for row in self.journal.rows(packets=False):
                    if len(self.jobs) + len(self.inflight) >= MAX_JOBS:
                        break
                    key = row["key"]
                    if (
                        key in self.active_keys
                        or key in self.inflight
                        or row["retry_at"] > time.time()
                    ):
                        continue
                    saved = self.journal.get(key)
                    if saved is None:
                        continue
                    task = asyncio.create_task(self.forward(saved, self.generation))
                    self.active_keys.add(key)
                    self.jobs.add(task)

                    def done(completed, job_key=key):
                        self.jobs.discard(completed)
                        self.active_keys.discard(job_key)

                    task.add_done_callback(done)
            except Exception:
                self.last_error = "Pending forwards could not be read. The originals remain in the inbox."
            await asyncio.sleep(0.25)

    def guard(self, generation, source, target):
        if self.closed or self.generation != generation:
            raise asyncio.CancelledError()
        if self.blocked(source) or self.blocked(target):
            raise ValueError("A forwarding destination is blocked")

    async def destination(self, raw, generation, source):
        target = bytes.fromhex(raw)
        self.guard(generation, source, raw)
        if RNS.Identity.recall(target) is None or not RNS.Transport.has_path(target):
            RNS.Transport.request_path(target)
        deadline = self.loop.time() + path_response_window(target, self.probe.reticulum)
        while self.loop.time() < deadline:
            self.guard(generation, source, raw)
            identity = RNS.Identity.recall(target)
            if identity is not None and RNS.Transport.has_path(target):
                return RNS.Destination(
                    identity,
                    RNS.Destination.OUT,
                    RNS.Destination.SINGLE,
                    "lxmf",
                    "delivery",
                )
            await asyncio.sleep(0.1)
        raise TimeoutError("Could not find a Reticulum path for forwarding")

    async def forward(self, row, generation):
        key, target = row["key"], row["target"]
        try:
            original = self.verified_packet(
                row["input_packet"], row["input_public_key"], row["input_hash"]
            )
            source = original.source_hash.hex()
            if (target, bool(row["reply"])) not in self.plans(original):
                with self.journal.db:
                    self.journal.finish(key, "cancelled")
                return
            self.guard(generation, source, target)
            destination = await self.destination(target, generation, source)
            self.guard(generation, source, target)
            if row["reply"]:
                sender, router = self.probe.source, self.probe.router
            else:
                mapping = self.manager.get_or_create_mapping(source, target, self.own)
                alias = mapping["alias_hash"]
                sender = self.manager.forwarding_destinations[alias]
                router = self.manager.forwarding_routers[alias]
            if row["output_packet"] is not None:
                identity = RNS.Identity(create_keys=False)
                identity.load_public_key(row["recipient_key"])
                if (
                    RNS.Destination.hash_from_name_and_identity(
                        "lxmf.delivery", identity
                    ).hex()
                    != target
                ):
                    raise ValueError("The saved forwarding recipient has changed")
                saved = self.verified_packet(
                    row["output_packet"],
                    sender.identity.get_public_key(),
                    row["output_hash"],
                )
                if (
                    saved.source_hash != sender.hash
                    or saved.destination_hash.hex() != target
                ):
                    raise ValueError("The saved forwarding route has changed")
                destination = RNS.Destination(
                    identity,
                    RNS.Destination.OUT,
                    RNS.Destination.SINGLE,
                    "lxmf",
                    "delivery",
                )
                message = LXMF.LXMessage(
                    destination,
                    sender,
                    saved.content,
                    title=saved.title,
                    fields=saved.fields,
                    desired_method=LXMF.LXMessage.DIRECT,
                )
                message.timestamp = saved.timestamp
                message.pack()
                if message.hash != saved.hash:
                    raise ValueError("The pending forward's signed content has changed")
            else:
                message = LXMF.LXMessage(
                    destination,
                    sender,
                    original.content,
                    title=original.title,
                    fields=self.fields(original),
                    desired_method=LXMF.LXMessage.DIRECT,
                )
                ticket = router.get_outbound_ticket(message.destination_hash)
                if ticket is not None:
                    message.outbound_ticket, message.defer_stamp = ticket, False
                message.pack()
                with self.journal.db:
                    if not self.journal.stage(
                        key, message, destination.identity.get_public_key()
                    ):
                        return
            self.guard(generation, source, target)

            def finished(value):
                if not self.loop.is_closed():
                    self.loop.call_soon_threadsafe(
                        self.completed, value, key, generation, bool(row["reply"])
                    )

            message.register_delivery_callback(finished)
            message.register_failed_callback(finished)
            self.inflight[key] = (message, router)
            router.handle_outbound(message)
            self.last_error = ""
        except asyncio.CancelledError:
            return
        except Exception as error:
            self.inflight.pop(key, None)
            self.last_error = (
                str(error)[:200]
                if isinstance(error, (ValueError, TimeoutError))
                else "Forwarding will retry. The original remains in the inbox."
            )
            with self.journal.db:
                if isinstance(error, ValueError):
                    self.journal.finish(key, "failed", error=self.last_error)
                    self.failed += 1
                else:
                    self.journal.retry(key, self.last_error)
        finally:
            if not self.closed:
                await self.announce_status()

    def completed(self, message, key, generation, reply):
        if self.closed or generation != self.generation:
            return
        self.inflight.pop(key, None)
        with self.journal.db:
            if message.state == LXMF.LXMessage.DELIVERED:
                changed = self.journal.finish(key, "delivered")
                if not changed:
                    return
                if reply:
                    self.replied += 1
                else:
                    self.forwarded += 1
            else:
                self.last_error = "Forwarded delivery is unconfirmed; the same signed packet will retry."
                self.journal.retry(key, self.last_error)
        asyncio.create_task(self.announce_status())

    def register(self, routes):
        async def endpoint(request):
            try:
                if request.method == "GET":
                    return web.json_response(self.status())
                if request.method == "POST":
                    value = await read_json_limited(request, max_bytes=65536)
                    result = await self.configure("add", value)
                else:
                    raw = request.match_info["id"]
                    if not re.fullmatch(r"[1-9][0-9]{0,9}", raw):
                        raise ValueError("Choose an existing forwarding rule")
                    result = await self.configure(
                        "delete" if request.method == "DELETE" else "toggle", int(raw)
                    )
                return web.json_response(result)
            except PayloadTooLargeError:
                return web.json_response(
                    {"message": "The forwarding rule is too large"}, status=413
                )
            except ValueError as error:
                return web.json_response({"message": str(error)}, status=400)
            except KeyError:
                raise web.HTTPNotFound()

        routes.add_get(PREFIX, endpoint)
        routes.add_post(PREFIX, endpoint)
        routes.add_delete(PREFIX + "/{id}", endpoint)
        routes.add_patch(PREFIX + "/{id}", endpoint)

    async def close(self):
        self.closed = True
        self.generation += 1
        self.worker.cancel()
        await asyncio.gather(self.worker, return_exceptions=True)
        tasks = tuple(self.jobs)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        for message, router in self.inflight.values():
            with contextlib.suppress(Exception):
                router.cancel_outbound(message.message_id)
        self.inflight.clear()
        self.manager.teardown()
        self.database.close()
