# SPDX-License-Identifier: 0BSD
"""Durable automatic-archive consent, rate limits and safe crawl paths."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "next_ios_crawl_store", ROOT / "ios/NextRuntimeProbe/nomad_crawler.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
CrawlStore = MODULE.CrawlStore
ADDRESS = "a1" * 16
NOW = 2_000_000.0


def test_fresh_install_cannot_claim_network_work_and_does_not_lose_bookmarks(tmp_path):
    store = CrawlStore(tmp_path / "crawler.sqlite3")
    try:
        store.queue(ADDRESS)
        assert store.snapshot() == dict(enabled=False, queued=1, nodes=1, opt_outs=0)
        assert store.candidates(NOW) == []
        assert not store.claim(
            dict(address=ADDRESS, path="/page/index.mu", depth=0), NOW
        )
    finally:
        store.close()
    assert (tmp_path / "crawler.sqlite3").stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("value", [0, 1, "false", "true", None, {}, []])
def test_only_explicit_boolean_can_enable_automatic_requests(tmp_path, value):
    store = CrawlStore(tmp_path / "crawler.sqlite3")
    try:
        with pytest.raises(ValueError):
            store.set_enabled(value)
        assert not store.enabled
    finally:
        store.close()


def test_consent_and_node_cooldown_survive_restart_and_toggling(tmp_path):
    path = tmp_path / "crawler.sqlite3"
    store = CrawlStore(path)
    store.set_enabled(True)
    store.queue(ADDRESS)
    task = store.candidates(NOW)[0]
    assert store.claim(task, NOW)
    store.queue(ADDRESS, "/page/child.mu", 1)
    store.set_enabled(False)
    store.close()
    store = CrawlStore(path)
    try:
        assert not store.enabled
        store.set_enabled(True)
        assert store.candidates(NOW + 86399) == []
        assert store.candidates(NOW + 86400) == [
            dict(address=ADDRESS, path="/page/child.mu", depth=1)
        ]
        assert store.candidates(NOW - 100000) == []
    finally:
        store.close()


def test_hourly_and_daily_caps_cannot_be_reset_by_restart(tmp_path):
    path = tmp_path / "crawler.sqlite3"
    store = CrawlStore(path)
    store.set_enabled(True)
    for index in range(40):
        store.queue(f"{index:032x}")
    for hour in range(5):
        now = NOW + hour * 3601
        for _ in range(6):
            assert store.claim(store.candidates(now)[0], now)
        assert store.candidates(now) == []
        store.close()
        store = CrawlStore(path)
        assert store.candidates(now) == []
    try:
        assert store.candidates(NOW + 6 * 3601) == []
        assert store.candidates(NOW + 86401)
    finally:
        store.close()


def test_no_crawl_preference_is_durable_and_never_requeues(tmp_path):
    path = tmp_path / "crawler.sqlite3"
    store = CrawlStore(path)
    store.set_enabled(True)
    store.queue(ADDRESS)
    store.queue(ADDRESS, "/page/child.mu", 1)
    store.opt_out(ADDRESS)
    store.close()
    store = CrawlStore(path)
    try:
        assert not store.queue(ADDRESS)
        assert store.candidates(NOW) == [] and store.snapshot()["opt_outs"] == 1
    finally:
        store.close()


@pytest.mark.parametrize(
    "address,path",
    [
        (True, "/page/index.mu"),
        ("bad", "/page/index.mu"),
        (ADDRESS, "/file/test"),
        (ADDRESS, "/page/../identity"),
        (ADDRESS, "/page//index.mu"),
        (ADDRESS, "/page/./index.mu"),
        (ADDRESS, "/page/index.mu?secret=yes"),
        (ADDRESS, "/page/index.mu`field=value"),
        (ADDRESS, "/page/%2e%2e/identity"),
        (ADDRESS, "/page/evil\\path"),
        (ADDRESS, "b2" * 16 + ":/page/index.mu"),
    ],
)
def test_crawl_graph_accepts_only_plain_same_node_static_paths(tmp_path, address, path):
    store = CrawlStore(tmp_path / "crawler.sqlite3")
    try:
        with pytest.raises(ValueError):
            store.queue(address, path)
        assert store.snapshot()["queued"] == 0 and store.snapshot()["nodes"] == 0
    finally:
        store.close()


def test_per_node_cap_counts_completed_and_pending_paths(tmp_path):
    store = CrawlStore(tmp_path / "crawler.sqlite3")
    store.set_enabled(True)
    try:
        for index in range(20):
            path = f"/page/{index}.mu"
            assert store.queue(ADDRESS, path)
            store.db.execute(
                "DELETE FROM tasks WHERE address=? AND path=?", (ADDRESS, path)
            )
            store.db.commit()
            store.indexed_page(ADDRESS, path, NOW)
        assert not store.queue(ADDRESS, "/page/new.mu")
        assert store.queue(ADDRESS, "/page/0.mu")
        assert store.recently_indexed(ADDRESS, "/page/0.mu", NOW + 29 * 86400)
        assert not store.recently_indexed(ADDRESS, "/page/0.mu", NOW + 30 * 86400)
    finally:
        store.close()


def test_global_queue_node_and_depth_caps_do_not_evict_optouts(tmp_path):
    store = CrawlStore(tmp_path / "crawler.sqlite3")
    store.MAX_NODES = 2
    store.MAX_TASKS = 2
    try:
        assert store.queue(ADDRESS)
        store.opt_out(ADDRESS)
        assert store.queue("b2" * 16)
        assert not store.queue("c3" * 16)
        assert not store.queue("b2" * 16, "/page/deep.mu", 3)
        assert not store.queue("b2" * 16, "/page/bool.mu", True)
        assert store.snapshot()["opt_outs"] == 1
    finally:
        store.close()
