# SPDX-License-Identifier: 0BSD
"""Private bot controls compatible with the shipped neXt Bots page."""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import sqlite3
import time
import uuid

from aiohttp import web
from meshchatnext.src.backend.bot_handler import BotHandler, normalize_rrc_bot_config
from meshchatnext.src.backend.bot_lxmf_config import (
    describe_bot_lxmf_config, merge_bot_lxmf_overrides, validate_bot_lxmf_patch)
from meshchatnext.src.backend.bot_options import normalize_bot_custom, normalize_bot_icon
from meshchatnext.src.backend.http.uploads import read_json_limited, PayloadTooLargeError

from bot_runtime import NativeBotHost

PREFIX = "/api/v1/bots"
MAX_SAVED = 32


class BotRuntime:
    _template_default_icon = staticmethod(BotHandler._template_default_icon)
    def get_available_templates(self):
        descriptions = {"echo": "Replies with what you send.",
                        "note": "Save and find your private notes.",
                        "reminder": "Receive scheduled reminders while neXt runs.",
                        "custom": "Choose commands and their fixed replies.",
                        "rrc": "Answer commands in Relay Chat rooms you choose."}
        return [dict(row, description=descriptions[row["id"]])
                for row in BotHandler.get_available_templates(self)]

    def __init__(self, probe, folder, blocked, *, contact_added=None, host_lxmf=None):
        self.folder = Path(folder)
        self.host = NativeBotHost(probe, self.folder, blocked, host_lxmf=host_lxmf)
        self.contact_added = contact_added
        self.closed = False
        self.storage_error = ""
        self.db = None
        path = self.folder / "bots.sqlite3"
        try:
            if path.is_symlink():
                raise ValueError("Bot settings need storage recovery")
            self.db = sqlite3.connect(path)
            self.db.execute("CREATE TABLE IF NOT EXISTS bots (id TEXT PRIMARY KEY, entry TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 0, address TEXT, started REAL, error TEXT NOT NULL DEFAULT '')")
            self.db.commit()
            path.chmod(0o600)
            for row in self.rows():
                if row["enabled"]:
                    try:
                        self._start(row["entry"])
                    except Exception:
                        self._error(row["id"], "This bot could not resume; check its settings and restart it")
        except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
            # A damaged optional feature must not blank ordinary messaging or
            # replace its stored identities with newly generated ones.
            if self.db is not None:
                self.db.close()
                self.db = None
            self.storage_error = "Bot settings need recovery; existing files have been kept"

    def rows(self):
        if self.db is None:
            return []
        rows = list(self.db.execute("SELECT id,entry,enabled,address,started,error FROM bots ORDER BY id LIMIT 33"))
        if len(rows) > MAX_SAVED:
            raise ValueError("Too many saved bot profiles; existing data needs recovery")
        result = []
        for key, raw, enabled, address, started, error in rows:
            NativeBotHost._identifier(key)
            entry = json.loads(raw)
            if not isinstance(entry, dict) or entry.get("id") != key:
                raise ValueError("Saved bot settings need recovery")
            entry = self.normalized(entry, {})
            result.append(dict(id=key, entry=entry, enabled=bool(enabled), address=address,
                               started=started, error=error))
        return result

    def row(self, identifier):
        NativeBotHost._identifier(identifier)
        row = next((row for row in self.rows() if row["id"] == identifier), None)
        if row is None:
            raise KeyError(identifier)
        return row

    def _error(self, identifier, error):
        with self.db:
            self.db.execute("UPDATE bots SET error=? WHERE id=?", (error, identifier))

    def _save(self, entry):
        with self.db:
            self.db.execute("INSERT INTO bots(id,entry) VALUES (?,?) ON CONFLICT(id) DO UPDATE SET entry=excluded.entry",
                            (entry["id"], json.dumps(entry, sort_keys=True)))

    @staticmethod
    def normalized(previous, changes):
        entry = deepcopy(previous)
        allowed = {"template_id", "name", "bot_id", "lxmf_config", "rrc", "icon", "custom"}
        if not isinstance(changes, dict) or set(changes) - allowed:
            raise ValueError("Use the available bot settings")
        template = changes.get("template_id", entry.get("template_id"))
        if template not in ("echo", "note", "reminder", "custom", "rrc"):
            raise ValueError("Choose an available bot template")
        if entry.get("template_id") not in (None, template):
            raise ValueError("Create a new bot to use a different template")
        entry["template_id"] = template
        name = changes.get("name", entry.get("name", template.title() + " Bot"))
        if (not isinstance(name, str) or not name.strip() or len(name.strip()) > 256
                or any(ord(c) < 32 or ord(c) == 127 for c in name)):
            raise ValueError("Choose a bot name up to 256 characters")
        entry["name"] = name.strip()
        if "lxmf_config" in changes:
            patch = changes["lxmf_config"]
            if not isinstance(patch, dict):
                raise ValueError("LXMF settings must be an object")
            validate_bot_lxmf_patch(patch)
            entry["lxmf_config"] = merge_bot_lxmf_overrides(entry.get("lxmf_config"), patch)
        if "rrc" in changes:
            if template != "rrc":
                raise ValueError("Relay Chat settings apply only to an RRC bot")
            entry["rrc"] = normalize_rrc_bot_config(changes["rrc"])
        if template == "rrc" and "rrc" not in entry:
            raise ValueError("Choose the Relay Chat hub and rooms")
        if "icon" in changes:
            entry["icon"] = normalize_bot_icon(changes["icon"])
        if "custom" in changes:
            if template != "custom":
                raise ValueError("Custom commands apply only to a custom bot")
            entry["custom"] = normalize_bot_custom(changes["custom"])
        if template == "custom" and not (entry.get("custom") or {}).get("commands"):
            raise ValueError("Add a command and response for the custom bot")
        return entry

    def _start(self, entry):
        identifier = entry["id"]
        address = self.host.start(entry)
        try:
            if self.contact_added is not None:
                self.contact_added(address, entry["name"])
            with self.db:
                self.db.execute("UPDATE bots SET enabled=1,address=?,started=?,error='' WHERE id=?",
                                (address, time.time(), identifier))
        except BaseException:
            self.host.stop(identifier)
            raise
        return address

    async def configure(self, action, data):
        self.host._owner()
        if self.db is None:
            raise RuntimeError(self.storage_error)
        identifier = data.get("bot_id")
        if action == "start":
            previous = self.row(identifier)["entry"] if identifier else {"id": uuid.uuid4().hex}
            if not identifier and len(self.rows()) >= MAX_SAVED:
                raise ValueError("Remove an unused bot before creating another")
            entry = self.normalized(previous, data)
            self._save(entry)
            try:
                self._start(entry)
            except Exception:
                self._error(entry["id"], "This bot could not start; check its settings and try again")
                raise
            return {"success": True, "bot_id": entry["id"]}
        row = self.row(identifier)
        if action in ("update", "lxmf-config"):
            changes = dict(data)
            if action == "lxmf-config" and set(changes) != {"bot_id", "lxmf_config"}:
                raise ValueError("Choose the bot and its LXMF settings")
            entry = self.normalized(row["entry"], changes)
            self._save(entry)
            self.host.refresh_propagation(identifier, entry)
            return dict(success=True, lxmf_config=entry.get("lxmf_config", {}),
                        rrc=entry.get("rrc"), icon=entry.get("icon"), custom=entry.get("custom"))
        if set(data) != {"bot_id"}:
            raise ValueError("Choose only the saved bot")
        if action in ("stop", "restart", "delete"):
            self.host.stop(identifier)
            with self.db:
                self.db.execute("UPDATE bots SET enabled=0 WHERE id=?", (identifier,))
        if action == "restart":
            self._start(row["entry"])
        elif action == "delete":
            directory = self.host.directory(identifier)
            # directory() rejects every symbolic link before removal.
            shutil.rmtree(directory)
            with self.db:
                self.db.execute("DELETE FROM bots WHERE id=?", (identifier,))
        elif action == "announce":
            item = self.host.active.get(identifier)
            if item is None:
                raise RuntimeError("Start this bot before sending its announce")
            core = item["instance"].bot
            if not core.announce_enabled:
                raise RuntimeError("Enable announces in this bot's settings first")
            core.announce_now(force=True)
        elif action != "stop":
            raise ValueError("Choose an available bot action")
        return dict(success=True, bot_id=identifier)

    def status(self):
        bots = []
        for row in self.rows():
            entry = row["entry"]
            item = self.host.active.get(row["id"])
            meta = describe_bot_lxmf_config(self.host.config_manager(), entry)
            bots.append(dict(id=row["id"], template=entry["template_id"],
                             template_id=entry["template_id"], name=entry["name"],
                             address=row["address"], lxmf_address=row["address"],
                             full_address=row["address"], running=item is not None,
                             pid=None, storage_dir=None,
                             last_error=(item or {}).get("last_tick_error") or row["error"],
                             rrc=entry.get("rrc"), icon=entry.get("icon"),
                             icon_cleared="icon" in entry and entry["icon"] is None,
                             custom=entry.get("custom"), last_started_at=row["started"],
                             uptime_seconds=max(0, int(time.time() - row["started"])) if item and row["started"] else None,
                             last_announce_at=None, **meta))
        return dict(status=dict(has_lxmfy=True, detection_error=self.storage_error or None,
                                running_bots=[row for row in bots if row["running"]], bots=bots),
                    templates=self.get_available_templates(), detection_error=self.storage_error or None,
                    runtime_notice="Bots run while neXt is active. iOS may pause them when the app is suspended.")

    def register(self, router):
        async def status(request):
            return web.json_response(self.status(), headers={"Cache-Control": "no-store"})
        router.add_get(PREFIX + "/status", status)

        def change(action):
            async def handler(request):
                try:
                    data = await read_json_limited(request)
                    if not isinstance(data, dict):
                        raise ValueError("Choose the bot and its settings")
                    return web.json_response(await self.configure(action, data))
                except PayloadTooLargeError:
                    raise web.HTTPRequestEntityTooLarge(max_size=1_048_576, actual_size=1_048_577) from None
                except ValueError as error:
                    return web.json_response({"message": str(error)}, status=400)
                except TypeError:
                    return web.json_response({"message": "Check the selected bot and its settings"}, status=400)
                except KeyError:
                    return web.json_response({"message": "That saved bot is unavailable"}, status=404)
                except RuntimeError as error:
                    return web.json_response({"message": str(error)}, status=409)
                except (OSError, sqlite3.Error):
                    return web.json_response({"message": "Bot settings could not be saved; existing data is intact"}, status=503)
            return handler
        for action in ("start", "stop", "restart", "delete", "announce"):
            router.add_post(PREFIX + "/" + action, change(action))
        for action in ("update", "lxmf-config"):
            router.add_patch(PREFIX + "/" + action, change(action))

        async def log(request):
            try:
                row = self.row(request.query.get("bot_id"))
            except (KeyError, ValueError):
                raise web.HTTPNotFound() from None
            text = row["error"] or "Native bots run within neXt; no separate process log is created."
            return web.json_response(dict(log=text, total_bytes=len(text.encode("utf-8")),
                                          truncated=False))
        router.add_get(PREFIX + "/subprocess-log", log)

        async def export(request):
            data = await read_json_limited(request)
            try:
                if not isinstance(data, dict):
                    raise ValueError("Choose a saved bot")
                row = self.row(data.get("bot_id"))
                path = self.host.directory(row["id"]) / "config" / "identity"
                if not path.is_file():
                    raise KeyError(row["id"])
            except (KeyError, ValueError, TypeError):
                raise web.HTTPNotFound() from None
            return web.FileResponse(path, headers={"Content-Disposition": 'attachment; filename="bot_' + row["id"] + '_identity"', "Cache-Control": "no-store"})
        router.add_post(PREFIX + "/export", export)

    def settings_changed(self):
        self.host.refresh_propagation()

    async def tick(self):
        if not self.closed:
            self.settings_changed()
            await self.host.tick()

    async def close(self):
        if self.closed:
            return
        self.closed = True
        # Closing the app preserves the explicit enabled choice for next launch.
        await self.host.close()
        if self.db is not None:
            self.db.close()
            self.db = None
