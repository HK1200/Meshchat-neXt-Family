# SPDX-License-Identifier: 0BSD
"""LXMF forwarding aliases with bounded native lifecycle, using standard wire data.

The mapping format follows meshchatnext.src.backend.forwarding_manager. LXMF
supports one delivery identity per router, so aliases need separate routers.
Only scheduling and cleanup differ; message packing and transport stay upstream.
"""

import atexit
import base64
import contextlib
from pathlib import Path
import signal
import threading
import time

import LXMF
import RNS
from meshchatnext.src.backend.lxmf_reconnect import install_reconnect_recovery


class NativeAliasRouter(LXMF.LXMRouter):
    def __init__(self, **options):
        self.native_stop = threading.Event()
        self.native_worker = None
        # The containing app already owns its process signal handlers. An
        # optional alias must not replace them with another router's handlers.
        saved = {key: signal.getsignal(key) for key in (signal.SIGINT, signal.SIGTERM)}
        try:
            super().__init__(**options)
        finally:
            for key, handler in saved.items():
                signal.signal(key, handler)
        install_reconnect_recovery(self)

    def jobloop(self):
        self.native_worker = threading.current_thread()
        while not self.native_stop.is_set():
            try:
                self.jobs()
            except Exception:
                RNS.log(
                    "An optional forwarding router could not finish its background work",
                    RNS.LOG_ERROR,
                )
            self.native_stop.wait(self.PROCESSING_INTERVAL)

    def exit_handler(self):
        self.native_stop.set()
        # Upstream routers register two process-wide announce handlers. Their
        # normal exit saves state, but does not deregister those listeners.
        # Optional aliases can stop/restart while the primary router remains.
        for handler in tuple(RNS.Transport.announce_handlers):
            if getattr(handler, "lxmrouter", None) is self:
                RNS.Transport.deregister_announce_handler(handler)
        worker = self.native_worker
        if worker is not None and worker is not threading.current_thread():
            worker.join(timeout=2)
        # Parent cleanup owns inbound destination links. These are the
        # alias router's separate outgoing/backchannel links; closing them
        # must leave the primary messaging router's links alone.
        links = set(self.direct_links.values()) | set(self.backchannel_links.values())
        for link in links:
            with contextlib.suppress(Exception):
                link.teardown()
        self.direct_links.clear()
        self.backchannel_links.clear()
        super().exit_handler()
        for destination in tuple(self.delivery_destinations.values()):
            with contextlib.suppress(Exception):
                RNS.Transport.deregister_destination(destination)
        if getattr(self, "propagation_destination", None) is not None:
            with contextlib.suppress(Exception):
                RNS.Transport.deregister_destination(self.propagation_destination)
        atexit.unregister(self.exit_handler)


class NativeAliases:
    def __init__(self, database, storage_path, delivery_callback):
        self.db, self.folder, self.callback = (
            database,
            Path(storage_path),
            delivery_callback,
        )
        self.forwarding_destinations = {}
        self.forwarding_routers = {}
        self.last_announce = {}

    def restore(self, mapping):
        alias = mapping["alias_hash"]
        if alias in self.forwarding_routers:
            return
        if len(self.forwarding_routers) >= 128:
            raise ValueError(
                "Too many active forwarding identities; disable an unused rule first"
            )
        key = base64.b64decode(mapping["alias_identity_private_key"], validate=True)
        identity = RNS.Identity.from_bytes(key)
        if (
            identity is None
            or RNS.Destination.hash_from_name_and_identity(
                "lxmf.delivery", identity
            ).hex()
            != alias
        ):
            raise ValueError("The saved forwarding identity needs recovery")
        directory = self.folder / "forwarding" / identity.hash.hex()
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        router = NativeAliasRouter(
            identity=identity,
            storagepath=str(directory),
            autopeer=False,
            delivery_limit=10_000,
        )
        try:
            router.register_delivery_callback(
                self.callback, require_propagation_delivery=True
            )
            destination = router.register_delivery_identity(identity)
            if destination is None or destination.hash.hex() != alias:
                raise ValueError("The forwarding identity could not be restored")
            self.forwarding_destinations[alias] = destination
            self.forwarding_routers[alias] = router
        except BaseException:
            router.exit_handler()
            raise

    def load_aliases(self):
        mappings = [dict(row) for row in self.db.messages.get_all_forwarding_mappings()]
        enabled = {row["alias_hash"] for row in mappings}
        for alias in tuple(self.forwarding_routers):
            if alias not in enabled:
                router = self.forwarding_routers.pop(alias)
                self.forwarding_destinations.pop(alias, None)
                router.register_delivery_callback(None)
                router.exit_handler()
        try:
            for mapping in mappings:
                self.restore(mapping)
        except BaseException:
            self.teardown()
            raise

    def get_or_create_mapping(
        self, source_hash, final_recipient_hash, original_destination_hash
    ):
        mapping = self.db.messages.get_forwarding_mapping(
            original_sender_hash=source_hash, final_recipient_hash=final_recipient_hash
        )
        if mapping is not None:
            mapping = dict(mapping)
        else:
            identity = RNS.Identity()
            mapping = dict(
                alias_identity_private_key=base64.b64encode(
                    identity.get_private_key()
                ).decode("ascii"),
                alias_hash=RNS.Destination.hash_from_name_and_identity(
                    "lxmf.delivery", identity
                ).hex(),
                original_sender_hash=source_hash,
                final_recipient_hash=final_recipient_hash,
                original_destination_hash=original_destination_hash,
            )
            self.db.messages.create_forwarding_mapping(mapping)
        self.restore(mapping)
        # LXMF validates the alias signature only after receiving its public
        # identity. Publish the standard alias announce before its first send.
        alias = mapping["alias_hash"]
        now = time.monotonic()
        if now - self.last_announce.get(alias, -3600) >= 3600:
            self.forwarding_destinations[alias].announce()
            self.last_announce[alias] = now
        return mapping

    def teardown(self):
        routers = tuple(self.forwarding_routers.values())
        self.forwarding_routers.clear()
        self.forwarding_destinations.clear()
        for router in routers:
            router.register_delivery_callback(None)
            for message in tuple(router.pending_outbound):
                with contextlib.suppress(Exception):
                    router.cancel_outbound(message.message_id)
            router.exit_handler()
