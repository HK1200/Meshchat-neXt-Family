# SPDX-License-Identifier: 0BSD
"""Opt-in offline indexing through private, bounded standard Nomad requests.

Never identifies, intentionally discovers unknown nodes, follows another node,
or executes a page. Persist cooldowns and opt-outs across restarts. Interactive browsing wins.
"""

import asyncio
import contextlib
import math
import re
import sqlite3
import threading
import time
from types import SimpleNamespace


class CrawlStore:
    MAX_NODES = 256
    MAX_TASKS = 512
    MAX_PAGES_PER_NODE = 20
    MAX_DEPTH = 2
    NODE_INTERVAL = 86400
    HOURLY_REQUESTS = 6
    DAILY_REQUESTS = 30

    def __init__(self, path):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        expected = {
            "settings": {"id", "enabled"},
            "nodes": {"address", "last_request", "opted_out"},
            "tasks": {"address", "path", "depth"},
            "requests": {"at"},
            "indexed": {"address", "path", "saved_at"},
        }
        try:
            self.db.execute("PRAGMA trusted_schema=OFF")
            if path.stat().st_size:
                for table, columns in expected.items():
                    actual = {
                        row[1]
                        for row in self.db.execute("PRAGMA table_info(" + table + ")")
                    }
                    if actual != columns:
                        raise ValueError("Offline indexing settings need recovery")
                self.enabled
            self.db.row_factory = sqlite3.Row
            with self.db:
                self.db.executescript("""
                    CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL CHECK(enabled IN (0,1)));
                    INSERT OR IGNORE INTO settings VALUES (1,0);
                    CREATE TABLE IF NOT EXISTS nodes (address TEXT PRIMARY KEY, last_request REAL NOT NULL DEFAULT 0, opted_out INTEGER NOT NULL DEFAULT 0);
                    CREATE TABLE IF NOT EXISTS tasks (address TEXT NOT NULL, path TEXT NOT NULL, depth INTEGER NOT NULL, PRIMARY KEY(address,path));
                    CREATE TABLE IF NOT EXISTS requests (at REAL NOT NULL);
                    CREATE TABLE IF NOT EXISTS indexed (address TEXT NOT NULL, path TEXT NOT NULL, saved_at REAL NOT NULL, PRIMARY KEY(address,path));
                """)
            path.chmod(0o600)
            self.enabled
        except BaseException:
            self.db.close()
            raise

    @property
    def enabled(self):
        with self.lock:
            row = self.db.execute("SELECT enabled FROM settings WHERE id=1").fetchone()
            if row is None or type(row[0]) is not int or row[0] not in (0, 1):
                raise ValueError("Invalid offline indexing consent")
            return row[0] == 1

    def set_enabled(self, enabled):
        if type(enabled) is not bool:
            raise ValueError("Choose whether to save discovered pages")
        with self.lock, self.db:
            self.db.execute("UPDATE settings SET enabled=? WHERE id=1", (int(enabled),))

    @staticmethod
    def target(address, path):
        if not isinstance(address, str) or not re.fullmatch("[a-f0-9]{32}", address):
            raise ValueError("Invalid node address")
        if (
            not isinstance(path, str)
            or len(path) > 512
            or not re.fullmatch(r"/page/[A-Za-z0-9_./+\-]+", path)
            or any(p in ("", "..", ".") for p in path.split("/")[2:])
        ):
            raise ValueError("Use a static same-node page path")
        return address, path

    def queue(self, address, path="/page/index.mu", depth=0):
        address, path = self.target(address, path)
        if type(depth) is not int or not 0 <= depth <= self.MAX_DEPTH:
            return False
        with self.lock, self.db:
            row = self.db.execute(
                "SELECT opted_out FROM nodes WHERE address=?", (address,)
            ).fetchone()
            if row is None:
                if (
                    self.db.execute("SELECT count(*) FROM nodes").fetchone()[0]
                    >= self.MAX_NODES
                ):
                    return False
                self.db.execute("INSERT INTO nodes(address) VALUES (?)", (address,))
            elif row[0]:
                return False
            if (
                self.db.execute("SELECT count(*) FROM tasks").fetchone()[0]
                >= self.MAX_TASKS
            ):
                return False
            known = self.db.execute(
                "SELECT path FROM tasks WHERE address=? UNION SELECT path FROM indexed WHERE address=?",
                (address, address),
            ).fetchall()
            if (
                path not in {r[0] for r in known}
                and len(known) >= self.MAX_PAGES_PER_NODE
            ):
                return False
            self.db.execute(
                "INSERT OR IGNORE INTO tasks VALUES (?,?,?)", (address, path, depth)
            )
        return True

    def candidates(self, now):
        with self.lock:
            if not self.enabled:
                return []
            counts = self.db.execute(
                "SELECT count(*),COALESCE(sum(at>?),0) FROM requests WHERE at>?",
                (now - 3600, now - 86400),
            ).fetchone()
            if counts[0] >= self.DAILY_REQUESTS or counts[1] >= self.HOURLY_REQUESTS:
                return []
            return [
                dict(r)
                for r in self.db.execute(
                    """SELECT t.address,t.path,t.depth FROM tasks t JOIN nodes n ON n.address=t.address
                WHERE n.opted_out=0 AND n.last_request<=? ORDER BY t.depth,t.rowid LIMIT ?""",
                    (now - self.NODE_INTERVAL, self.MAX_TASKS),
                )
            ]

    def claim(self, task, now):
        with self.lock, self.db:
            if task not in self.candidates(now):
                return False
            self.db.execute(
                "UPDATE nodes SET last_request=? WHERE address=?",
                (now, task["address"]),
            )
            self.db.execute(
                "DELETE FROM tasks WHERE address=? AND path=?",
                (task["address"], task["path"]),
            )
            self.db.execute("DELETE FROM requests WHERE at<?", (now - 86400,))
            self.db.execute("INSERT INTO requests VALUES (?)", (now,))
        return True

    def indexed_page(self, address, path, now):
        with self.lock, self.db:
            self.db.execute(
                "INSERT INTO indexed VALUES (?,?,?) ON CONFLICT(address,path) DO UPDATE SET saved_at=excluded.saved_at",
                (address, path, now),
            )

    def recently_indexed(self, address, path, now):
        with self.lock:
            row = self.db.execute(
                "SELECT saved_at FROM indexed WHERE address=? AND path=?",
                (address, path),
            ).fetchone()
            return bool(row and now - row[0] < 30 * 86400)

    def opt_out(self, address):
        with self.lock, self.db:
            self.db.execute("UPDATE nodes SET opted_out=1 WHERE address=?", (address,))
            self.db.execute("DELETE FROM tasks WHERE address=?", (address,))

    def snapshot(self):
        with self.lock:
            return dict(
                enabled=self.enabled,
                queued=self.db.execute("SELECT count(*) FROM tasks").fetchone()[0],
                nodes=self.db.execute("SELECT count(*) FROM nodes").fetchone()[0],
                opt_outs=self.db.execute(
                    "SELECT count(*) FROM nodes WHERE opted_out=1"
                ).fetchone()[0],
            )

    def close(self):
        self.db.close()


class NomadCrawler:
    MAX_PAGE_BYTES = 65536
    MAX_HOPS = 4
    MAX_RTT_SECONDS = 2.5
    TIMEOUT_SECONDS = 45

    def __init__(self, runtime, path):
        self.runtime = runtime
        self.store = CrawlStore(path)
        self.loop = asyncio.get_running_loop()
        self.wake = asyncio.Event()
        self.control_lock = asyncio.Lock()
        self.closed = False
        self.task = None
        self.downloader = None
        self.client = None
        self.active_address = None
        self.last_result = ""
        self.should_yield = lambda: False
        if self.store.enabled:
            self._start()

    def _start(self):
        if self.closed or self.task is not None:
            return
        self.task = self.loop.create_task(self.run())
        self.wake.set()

    def accepts(self, address):
        if self.closed or self.runtime.closed or self.runtime.denied(address):
            return False
        if self.runtime.discovery.own_address == address:
            return False
        if self.runtime._local_node(bytes.fromhex(address)) is not None:
            return False
        return bool(
            self.runtime.discovery.page(
                {"aspect": "nomadnetwork.node", "destination_hash": address}
            )
        )

    def announced(self, address):
        if self.closed or not self.store.enabled or not self.accepts(address):
            return
        if not self.store.recently_indexed(address, "/page/index.mu", time.time()):
            self.store.queue(address)
        self.wake.set()

    def path_ready(self, address):
        if (
            self.closed
            or self.runtime.closed
            or not self.store.enabled
            or self.should_yield()
            or not self.accepts(address)
        ):
            return False
        import RNS

        try:
            destination = bytes.fromhex(address)
            if not RNS.Transport.has_path(
                destination
            ) or RNS.Transport.path_is_unresponsive(destination):
                return False
            hops = RNS.Transport.hops_to(destination)
            return type(hops) is int and 0 <= hops <= self.MAX_HOPS
        except (ValueError, TypeError, RuntimeError):
            return False

    def permits_link(self, address, link):
        # Reticulum's Link.rtt is seconds. Unknown/NaN/slow links do not cause
        # an automatic request; ordinary user-initiated browsing is unchanged.
        rtt = getattr(link, "rtt", None)
        return (
            self.path_ready(address)
            and isinstance(rtt, (int, float))
            and not isinstance(rtt, bool)
            and math.isfinite(rtt)
            and 0 <= rtt <= self.MAX_RTT_SECONDS
        )

    def pause(self):
        if self.client is not None:
            self.client.active = False
        if self.downloader is not None:
            # An optional indexing error must never prevent a private call or send.
            with contextlib.suppress(Exception):
                self.downloader.cancel()

    def yield_if_urgent(self):
        if self.should_yield():
            self.pause()

    def cancel_blocked(self):
        if self.active_address and not self.accepts(self.active_address):
            self.pause()

    async def configure(self, enabled):
        async with self.control_lock:
            if self.closed or self.runtime.closed:
                raise RuntimeError("Reopen neXt to manage offline pages")
            return await self._configure(enabled)

    async def _configure(self, enabled):
        self.store.set_enabled(enabled)
        if enabled:
            for offset in range(0, self.runtime.discovery.capacity, 100):
                for row in self.runtime.discovered(
                    {"aspect": "nomadnetwork.node", "limit": 100, "offset": offset}
                ):
                    self.announced(row["destination_hash"])
            self._start()
        else:
            self.pause()
            if self.task is not None:
                task, self.task = self.task, None
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        return self.snapshot()

    def snapshot(self):
        return dict(
            **self.store.snapshot(),
            available=True,
            active=self.downloader is not None,
            last_result=self.last_result,
            max_page_bytes=self.MAX_PAGE_BYTES,
            max_hops=self.MAX_HOPS,
            max_requests_per_node_per_day=1,
            max_requests_per_hour=self.store.HOURLY_REQUESTS,
        )

    async def download(self, task):
        completed = self.loop.create_future()
        client = SimpleNamespace(active=True, automatic_crawl=True)

        def finish(value):
            def deliver():
                if not completed.done():
                    completed.set_result(value)

            with contextlib.suppress(RuntimeError):
                self.loop.call_soon_threadsafe(deliver)

        downloader = self.runtime.page_downloader_type(
            bytes.fromhex(task["address"]),
            task["path"],
            None,
            lambda page: finish(page),
            lambda _: finish(None),
            lambda _: None,
            timeout=self.TIMEOUT_SECONDS,
            reticulum=self.runtime.reticulum,
            private=True,
            identify_on_connect=False,
            local_identity=None,
            max_bytes=self.MAX_PAGE_BYTES,
        )
        downloader._meshchatnext_client = client
        self.downloader, self.client, self.active_address = (
            downloader,
            client,
            task["address"],
        )
        try:
            async with asyncio.timeout(self.TIMEOUT_SECONDS):
                await downloader.download(
                    path_lookup_timeout=5, link_establishment_timeout=10
                )
                return await completed
        except TimeoutError:
            return None
        finally:
            client.active = False
            downloader.cancel()
            self.downloader = self.client = self.active_address = None

    def save_page(self, task, content):
        from meshchatnext.src.backend.crawler_manager import (
            content_signals_nocrawl,
            extract_same_node_page_links,
        )

        if (
            not isinstance(content, str)
            or not content
            or len(content.encode("utf-8")) > self.MAX_PAGE_BYTES
        ):
            return False
        with self.runtime.policy_lock:
            if (
                self.closed
                or self.runtime.closed
                or not self.store.enabled
                or not self.accepts(task["address"])
            ):
                return False
            if content_signals_nocrawl(content):
                self.store.opt_out(task["address"])
                self.last_result = "Node requests no automatic archiving"
                return False
            saved = self.runtime.store.archive_page(
                task["address"], task["path"], content, preserve_existing=True
            )
            if saved is None:
                self.last_result = "Automatic archiving paused: Archives are full"
                return False
            self.store.indexed_page(task["address"], task["path"], time.time())
            # Remove external-node destinations before the released same-node
            # parser sees their /page/ suffix. Never submit forms or file links.
            local = re.sub(
                r'([a-fA-F0-9]{32}):(/page/[^\s`<>"\)]+)',
                lambda m: m[2] if m[1].lower() == task["address"] else "",
                content,
            )
            if task["depth"] < self.store.MAX_DEPTH:
                for path in extract_same_node_page_links(
                    local, max_links=self.store.MAX_PAGES_PER_NODE
                ):
                    try:
                        if not self.store.recently_indexed(
                            task["address"], path, time.time()
                        ):
                            self.store.queue(task["address"], path, task["depth"] + 1)
                    except ValueError:
                        continue
            self.last_result = "Page saved for offline reading"
            return True

    async def run(self):
        while not self.closed:
            try:
                self.wake.clear()
                if (
                    self.store.enabled
                    and not self.runtime.download_slots
                    and not self.should_yield()
                ):
                    now = time.time()
                    for task in self.store.candidates(now):
                        if not self.path_ready(task["address"]):
                            continue
                        if not self.runtime.store.automatic_archive_has_space(
                            task["address"], task["path"]
                        ):
                            self.last_result = (
                                "Automatic archiving paused: Archives are full"
                            )
                            continue
                        if not self.store.claim(task, now):
                            break
                        self.last_result = ""
                        content = await self.download(task)
                        if not self.save_page(task, content):
                            if not self.last_result:
                                self.last_result = "Page unavailable; automatic requests remain limited"
                        break
                async with asyncio.timeout(30):
                    await self.wake.wait()
            except TimeoutError:
                pass
            except asyncio.CancelledError:
                raise
            except (OSError, sqlite3.Error, ValueError, RuntimeError):
                self.last_result = "Offline archiving paused; retrying later"
                await asyncio.sleep(30)

    async def close(self):
        async with self.control_lock:
            if self.closed:
                return
            self.closed = True
            self.pause()
            if self.task is not None:
                task, self.task = self.task, None
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
            self.store.close()


def communication_busy(probe, voice=None, sip=None, files=None):
    """Read passive service flags; never poll native permissions or credentials."""
    router = getattr(probe, "router", None)
    service = getattr(sip, "service", None)
    handler = getattr(files, "handler", None)
    return bool(
        getattr(router, "pending_outbound", None)
        or getattr(router, "pending_inbound", None)
        or (voice and (getattr(voice, "call", None) or getattr(voice, "ending", None)))
        or (service and getattr(service, "call_state", "idle") != "idle")
        or getattr(handler, "active_transfers", None)
        or getattr(files, "reservations", None)
    )


class UnavailableNomadCrawler:
    """Keep messaging and manual browsing available if this optional store fails."""

    def snapshot(self):
        return dict(
            available=False,
            enabled=False,
            active=False,
            queued=0,
            nodes=0,
            opt_outs=0,
            last_result="Automatic archiving is unavailable. Existing pages and browsing still work.",
        )

    def announced(self, address):
        pass

    def pause(self):
        pass

    def cancel_blocked(self):
        pass

    def yield_if_urgent(self):
        pass

    async def configure(self, enabled):
        raise RuntimeError("Offline archiving settings need recovery")

    async def close(self):
        pass
