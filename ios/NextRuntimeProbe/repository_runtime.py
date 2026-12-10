# SPDX-License-Identifier: 0BSD
"""Explicit, read-only HTTP sharing of the repository's own chosen files.

The protected app API owns imports and lifecycle. The separate optional HTTP
listener exposes only uploads/bundled basenames, never the application tree.
"""

import asyncio
import contextlib
import html
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
from urllib.parse import quote

from aiohttp import web
from meshchatnext.src.backend.http.uploads import (
    PayloadTooLargeError,
    write_field_to_path,
)

MAX_UPLOAD = 256 * 1024**2
RESERVE = 128 * 1024**2
PREFIX = "/api/v1/repository-server"


def filename(value):
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= 240
        or ".." in value
        or not re.fullmatch(r"[A-Za-z0-9._+\-]+", value)
    ):
        raise ValueError(
            "Choose a filename containing letters, numbers, dots, dashes or underscores"
        )
    return value


class RepositoryRuntime:
    def __init__(self, folder):
        self.folder = Path(folder)
        if self.folder.is_symlink():
            raise ValueError("Repository storage cannot be a symbolic link")
        self.folder.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.uploads = self.folder / "uploads"
        self.bundled = self.folder / "bundled"
        self.staging = self.folder / "incoming"
        for path in (self.uploads, self.bundled, self.staging):
            if path.is_symlink():
                raise ValueError("Repository storage cannot be a symbolic link")
            path.mkdir(mode=0o700, exist_ok=True)
        self.closed = False
        self.runner = None
        self.host = self.port = None
        self.last_host = self.last_port = None
        self.lifecycle = asyncio.Lock()
        self.imports = asyncio.Semaphore(2)
        self.reads = asyncio.Semaphore(8)

    def check(self):
        if self.closed:
            raise web.HTTPServiceUnavailable(text="Repository sharing is stopped")
        for path in (self.folder, self.uploads, self.bundled, self.staging):
            if path.is_symlink() or not path.is_dir():
                raise web.HTTPServiceUnavailable(
                    text="Repository storage is unavailable"
                )

    def entries(self):
        self.check()
        rows = []
        for directory, source in ((self.bundled, "bundled"), (self.uploads, "upload")):
            for path in sorted(directory.iterdir(), key=lambda item: item.name.lower()):
                try:
                    filename(path.name)
                    info = path.lstat()
                    if not stat.S_ISREG(info.st_mode):
                        continue
                    rows.append(dict(name=path.name, bytes=info.st_size, source=source))
                except (OSError, ValueError):
                    continue
        return rows

    def status(self):
        self.check()
        host = self.host
        shown = f"[{host}]" if host and ":" in host else host
        return dict(
            root=str(self.folder),
            uploads_dir=str(self.uploads),
            bundled_dir=str(self.bundled),
            bundled_targets=[],
            buildtime_bundled_wheels_dir=None,
            http=dict(
                running=self.runner is not None,
                host=host,
                port=self.port,
                url=f"http://{shown}:{self.port}/" if host is not None else None,
                last_host=self.last_host,
                last_port=self.last_port,
            ),
        )

    async def settings(self, request):
        raw = bytearray()
        async with asyncio.timeout(5):
            while len(raw) <= 8192:
                part = await request.content.read(8193 - len(raw))
                if not part:
                    break
                raw.extend(part)
        if len(raw) > 8192:
            raise ValueError("Repository settings are too large")
        data = json.loads(raw or b"{}")
        if type(data) is not dict or set(data) - {"host", "port"}:
            raise ValueError("Invalid repository settings")
        host = data.get("host", self.last_host or "127.0.0.1")
        port = data.get("port", self.last_port if self.last_port is not None else 8787)
        if host == "localhost":
            host = "127.0.0.1"
        if not isinstance(host, str) or len(host) > 64:
            raise ValueError("invalid_host")
        address = ipaddress.ip_address(host)
        if address.is_multicast:
            raise ValueError("invalid_host")
        if type(port) is not int or not 0 <= port <= 65535:
            raise ValueError("invalid_port")
        return str(address), port

    async def _start(self, host, port):
        self.check()
        if self.runner is not None:
            return dict(ok=False, error="already_running")
        app = web.Application(client_max_size=8192)
        app.router.add_get("/", self.index)
        app.router.add_get("/index.html", self.index)
        app.router.add_get("/{category:uploads|bundled}/{name}", self.download)
        runner = web.AppRunner(
            app,
            access_log=None,
            handle_signals=False,
            shutdown_timeout=2,
            keepalive_timeout=5,
            max_line_size=8190,
            max_field_size=8190,
        )
        try:
            await runner.setup()
            site = web.TCPSite(runner, host, port)
            await site.start()
            sockets = runner.addresses
            if len(sockets) != 1:
                raise OSError("Unexpected repository listener")
            self.host, self.port = host, sockets[0][1]
            self.last_host, self.last_port = host, self.port
            self.runner = runner
            return dict(ok=True, **self.status()["http"])
        except BaseException:
            await runner.cleanup()
            self.runner = None
            self.host = self.port = None
            raise

    async def start(self, host, port):
        async with self.lifecycle:
            return await self._start(host, port)

    async def restart(self, host, port):
        async with self.lifecycle:
            await self._stop()
            return await self._start(host, port)

    async def _stop(self):
        runner, self.runner = self.runner, None
        self.host = self.port = None
        if runner is not None:
            await runner.cleanup()
        return dict(ok=True)

    async def stop(self):
        async with self.lifecycle:
            return await self._stop()

    async def close(self):
        self.closed = True
        await self.stop()

    async def index(self, request):
        rows = self.entries()
        links = [
            "<!doctype html><html lang=en><meta charset=utf-8><title>neXt repository</title>",
            "<h1>neXt shared files</h1><p>Only files chosen for this repository are shared.</p><ul>",
        ]
        for row in rows:
            category = "uploads" if row["source"] == "upload" else "bundled"
            links.append(
                f'<li><a href="{category}/{quote(row["name"], safe="")}">{html.escape(row["name"])}</a> ({row["bytes"]} bytes)</li>'
            )
        links.append("</ul></html>")
        return web.Response(
            text="\n".join(links),
            content_type="text/html",
            headers={
                "Cache-Control": "no-store",
                "Content-Security-Policy": "default-src 'none'; base-uri 'none'; frame-ancestors 'none'",
                "X-Content-Type-Options": "nosniff",
            },
        )

    async def download(self, request):
        if self.reads.locked():
            raise web.HTTPServiceUnavailable(text="Repository is busy")
        async with self.reads:
            self.check()
            try:
                name = filename(request.match_info["name"])
            except ValueError:
                raise web.HTTPNotFound()
            root = (
                self.uploads
                if request.match_info["category"] == "uploads"
                else self.bundled
            )
            try:
                fd = os.open(root / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            except OSError:
                raise web.HTTPNotFound()
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode):
                    raise web.HTTPNotFound()
                size, start, end = info.st_size, 0, info.st_size
                partial = False
                try:
                    selected = request.http_range
                    if selected.start is not None or selected.stop is not None:
                        partial = True
                        start = (
                            max(0, size + selected.start)
                            if (selected.start or 0) < 0
                            else (selected.start or 0)
                        )
                        end = (
                            min(size, selected.stop)
                            if selected.stop is not None
                            else size
                        )
                        if start >= size or end <= start:
                            raise ValueError()
                except ValueError:
                    raise web.HTTPRequestRangeNotSatisfiable(
                        headers={"Content-Range": f"bytes */{size}"}
                    )
                headers = {
                    "Content-Length": str(end - start),
                    "Content-Type": "application/octet-stream",
                    "Content-Disposition": f'attachment; filename="{name}"',
                    "Accept-Ranges": "bytes",
                    "Cache-Control": "no-store",
                    "X-Content-Type-Options": "nosniff",
                }
                if partial:
                    headers["Content-Range"] = f"bytes {start}-{end - 1}/{size}"
                response = web.StreamResponse(
                    status=206 if partial else 200, headers=headers
                )
                await response.prepare(request)
                if request.method != "HEAD":
                    os.lseek(fd, start, os.SEEK_SET)
                    remaining = end - start
                    async with asyncio.timeout(180):
                        while remaining:
                            data = await asyncio.to_thread(
                                os.read, fd, min(65536, remaining)
                            )
                            if not data:
                                raise ConnectionError(
                                    "Shared file changed during download"
                                )
                            await response.write(data)
                            remaining -= len(data)
                await response.write_eof()
                return response
            finally:
                os.close(fd)

    async def upload(self, request):
        if self.imports.locked():
            raise web.HTTPServiceUnavailable(
                text="Another repository import is running"
            )
        async with self.imports:
            self.check()
            if shutil.disk_usage(self.folder).free <= RESERVE + 2 * MAX_UPLOAD:
                return web.json_response(
                    dict(message="Free some space before importing files"), status=507
                )
            staging = None
            try:
                reader = await request.multipart()
                async with asyncio.timeout(180):
                    field = await reader.next()
                    if field is None or field.name != "file":
                        raise ValueError("Choose one file to share")
                    name = filename(field.filename)
                    fd, staging = tempfile.mkstemp(
                        prefix=".repository-import-", dir=self.staging
                    )
                    os.close(fd)
                    await write_field_to_path(field, staging, MAX_UPLOAD)
                    if await reader.next() is not None:
                        raise ValueError("Choose one file at a time")
                self.check()
                destination = self.uploads / name
                if destination.is_symlink() or destination.is_dir():
                    raise ValueError("Invalid repository destination")
                os.replace(staging, destination)
                return web.json_response(dict(success=True))
            except PayloadTooLargeError:
                return web.json_response(
                    dict(message="Choose a file up to 256 MB"), status=413
                )
            except (ValueError, TimeoutError) as error:
                return web.json_response(
                    dict(message=str(error) or "Import did not finish"), status=400
                )
            except OSError:
                return web.json_response(
                    dict(message="Could not save the chosen file"), status=507
                )
            finally:
                if staging is not None:
                    with contextlib.suppress(FileNotFoundError):
                        os.unlink(staging)

    async def api(self, request):
        self.check()
        action = request.match_info.get("action")
        try:
            if action == "status":
                return web.json_response(self.status())
            if action == "list":
                return web.json_response(self.entries())
            if action == "stop":
                return web.json_response(await self.stop())
            host, port = await self.settings(request)
            result = (
                await self.restart(host, port)
                if action == "restart"
                else await self.start(host, port)
            )
            return web.json_response(result)
        except (ValueError, TypeError, TimeoutError):
            return web.json_response(
                dict(
                    ok=False,
                    error="invalid_host_or_port",
                    message="Choose a valid IP address and port",
                ),
                status=400,
            )
        except OSError:
            return web.json_response(
                dict(
                    ok=False,
                    error="bind_failed",
                    message="This address or port is unavailable",
                ),
                status=400,
            )

    async def delete(self, request):
        self.check()
        try:
            path = self.uploads / filename(request.match_info["name"])
            if path.is_symlink() or not path.is_file():
                raise web.HTTPNotFound()
            path.unlink()
            return web.json_response(dict(success=True))
        except ValueError:
            raise web.HTTPBadRequest(text="Choose an existing repository upload")

    def register(self, router):
        router.add_get(PREFIX + "/{action:status|list}", self.api)
        router.add_post(PREFIX + "/http/{action:start|stop|restart}", self.api)
        router.add_post(PREFIX + "/upload", self.upload)
        router.add_delete(PREFIX + "/upload/{name}", self.delete)
