# SPDX-License-Identifier: 0BSD
"""Released RNS FileSync protocol, confined to neXt's own selected sync files.

Lifecycle follows the released RnsFilesyncHandler. No second Reticulum stack,
external folder access, local process execution or automatic startup is added.
"""
import asyncio
import contextlib
import os
from pathlib import Path
import re
import shutil
import threading

import RNS
from aiohttp import web
from rns_filesync.service import FileSyncService
from meshchatnext.src.backend import constants
from meshchatnext.src.backend.http.routes.filesync import register_filesync_routes
from meshchatnext.src.backend.rns_filesync_handler import RnsFilesyncHandler, MANAGER_UPLOAD_MAX_BYTES
from meshchatnext.src.backend.http.uploads import (
    PayloadTooLargeError, read_field_limited, read_field_text_limited, write_field_to_path,
)

MAX_RESOURCE = 2 * 1024**3
RESERVE = 128 * 1024**2


def valid_peer(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-fA-F0-9]{32}", value):
        raise ValueError("Enter a 32-character FileSync identity or destination")
    return value.lower()


class MobileFileSyncService(FileSyncService):
    def __init__(self, *, blocked, active, **kwargs):
        super().__init__(**kwargs)
        self.blocked, self.active = blocked, active
        self.receive_lock = threading.Lock()
        self.reservations = {}

    def identity_allowed(self, identity):
        if identity is None or not self.active() or not self._running:
            return False
        try:
            return not any(self.blocked(value) for value in (
                identity.hash.hex(),
                RNS.Destination.hash_from_name_and_identity("lxmf.delivery", identity).hex(),
                RNS.Destination.hash_from_name_and_identity("rns_filesync.filesync", identity).hex(),
            ))
        except Exception:
            return False

    def link_allowed(self, link):
        identity = link.get_remote_identity()
        if identity is None and getattr(link, "initiator", False) is True:
            identity = link.destination.identity
        return self.identity_allowed(identity)

    def connect_peer(self, identity_hash, timeout=None):
        raw = bytes.fromhex(identity_hash) if isinstance(identity_hash,str) else identity_hash
        if not isinstance(raw,bytes) or len(raw)!=16:
            return dict(ok=False,error="Invalid FileSync peer")
        known = RNS.Identity.recall(raw)
        if (not self.active() or not self._running or self.blocked(raw.hex())
                or known is not None and not self.identity_allowed(known)):
            return dict(ok=False,error="This FileSync peer is blocked or unavailable")
        result = super().connect_peer(identity_hash,timeout=60 if timeout is None else min(60,timeout))
        if not self.active() or not self._running or known is not None and not self.identity_allowed(known):
            if result.get("peer_id"): self.disconnect_peer(result["peer_id"])
            return dict(ok=False,error="FileSync stopped while finding this peer")
        return result

    def _on_link_established(self, link):
        if not self.active() or not self._running:
            link.teardown(); return
        remote = link.get_remote_identity()
        if remote is None:
            # Standard clients identify after their link becomes active. Do not
            # exchange the inventory with an unidentified inbound link.
            link.set_remote_identified_callback(self._on_remote_identified)
            link.set_link_closed_callback(self._on_link_closed)
            return
        if not self.identity_allowed(remote):
            link.teardown(); return
        super()._on_link_established(link)

    def _on_remote_identified(self, link, identity):
        if not self.identity_allowed(identity):
            link.teardown(); return
        super()._on_remote_identified(link, identity)

    def _require_perm(self, link, permission):
        return self.link_allowed(link) and super()._require_perm(link, permission)

    def _send(self, link, payload):
        if self.link_allowed(link):
            super()._send(link, payload)

    def _on_packet(self, message, packet):
        if self.link_allowed(packet.link):
            super()._on_packet(message, packet)

    def _on_resource_advert(self, advertisement):
        try:
            if not self.link_allowed(advertisement.link):
                return False
            size = advertisement.get_data_size()
            segment = advertisement.get_hash()
            first = getattr(advertisement, "o", segment)
            index, count = getattr(advertisement, "i", 1), getattr(advertisement, "l", 1)
            if (type(size) is not int or not 0 <= size <= MAX_RESOURCE
                    or not isinstance(segment, bytes) or len(segment) != 32
                    or not isinstance(first, bytes) or len(first) != 32
                    or type(index) is not int or type(count) is not int
                    or not 1 <= index <= count <= MAX_RESOURCE + 1):
                return False
            key = (id(advertisement.link), first)
            with self.receive_lock:
                old = self.reservations.get(key)
                if old:
                    if old[0] != size or old[1] + 1 != index or old[2] != count or old[3] == segment:
                        return False
                elif (index != 1 or first != segment or len(self.reservations) >= 2
                        or shutil.disk_usage(self.sync_directory).free <= size + sum(v[0] for v in self.reservations.values()) + RESERVE):
                    return False
                if not super()._on_resource_advert(advertisement):
                    return False
                self.reservations[key] = (size, index, count, segment)
            return True
        except Exception:
            return False

    def _on_resource_concluded(self, resource):
        with self.receive_lock:
            self.reservations.pop((id(resource.link), getattr(resource, "original_hash", resource.hash)), None)
        if not self.link_allowed(resource.link):
            self._release_inbound_resource(resource.link)
            self._discard_resource_data(resource)
            with contextlib.suppress(Exception): resource.cancel()
            return
        super()._on_resource_concluded(resource)

    def _on_link_closed(self, link):
        with self.receive_lock:
            for key in tuple(self.reservations):
                if key[0] == id(link): self.reservations.pop(key)
        super()._on_link_closed(link)


class MobileFilesyncHandler(RnsFilesyncHandler):
    def __init__(self, probe, folder, blocked, active, emit):
        self.blocked, self.active = blocked, active
        folder = Path(folder)
        if folder.is_symlink() or (folder/"filesync").is_symlink() or (folder/"filesync"/"sync").is_symlink():
            raise ValueError("FileSync storage cannot be a symbolic link")
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        super().__init__(probe.reticulum, probe.source.identity, str(folder), emit)

    def _resolve_sync_directory(self, path):
        if not isinstance(path, str) or not path or len(path) > 2048 or "\0" in path:
            return None
        root = Path(self.storage_dir) / "filesync" / "sync"
        # Never let a restored settings path select identity, database, caches,
        # another service's files or an external folder.
        if not root.resolve().is_relative_to(Path(self.storage_dir)):
            return None
        candidate = Path(path)
        if not candidate.is_absolute(): candidate = root / candidate
        current = candidate
        while current != Path(self.storage_dir) and current != current.parent:
            if current.is_symlink(): return None
            current = current.parent
        resolved = candidate.resolve()
        return str(resolved) if resolved.is_relative_to(root.resolve()) else None

    def list_directories(self, path=None):
        current=self._resolve_sync_directory(path or self._sync_directory)
        if current is None or not Path(current).is_dir():
            return dict(ok=False,error="Choose a folder inside this app's sync files")
        root=Path(self.storage_dir)/"filesync"/"sync"
        selected=Path(current)
        children=[]
        for child in sorted(selected.iterdir(),key=lambda p:p.name.casefold()):
            if child.is_dir() and not child.name.startswith(".") and self._resolve_sync_directory(str(child)):
                children.append(dict(name=child.name,path=str(child)))
        return dict(ok=True,root=str(root),current=str(selected),
                    parent=None if selected==root else str(selected.parent),directories=children)

    def suggest_shared_sync_directory(self):
        return dict(ok=True, path=str(Path(self.storage_dir)/"filesync"/"sync"), android=False, requires_all_files_access=False)

    def settings_values(self, sync_directory=None, monitor=None, announce_interval=None):
        values = {}
        if sync_directory is not None:
            path = self._resolve_sync_directory(sync_directory)
            if path is None: raise ValueError("Choose a folder inside this app's sync files")
            values["sync_directory"] = path
        if monitor is not None:
            if type(monitor) is not bool: raise ValueError("Invalid folder monitoring option")
            values["monitor"] = monitor
        if announce_interval is not None:
            if type(announce_interval) is not int or not constants.MIN_ANNOUNCE_INTERVAL_SECONDS <= announce_interval <= 86400:
                raise ValueError("Choose an announce interval from 60 to 86400 seconds")
            values["announce_interval"] = announce_interval
        return values

    def update_settings(self, **kwargs):
        values = self.settings_values(**kwargs)
        if not self.active(): return dict(ok=False,error="FileSync is stopped")
        return super().update_settings(**values)

    def start(self, **kwargs):
        values = self.settings_values(**kwargs)
        with self._lock:
            if not self.active(): return dict(ok=False,error="FileSync is stopped")
            if self.service is not None and self.service.get_status().get("running"):
                return dict(ok=True,already_running=True,**self.service.get_status())
            directory = values.get("sync_directory",self._sync_directory)
            if self._resolve_sync_directory(directory) is None: raise ValueError("Invalid sync folder")
            os.makedirs(directory,mode=0o700,exist_ok=True)
            if self._resolve_sync_directory(directory) != directory: raise ValueError("Sync folder changed")
            permissions = self._load_permissions()
            service = MobileFileSyncService(identity=self.identity,sync_directory=directory,
                storage_dir=self._root,reticulum=self.reticulum,permissions=permissions,
                own_reticulum=False,blocked=self.blocked,active=self.active)
            self._wire_callbacks(service)
            try:
                destination = service.start(monitor=values.get("monitor",self._monitor),
                    announce_interval=values.get("announce_interval",self._announce_interval))
                if not self.active(): raise RuntimeError("FileSync stopped while starting")
                self._sync_directory = directory
                self._monitor = values.get("monitor",self._monitor)
                self._announce_interval = values.get("announce_interval",self._announce_interval)
                self._permissions_cache = permissions
                self._save_settings()
            except BaseException:
                service.stop(); raise
            self.service = service
            return dict(ok=True,**service.get_status())

    def connect_peer(self, identity_hash):
        peer = valid_peer(identity_hash)
        if not self.active() or self.blocked(peer):
            return dict(ok=False,error="This FileSync peer is blocked or unavailable")
        with self._lock:
            service=self.service
        if service is None:
            return dict(ok=False,error="Start FileSync before connecting a peer")
        # Path lookup may take time on a radio. Never hold the handler lock:
        # Stop must close the current service without waiting for that lookup.
        result=service.connect_peer(peer,timeout=60)
        with self._lock:
            current=self.service is service and self.active()
        if not current:
            if result.get("peer_id"): service.disconnect_peer(result["peer_id"])
            return dict(ok=False,error="FileSync stopped while finding this peer")
        return result


class FileSyncRuntime:
    def __init__(self, probe, folder, blocked, publish):
        self.closed = False
        self.loop = asyncio.get_running_loop()
        self.events = set()
        self.slots = asyncio.Semaphore(2)
        def emit(value):
            def schedule():
                if self.closed: return
                task=self.loop.create_task(publish(value));self.events.add(task)
                task.add_done_callback(self.events.discard)
                task.add_done_callback(lambda done: done.exception() if not done.cancelled() else None)
            if not self.loop.is_closed(): self.loop.call_soon_threadsafe(schedule)
        self.handler = MobileFilesyncHandler(probe,folder,blocked,lambda:not self.closed,emit)

    def register(self, router):
        context = self
        class App:
            rns_filesync_handler = context.handler
            def _require_rns_tool_handler(self, handler, name):
                return web.json_response({"message":"FileSync is stopped"},status=503) if context.closed else None
        routes=web.RouteTableDef();register_filesync_routes(routes,App())
        for route in routes:
            if route.path in ["/api/v1/filesync/start","/api/v1/filesync/settings","/api/v1/filesync/upload"]:
                continue
            handler=route.handler
            async def bounded(request, handler=handler):
                async with self.slots:
                    if self.closed: raise web.HTTPServiceUnavailable(text="FileSync is stopped")
                    return await handler(request)
            router.add_route(route.method,route.path,bounded,**route.kwargs)
        router.add_post("/api/v1/filesync/upload",self.upload)
        router.add_post("/api/v1/filesync/start",self.settings)
        router.add_patch("/api/v1/filesync/settings",self.settings)

    async def upload(self, request):
        async with self.slots:
            if self.closed: raise web.HTTPServiceUnavailable(text="FileSync is stopped")
            if shutil.disk_usage(self.handler.storage_dir).free <= RESERVE+2*MANAGER_UPLOAD_MAX_BYTES:
                return web.json_response({"message":"Free some space before importing files"},status=507)
            temporary=None
            try:
                filename=None; subdirectory=None
                reader=await request.multipart()
                async with asyncio.timeout(180):
                    while True:
                        field=await reader.next()
                        if field is None: break
                        if field.name=="path":
                            subdirectory=(await read_field_text_limited(field)).strip() or None
                        elif field.name=="file":
                            if temporary is not None: raise ValueError("Choose one file at a time")
                            filename=field.filename or "download"
                            temporary=await asyncio.to_thread(self.handler.manager_upload_staging_path)
                            await write_field_to_path(field,temporary,MANAGER_UPLOAD_MAX_BYTES)
                        else:
                            await read_field_limited(field,65536)
                if temporary is None: raise ValueError("Choose a file to import")
                if self.closed: raise web.HTTPServiceUnavailable(text="FileSync is stopped")
                result=await asyncio.to_thread(self.handler.manager_upload_file,
                    filename=filename,src_path=temporary,subdir=subdirectory)
                if not result.get("ok"):
                    return web.json_response({"message":result.get("error","Could not import this file")},status=400)
                return web.json_response(result)
            except PayloadTooLargeError:
                return web.json_response({"message":"Choose a file up to 64 MB."},status=413)
            except (ValueError,TimeoutError):
                return web.json_response({"message":"Choose one valid file inside the sync folder"},status=400)
            finally:
                # Includes task cancellation and interrupted native file uploads.
                # The chosen destination is never removed; this is only the
                # exact staging file created for this request.
                if temporary is not None:
                    with contextlib.suppress(FileNotFoundError): os.unlink(temporary)

    async def settings(self, request):
        async with self.slots:
            if self.closed: raise web.HTTPServiceUnavailable(text="FileSync is stopped")
            try:
                raw=bytearray()
                async with asyncio.timeout(5):
                    while len(raw)<=8192:
                        part=await request.content.read(8193-len(raw))
                        if not part: break
                        raw.extend(part)
                if len(raw)>8192: raise ValueError("FileSync settings are too large")
                import json
                data=json.loads(raw or b"{}")
                if type(data) is not dict or set(data)-{"sync_directory","monitor","announce_interval"}:
                    raise ValueError("Invalid FileSync settings")
                call=self.handler.start if request.path.endswith("/start") else self.handler.update_settings
                result=await asyncio.to_thread(call,**data)
                return web.json_response(result,status=200 if result.get("ok") else 400)
            except (ValueError,TypeError):
                return web.json_response({"message":"Choose valid FileSync folder and settings"},status=400)

    async def tick(self):
        service=self.handler.service
        if service is None: return
        with service._lock: links=tuple(service._links.items())
        for peer,link in links:
            if not service.link_allowed(link):
                identity=link.get_remote_identity()
                if identity is None and getattr(link,"initiator",False) is True:
                    identity=link.destination.identity
                with service._lock:
                    if identity is not None: service._desired_peers.discard(identity.hash.hex())
                service.disconnect_peer(peer)

    async def close(self):
        self.closed=True
        await asyncio.to_thread(self.handler.teardown)
        if self.events: await asyncio.gather(*tuple(self.events),return_exceptions=True)
