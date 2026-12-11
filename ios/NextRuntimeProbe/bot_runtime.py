# SPDX-License-Identifier: 0BSD
"""Owner-loop hosting for the pinned LXMFy templates, without subprocesses.

The app drives the upstream scheduler and outbound queue. Bot identities,
wire messages, commands and storage stay upstream. No user code is loaded.
"""

import asyncio
from copy import deepcopy
from datetime import datetime
import inspect
from pathlib import Path
import threading
from types import SimpleNamespace

import LXMF
import RNS

from durable_inbox import DurableInbox
from native_lxmf_aliases import NativeAliasRouter

MAX_ACTIVE = 8
MAX_TICK_SENDS = 32


class NativeBotHost:
    def __init__(self, probe, folder, blocked, *, templates=None, host_lxmf=None):
        self.probe = probe
        self.folder = Path(folder)
        if self.folder.is_symlink():
            raise ValueError("Bot storage cannot be a symbolic link")
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.blocked = blocked
        self.host_lxmf = host_lxmf or (lambda: {})
        RNS.Identity.remember(packet_hash=None, destination_hash=probe.source.hash,
                              public_key=probe.source.identity.get_public_key(), app_data=None)
        self.loop = asyncio.get_running_loop()
        self.owner = threading.get_ident()
        self.closed = False
        self.active = {}
        self.serial = 0
        self.inbox = DurableInbox(self.loop, self._receive)
        if templates is None:
            import lxmfy.core
            from meshchatnext.src.backend.bot_process import TEMPLATE_MAP
            # This changes only LXMFy's router constructor. The app's primary
            # router and its callbacks are never replaced.
            lxmfy.core.LXMRouter = NativeAliasRouter
            templates = TEMPLATE_MAP
        self.templates = templates

    def _owner(self):
        if self.owner != threading.get_ident():
            raise RuntimeError("Manage bots from the app loop")
        if self.closed:
            raise RuntimeError("The bot host is closed")

    @staticmethod
    def _identifier(identifier):
        if (not isinstance(identifier, str) or len(identifier) != 32
                or any(c not in "0123456789abcdef" for c in identifier)):
            raise ValueError("Choose a saved bot")
        return identifier

    def directory(self, identifier):
        identifier = self._identifier(identifier)
        directory = self.folder / identifier
        if directory.exists():
            # Upstream opens its own storage/identity paths. Refuse redirects
            # before construction; deleting or starting a bot must never follow
            # a substituted path outside its own private directory.
            if directory.is_symlink() or not directory.is_dir():
                raise ValueError("The bot storage path needs recovery")
            for path in directory.rglob("*"):
                if path.is_symlink():
                    raise ValueError("Bot storage cannot contain symbolic links")
        directory.mkdir(mode=0o700, exist_ok=True)
        return directory

    def config_manager(self):
        """Adapt a current mailbox snapshot to the pinned host-config API."""
        values = self.host_lxmf()
        # Native mailboxes are explicitly opt-in, including failed-send fallback.
        # Passing None upstream would instead enable fallback by default.
        defaults = {"auto_send_failed_messages_to_propagation_node": False,
                    "lxmf_preferred_propagation_node_destination_hash": None,
                    "lxmf_preferred_propagation_node_auto_select": False}
        return SimpleNamespace(**{key: SimpleNamespace(get=lambda value=values.get(key, default): value)
                                  for key, default in defaults.items()})

    def refresh_propagation(self, identifier=None, entry=None):
        """Apply current relay choices only to each bot's own alias router."""
        self._owner()
        from meshchatnext.src.backend.bot_lxmf_config import resolve_effective_bot_lxmf_settings
        manager = self.config_manager()
        for key, item in tuple(self.active.items()):
            if identifier is not None and key != identifier:
                continue
            if entry is not None:
                item["entry"] = deepcopy(entry)
            effective = resolve_effective_bot_lxmf_settings(manager, item["entry"])
            policy = (effective["propagation_fallback_enabled"],
                      effective.get("propagation_node"), effective["autopeer_propagation"])
            if policy == item["propagation_policy"]:
                continue
            core = item["instance"].bot
            core.config.propagation_fallback_enabled, core.config.propagation_node, core.config.autopeer_propagation = policy
            core.router.autopeer = policy[2]
            target = bytes.fromhex(policy[1]) if policy[0] and policy[1] else None
            if core.router.get_outbound_propagation_node() != target:
                link = core.router.outbound_propagation_link
                if link is not None:
                    link.teardown()
                    core.router.outbound_propagation_link = None
                if target is not None:
                    core.router.set_outbound_propagation_node(target)
                else:
                    # The pinned LXMF setter accepts only a 16-byte destination,
                    # not None. Clear our owned alias's cached choice explicitly
                    # so queued work cannot keep using the retired mailbox.
                    core.router.outbound_propagation_node = None
            item["propagation_policy"] = policy

    def start(self, entry):
        self._owner()
        identifier = self._identifier(entry.get("id"))
        if identifier in self.active:
            return self.active[identifier]["address"]
        if len(self.active) >= MAX_ACTIVE:
            raise ValueError("Stop a bot before starting another; eight may run at once")
        kind = entry.get("template_id")
        if kind not in self.templates:
            raise ValueError("Choose an available bot template")
        name = entry.get("name")
        if (not isinstance(name, str) or not name.strip() or len(name) > 256
                or any(ord(c) < 32 for c in name)):
            raise ValueError("Choose a bot name up to 256 characters")
        root = self.directory(identifier)
        from meshchatnext.src.backend.bot_lxmf_config import resolve_effective_bot_lxmf_settings
        settings = resolve_effective_bot_lxmf_settings(self.config_manager(), entry)
        settings.update(cogs_enabled=False, dynamic_cogs_enabled=False,
                        external_cogs_enabled=False, hot_reloading=False,
                        landlock_enabled=False, log_level=None)
        settings.setdefault("permissions_enabled", True)
        settings.setdefault("admins", [self.probe.source.hash.hex()])
        extra = {}
        if "icon" in entry:
            extra["icon"] = deepcopy(entry["icon"])
        if kind == "custom":
            from meshchatnext.src.backend.bot_options import normalize_bot_custom
            custom = normalize_bot_custom(entry.get("custom"))
            if not custom or not custom.get("commands"):
                raise ValueError("Add a command and response for the custom bot")
            extra["custom"] = custom
        if kind == "rrc":
            from meshchatnext.src.backend.bot_handler import normalize_rrc_bot_config
            rrc = normalize_rrc_bot_config(entry.get("rrc"))
            extra.update(rrc_hub=rrc["hub"], rrc_rooms=rrc["rooms"],
                         rrc_nick=rrc.get("nick") or name,
                         rrc_mention_only=rrc["mention_only"],
                         rrc_command_prefix=rrc["prefix"],
                         rrc_rate_seconds=rrc["rate_seconds"])
        self.serial += 1
        generation = self.serial
        # Reticulum and LXMF install signal handlers during construction. This
        # method deliberately stays on the app's Python owner loop.
        template_type = self.templates[kind]
        if kind == "rrc":
            host = self

            class HostedRoomBot(template_type):
                def _handle_rrc_event(instance, event, client, payload):
                    current = host.active.get(identifier)
                    sender = getattr(payload, "src", None)
                    if (host.closed or current is None or current["generation"] != generation
                            or event == "msg" and (not isinstance(sender, bytes)
                                or len(sender) != 16 or host.blocked(sender.hex()))):
                        return
                    return super()._handle_rrc_event(event, client, payload)

            template_type = HostedRoomBot
        instance = template_type(
            name=name.strip(), storage_path=str(root / ("data.sqlite3" if kind == "reminder" else "data")),
            config_path=str(root / "config"),
            reticulum_config_dir=str(Path(self.probe.reticulum.configdir)),
            lxmf_settings=settings, test_mode=False, **extra)
        core = instance.bot
        try:
            if (core._owns_reticulum or core.local is None
                    or not isinstance(core.router, NativeAliasRouter)):
                raise RuntimeError("The bot did not attach to the app's Reticulum instance")
            instance._stop_event = threading.Event()
            # Extension commands are desktop functionality. A native app may
            # run bundled templates and configured replies, never downloaded code.
            for command in ("loadext", "reloadext"):
                core.commands.pop(command, None)
            address = core.local.hash
            RNS.Identity.remember(packet_hash=None, destination_hash=address,
                                  public_key=core.identity.get_public_key(), app_data=None)
            core.router.register_delivery_callback(
                lambda message: self.inbox.receive((identifier, generation, message)),
                require_propagation_delivery=True)
            self.active[identifier] = dict(instance=instance, generation=generation,
                                           address=address.hex(), last_tick_error="", entry=deepcopy(entry),
                                           propagation_policy=(settings["propagation_fallback_enabled"],
                                               settings.get("propagation_node"), settings["autopeer_propagation"]))
            if not settings["propagation_fallback_enabled"]:
                core.router.outbound_propagation_node = None
            return address.hex()
        except BaseException:
            self._cleanup(instance)
            raise

    def _receive(self, value):
        identifier, generation, message = value
        item = self.active.get(identifier)
        if (self.closed or item is None or item["generation"] != generation
                or message.signature_validated is not True
                or message.destination_hash.hex() != item["address"]
                or self.blocked(message.source_hash.hex())):
            return False
        item["instance"].bot._message_received(message)
        return True

    def identity_for(self, address):
        if self.closed or self.blocked(address.hex()):
            return None
        for item in tuple(self.active.values()):
            if item["address"] == address.hex():
                return item["instance"].bot.identity
        return None

    @staticmethod
    def _verified(message):
        if message.packed is None:
            message.pack()
        decoded = LXMF.LXMessage.unpack_from_bytes(message.packed)
        if (decoded.signature_validated is not True
                or decoded.hash != message.hash
                or decoded.source_hash != message.source_hash
                or decoded.destination_hash != message.destination_hash):
            raise ValueError("The local bot message signature is invalid")
        return decoded

    @staticmethod
    def _delivered(message):
        # Standard LXMF completion; only called after the real recipient has
        # accepted the verified packet. This does not create a radio receipt.
        message._LXMessage__mark_delivered()

    def send_local(self, message):
        target = next(((key, item) for key, item in self.active.items()
                       if item["address"] == message.destination_hash.hex()), None)
        if target is None:
            return False
        self._owner()
        if message.source_hash != self.probe.source.hash:
            raise ValueError("Use this app's identity to message its local bot")
        identifier, item = target
        if not self._receive((identifier, item["generation"], self._verified(message))):
            raise ValueError("The local bot cannot receive this message")
        self._delivered(message)
        return True

    async def tick(self):
        self._owner()
        sent = 0
        # No bot or scheduler thread is started. Run the unchanged registered
        # tasks at their existing cron cadence, then drain a bounded batch.
        now = datetime.now()
        for item in tuple(self.active.values()):
            instance = item["instance"]
            core = instance.bot
            for task in tuple(core.scheduler.tasks.values()):
                if not task.should_run(now):
                    continue
                try:
                    result = task.callback()
                    if inspect.isawaitable(result):
                        async with asyncio.timeout(10):
                            await result
                    task.last_run = now
                except Exception:
                    item["last_tick_error"] = "A scheduled bot task could not finish"
            per_bot = 0
            while sent < MAX_TICK_SENDS and per_bot < MAX_TICK_SENDS // MAX_ACTIVE and not core.queue.empty():
                message = core.queue.get_nowait()
                sent += 1
                per_bot += 1
                if self.blocked(message.destination_hash.hex()):
                    # A blocked destination must not receive a queued reply.
                    continue
                try:
                    if message.destination_hash == self.probe.source.hash:
                        if not self.probe.receive(self._verified(message)):
                            # Keep it pending when the primary inbox did not commit.
                            core.queue.put_nowait(message)
                            break
                        self._delivered(message)
                    else:
                        core.router.handle_outbound(message)
                except Exception:
                    core.queue.put_nowait(message)
                    item["last_tick_error"] = "A bot reply could not be sent; it remains queued"
                    break
            if sent >= MAX_TICK_SENDS:
                break

    @staticmethod
    def _cleanup(instance):
        core = instance.bot
        if instance._stop_event is None:
            instance._stop_event = threading.Event()
        instance._stop_event.set()
        core.router.register_delivery_callback(None)
        # LXMFy registers one listener beyond those owned by its LXMF router.
        # Removing only the router listeners would leak retired bot instances.
        for handler in tuple(RNS.Transport.announce_handlers):
            if getattr(handler, "bot", None) is core:
                RNS.Transport.deregister_announce_handler(handler)
        core.cleanup()

    def stop(self, identifier):
        self._owner()
        identifier = self._identifier(identifier)
        item = self.active.pop(identifier, None)
        if item is None:
            return False
        self._cleanup(item["instance"])
        return True

    async def close(self):
        if self.closed:
            return
        self._owner()
        # Release transport threads waiting on inbox commitment before closing
        # links. Their late callbacks can no longer execute retired commands.
        self.inbox.close()
        for identifier in tuple(self.active):
            self.stop(identifier)
        self.closed = True
