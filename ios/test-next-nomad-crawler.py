# SPDX-License-Identifier: 0BSD
"""Automatic indexing never overrides consent, blocking or interactive browsing."""

import asyncio
import hashlib
import os
from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent / "NextRuntimeProbe"))
from nomad_runtime import NomadRuntime
from nomad_crawler import CrawlStore, communication_busy

ADDRESS = "a1" * 16
EXTERNAL = "b2" * 16


def fixture(path, denied):
    runtime = NomadRuntime(
        path,
        SimpleNamespace(source=SimpleNamespace(identity=None), reticulum=None),
        lambda a: a in denied,
        lambda _: None,
        {},
    )
    runtime.discovery.page = lambda query: (
        [dict(destination_hash=ADDRESS)]
        if query.get("destination_hash", ADDRESS) == ADDRESS
        else []
    )
    return runtime


def test_anonymous_request_and_size_limit_override_bookmark_identification(tmp_path):
    async def check():
        runtime = fixture(tmp_path, set())
        crawler = runtime.crawler
        captured = {}

        class Page:
            def __init__(
                self, address, path, data, success, failure, progress, **kwargs
            ):
                captured.update(kwargs)
                self.success = success
                self.cancelled = False

            async def download(self, **kwargs):
                self.success("Private indexed page")

            def cancel(self):
                self.cancelled = True

        try:
            runtime.store.save_favourite(
                ADDRESS, "Explicit identification for ordinary visits", identify=True
            )
            runtime.page_downloader_type = Page
            crawler.store.set_enabled(True)
            task = dict(address=ADDRESS, path="/page/index.mu", depth=0)
            content = await crawler.download(task)
            assert crawler.save_page(task, content)
            assert (
                captured["private"] is True
                and captured["identify_on_connect"] is False
                and captured["local_identity"] is None
            )
            assert captured["max_bytes"] == 65536
            assert runtime.store.should_identify_on_connect(ADDRESS)
            assert (
                runtime.store.get_archived_page_by_id(
                    runtime.store.archives()[0]["id"]
                )["content"]
                == content
            )
        finally:
            await runtime.close()

    asyncio.run(check())


def test_no_crawl_signal_prevents_archiving_and_remains_after_restart(tmp_path):
    async def check():
        runtime = fixture(tmp_path, set())
        crawler = runtime.crawler
        try:
            crawler.store.set_enabled(True)
            crawler.store.queue(ADDRESS)
            task = dict(address=ADDRESS, path="/page/index.mu", depth=0)
            assert not crawler.save_page(
                task, "# nocrawl\nKeep this off automatic indexes"
            )
            assert (
                runtime.store.archives() == [] and crawler.snapshot()["opt_outs"] == 1
            )
        finally:
            await runtime.close()
        from nomad_crawler import CrawlStore

        store = CrawlStore(tmp_path / "nomad-crawler.sqlite3")
        try:
            assert not store.queue(ADDRESS) and store.snapshot()["opt_outs"] == 1
        finally:
            store.close()

    asyncio.run(check())


def test_disable_and_block_fence_late_page_results_without_deleting_saved_pages(
    tmp_path,
):
    async def check():
        blocked = set()
        runtime = fixture(tmp_path, blocked)
        crawler = runtime.crawler
        try:
            crawler.store.set_enabled(True)
            original = runtime.store.archive_page(
                EXTERNAL, "/page/index.mu", "Keep manual page"
            )
            task = dict(address=ADDRESS, path="/page/index.mu", depth=0)
            crawler.store.set_enabled(False)
            assert not crawler.save_page(task, "Late after turning off")
            crawler.store.set_enabled(True)
            blocked.add(ADDRESS)
            assert not crawler.save_page(task, "Late after blocking")
            assert len(runtime.store.archives()) == 1
            assert (
                runtime.store.get_archived_page_by_id(original["id"])["content"]
                == "Keep manual page"
            )
        finally:
            await runtime.close()

    asyncio.run(check())


def test_external_links_parameters_files_and_parent_paths_never_enter_the_graph(
    tmp_path,
):
    async def check():
        runtime = fixture(tmp_path, set())
        crawler = runtime.crawler
        try:
            crawler.store.set_enabled(True)
            content = "\n".join(
                [
                    "[safe](/page/safe.mu)",
                    f"[remote]({EXTERNAL}:/page/private.mu)",
                    "[bad](/page/../identity)",
                    "[file](/file/data.bin)",
                    "[command](/page/form.mu`secret=value)",
                ]
            )
            assert crawler.save_page(
                dict(address=ADDRESS, path="/page/index.mu", depth=0), content
            )
            tasks = crawler.store.candidates(2_000_000_000)
            assert {t["path"] for t in tasks} == {"/page/safe.mu", "/page/form.mu"}
            assert all(t["address"] == ADDRESS and t["depth"] == 1 for t in tasks)
            # The static form page may be indexed, but its parameters are never
            # sent. Explicit form submission remains an interactive operation.
        finally:
            await runtime.close()

    asyncio.run(check())


def test_crawl_link_rejects_unknown_slow_nonfinite_or_out_of_range_routes(
    tmp_path, monkeypatch
):
    async def check():
        import RNS

        runtime = fixture(tmp_path, set())
        crawler = runtime.crawler
        try:
            crawler.store.set_enabled(True)
            monkeypatch.setattr(RNS.Transport, "has_path", staticmethod(lambda _: True))
            monkeypatch.setattr(RNS.Transport, "hops_to", staticmethod(lambda _: 2))
            assert crawler.permits_link(ADDRESS, SimpleNamespace(rtt=0.01))
            for value in [None, True, float("nan"), float("inf"), -1, 2.51, 30]:
                assert not crawler.permits_link(ADDRESS, SimpleNamespace(rtt=value))
            monkeypatch.setattr(RNS.Transport, "hops_to", staticmethod(lambda _: 5))
            assert not crawler.permits_link(ADDRESS, SimpleNamespace(rtt=0.01))
            monkeypatch.setattr(
                RNS.Transport, "has_path", staticmethod(lambda _: False)
            )

            def forbidden(*_):
                raise AssertionError("Passive crawl must not request an unknown route")

            monkeypatch.setattr(RNS.Transport, "request_path", staticmethod(forbidden))
            assert not crawler.path_ready(ADDRESS)
        finally:
            await runtime.close()

    asyncio.run(check())


def test_stop_cancels_only_the_crawler_and_late_callback_cannot_save(tmp_path):
    async def check():
        runtime = fixture(tmp_path, set())
        crawler = runtime.crawler
        ready = asyncio.Event()
        instances = []

        class Page:
            def __init__(
                self, address, path, data, success, failure, progress, **kwargs
            ):
                self.success = success
                self.failure = failure
                self.cancelled = False
                instances.append(self)

            async def download(self, **kwargs):
                ready.set()

            def cancel(self):
                self.cancelled = True
                self.failure("cancelled")

        try:
            runtime.page_downloader_type = Page
            crawler.path_ready = lambda _: True
            await crawler.configure(True)
            await asyncio.wait_for(ready.wait(), 2)
            assert crawler.snapshot()["active"]
            await crawler.configure(False)
            instances[0].success("Late content")
            await asyncio.sleep(0)
            assert instances[0].cancelled and crawler.task is None
            assert (
                not crawler.snapshot()["enabled"] and not crawler.snapshot()["active"]
            )
            assert runtime.store.archives() == []
        finally:
            await runtime.close()

    asyncio.run(check())


def test_parallel_off_then_on_waits_for_old_request_cleanup(tmp_path):
    async def check():
        runtime = fixture(tmp_path, set())
        crawler = runtime.crawler
        try:
            await asyncio.gather(crawler.configure(False), crawler.configure(True))
            assert (
                crawler.store.enabled
                and crawler.task is not None
                and not crawler.task.done()
            )
            await crawler.configure(False)
            assert not crawler.store.enabled and crawler.task is None
            await crawler.close()
            try:
                await crawler.configure(True)
            except RuntimeError:
                pass
            else:
                raise AssertionError("A closed runtime cannot restart indexing")
        finally:
            await runtime.close()

    asyncio.run(check())


def test_automatic_indexing_cannot_evict_manual_pages_or_versions(tmp_path):
    async def check():
        runtime = fixture(tmp_path, set())
        crawler = runtime.crawler
        try:
            crawler.store.set_enabled(True)
            runtime.store.max_archives = 1
            original = runtime.store.archive_page(
                EXTERNAL, "/page/keep.mu", "Manual archive"
            )
            before = runtime.store.archives()
            assert not crawler.save_page(
                dict(address=ADDRESS, path="/page/index.mu", depth=0), "Automatic page"
            )
            assert runtime.store.archives() == before
            assert (
                runtime.store.get_archived_page_by_id(original["id"])["content"]
                == "Manual archive"
            )
            assert not runtime.store.automatic_archive_has_space(
                ADDRESS, "/page/index.mu"
            )
            runtime.store.max_archives = 128
            runtime.store.max_versions = 1
            runtime.store.archive_page(ADDRESS, "/page/index.mu", "Manual version")
            before = runtime.store.archives()
            assert not crawler.save_page(
                dict(address=ADDRESS, path="/page/index.mu", depth=0),
                "New automatic version",
            )
            assert runtime.store.archives() == before
        finally:
            await runtime.close()

    asyncio.run(check())


def runtime(folder):
    return NomadRuntime(
        folder,
        SimpleNamespace(source=SimpleNamespace(identity=None), reticulum=None),
        lambda _: False,
        lambda _: None,
        {},
    )


def test_corrupt_optional_store_preserves_bytes_and_manual_browser(tmp_path):
    async def check():
        path = tmp_path / "nomad-crawler.sqlite3"
        path.write_bytes(b"Not an SQLite database: preserve this recovery input")
        original = hashlib.sha256(path.read_bytes()).hexdigest()
        app = runtime(tmp_path)
        try:
            assert app.crawler.snapshot()["available"] is False
            assert app.crawler.snapshot()["enabled"] is False
            saved = app.archive_page(
                ADDRESS, "/page/index.mu", "Manual browser still works", is_manual=True
            )
            assert saved["content"] == "Manual browser still works"
            try:
                await app.crawler.configure(True)
            except RuntimeError:
                pass
            else:
                raise AssertionError("Do not reset corrupt consent silently")
        finally:
            await app.close()
        assert hashlib.sha256(path.read_bytes()).hexdigest() == original

    asyncio.run(check())


def test_unknown_consent_is_not_interpreted_as_enabled_or_reset(tmp_path):
    async def check():
        path = tmp_path / "nomad-crawler.sqlite3"
        store = CrawlStore(path)
        store.db.execute("PRAGMA ignore_check_constraints=ON")
        store.db.execute("UPDATE settings SET enabled=7")
        store.db.commit()
        store.close()
        original = hashlib.sha256(path.read_bytes()).hexdigest()
        app = runtime(tmp_path)
        try:
            assert app.crawler.snapshot()["available"] is False
        finally:
            await app.close()
        assert hashlib.sha256(path.read_bytes()).hexdigest() == original

    asyncio.run(check())


def test_every_primary_communication_busy_state_blocks_automatic_pages():
    probe = SimpleNamespace(
        router=SimpleNamespace(pending_outbound=[], pending_inbound=[])
    )
    voice = SimpleNamespace(call=None, ending=None)
    sip = SimpleNamespace(service=SimpleNamespace(call_state="idle"))
    files = SimpleNamespace(
        handler=SimpleNamespace(active_transfers={}), reservations={}
    )
    assert not communication_busy(probe, voice, sip, files)
    for owner, field, value in [
        (probe.router, "pending_outbound", [1]),
        (probe.router, "pending_inbound", [1]),
        (voice, "call", object()),
        (voice, "ending", object()),
        (sip.service, "call_state", "ringing"),
        (files.handler, "active_transfers", {"test": 1}),
        (files, "reservations", {"test": 1}),
    ]:
        original = getattr(owner, field)
        setattr(owner, field, value)
        assert communication_busy(probe, voice, sip, files)
        setattr(owner, field, original)
    assert not communication_busy(probe, voice, sip, files)


def test_pending_private_message_prevents_a_crawler_download(tmp_path):
    async def check():
        app = runtime(tmp_path)
        crawler = app.crawler
        app.discovery.page = lambda q: [{"destination_hash": ADDRESS}]
        crawler.should_yield = lambda: True
        try:
            await crawler.configure(True)
            await asyncio.sleep(0.05)
            assert not crawler.snapshot()["active"]
            assert (
                crawler.store.db.execute("SELECT count(*) FROM requests").fetchone()[0]
                == 0
            )
        finally:
            await app.close()

    asyncio.run(check())


def test_many_failed_optional_opens_do_not_leak_descriptors(tmp_path):
    async def check():
        before = len(os.listdir("/proc/self/fd"))
        for i in range(20):
            folder = tmp_path / str(i)
            folder.mkdir()
            (folder / "nomad-crawler.sqlite3").write_bytes(b"corrupt optional state")
            app = runtime(folder)
            assert not app.crawler.snapshot()["available"]
            await app.close()
        assert len(os.listdir("/proc/self/fd")) <= before + 2

    asyncio.run(check())
