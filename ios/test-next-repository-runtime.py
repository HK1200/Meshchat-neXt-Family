"""Real private HTTP exchanges, lifecycle and file-confinement regression checks."""

import asyncio
import importlib
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from aiohttp import ClientSession, FormData, web
from aiohttp.test_utils import TestClient, TestServer

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "ios/NextRuntimeProbe"),
    os.environ["NEXT_TEST_BACKEND_SOURCE"],
]
module = importlib.import_module("repository_runtime")


def form(payload=b"chosen bytes", name="chosen.bin", extra=False):
    data = FormData()
    data.add_field(
        "file", payload, filename=name, content_type="application/octet-stream"
    )
    if extra:
        data.add_field("extra", "unwanted")
    return data


async def client(value, check):
    app = web.Application()
    value.register(app.router)
    async with TestClient(TestServer(app)) as api:
        try:
            return await check(api)
        finally:
            await value.close()


def test_explicit_start_roundtrip_ranges_stop_and_reopen_keep_private_identity(
    tmp_path,
):
    async def run():
        private = tmp_path / "identity"
        private.write_bytes(b"private identity must not be shared")
        value = module.RepositoryRuntime(tmp_path / "chosen-repository")

        async def check(api):
            assert not (await (await api.get(module.PREFIX + "/status")).json())[
                "http"
            ]["running"]
            response = await api.post(
                module.PREFIX + "/upload", data=form(bytes(range(256)) * 512)
            )
            assert response.status == 200, await response.text()
            assert await (await api.get(module.PREFIX + "/list")).json() == [
                dict(name="chosen.bin", bytes=131072, source="upload")
            ]
            response = await api.post(
                module.PREFIX + "/http/start", json=dict(host="127.0.0.1", port=0)
            )
            assert response.status == 200
            status = await response.json()
            assert status["ok"] and status["running"]
            url = status["url"]
            async with ClientSession() as public:
                response = await public.get(url)
                assert response.status == 200
                page = await response.text()
                assert "uploads/chosen.bin" in page and "private identity" not in page
                response = await public.get(url + "uploads/chosen.bin")
                assert await response.read() == bytes(range(256)) * 512
                for selected, expected in [
                    ("bytes=65534-65539", bytes([254, 255, 0, 1, 2, 3])),
                    ("bytes=-3", bytes([253, 254, 255])),
                ]:
                    response = await public.get(
                        url + "uploads/chosen.bin", headers={"Range": selected}
                    )
                    assert response.status == 206 and await response.read() == expected
                response = await public.get(
                    url + "uploads/chosen.bin", headers={"Range": "bytes=0-"}
                )
                assert response.status == 206 and len(await response.read()) == 131072
                response = await public.head(url + "uploads/chosen.bin")
                assert (
                    response.status == 200
                    and response.content_length == 131072
                    and await response.read() == b""
                )
                response = await public.get(
                    url + "uploads/chosen.bin", headers={"Range": "bytes=131072-"}
                )
                assert (
                    response.status == 416
                    and response.headers["Content-Range"] == "bytes */131072"
                )
                for path in [
                    "identity",
                    "../identity",
                    "uploads/%2e%2e%2fidentity",
                    "incoming/anything",
                    "api/v1/config",
                ]:
                    response = await public.get(url + path)
                    assert response.status == 404
                assert (
                    await public.post(url + "uploads/chosen.bin", data=b"replace")
                ).status == 405
            assert (await api.post(module.PREFIX + "/http/stop")).status == 200
            assert not value.status()["http"]["running"]
            with pytest.raises(OSError):
                await asyncio.open_connection("127.0.0.1", status["port"])
            assert private.read_bytes() == b"private identity must not be shared"

        await client(value, check)
        reopened = module.RepositoryRuntime(tmp_path / "chosen-repository")
        try:
            assert not reopened.status()["http"]["running"]
            assert (reopened.uploads / "chosen.bin").stat().st_size == 131072
        finally:
            await reopened.close()

    asyncio.run(run())


@pytest.mark.parametrize(
    "settings",
    [
        [],
        True,
        {"host": True},
        {"host": "192.168.0.2/path"},
        {"host": "239.0.0.1"},
        {"port": True},
        {"port": -1},
        {"port": 65536},
        {"port": "8787"},
        {"path": "../identity"},
    ],
)
def test_bad_settings_cannot_bind_or_publish_files(tmp_path, settings):
    async def run():
        value = module.RepositoryRuntime(tmp_path / "repository")

        async def check(api):
            response = await api.post(module.PREFIX + "/http/start", json=settings)
            assert response.status == 400 and value.runner is None

        await client(value, check)

    asyncio.run(run())


@pytest.mark.parametrize("where", ["", "uploads", "bundled", "incoming"])
def test_private_storage_symlinks_are_rejected_before_writing(tmp_path, where):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "private").write_bytes(b"unchanged")
    root = tmp_path / "repository"
    path = root / where if where else root
    path.parent.mkdir(exist_ok=True)
    path.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError):
        module.RepositoryRuntime(root)
    assert sorted(x.name for x in outside.iterdir()) == ["private"]


def test_symlink_fifo_and_path_traversal_are_never_public(tmp_path):
    async def run():
        value = module.RepositoryRuntime(tmp_path / "repository")
        private = tmp_path / "identity"
        private.write_bytes(b"secret")
        (value.uploads / "leak.bin").symlink_to(private)
        os.mkfifo(value.uploads / "blocked.pipe")
        await value.start("127.0.0.1", 0)
        try:
            async with ClientSession() as public:
                for name in ["leak.bin", "blocked.pipe"]:
                    async with asyncio.timeout(2):
                        response = await public.get(
                            value.status()["http"]["url"] + "uploads/" + name
                        )
                        assert response.status == 404
            assert value.entries() == []
        finally:
            await value.close()

    asyncio.run(run())


def test_interrupted_oversized_or_duplicate_upload_preserves_previous_file(tmp_path):
    async def run():
        value = module.RepositoryRuntime(tmp_path / "repository")

        async def check(api):
            assert (
                await api.post(module.PREFIX + "/upload", data=form(b"original"))
            ).status == 200
            with patch.object(module, "MAX_UPLOAD", 8):
                response = await api.post(
                    module.PREFIX + "/upload", data=form(b"123456789")
                )
                assert response.status == 413
            assert (
                await api.post(module.PREFIX + "/upload", data=form(b"new", extra=True))
            ).status == 400

            async def interrupted(field, path, maximum):
                Path(path).write_bytes(b"partial input")
                raise ConnectionResetError("fixture connection closed")

            with patch.object(module, "write_field_to_path", interrupted):
                assert (
                    await api.post(module.PREFIX + "/upload", data=form(b"new"))
                ).status == 507
            assert (value.uploads / "chosen.bin").read_bytes() == b"original"
            assert list(value.staging.iterdir()) == []
            with patch.object(
                module.shutil,
                "disk_usage",
                return_value=SimpleNamespace(free=module.RESERVE),
            ):
                assert (
                    await api.post(module.PREFIX + "/upload", data=form(b"new"))
                ).status == 507
            assert (value.uploads / "chosen.bin").read_bytes() == b"original"
            assert (
                await api.delete(module.PREFIX + "/upload/chosen.bin")
            ).status == 200
            assert not (value.uploads / "chosen.bin").exists()

        await client(value, check)

    asyncio.run(run())


def test_stop_releases_the_port_and_late_start_after_close_is_rejected(tmp_path):
    async def run():
        value = module.RepositoryRuntime(tmp_path / "repository")

        async def check(api):
            one = await value.start("127.0.0.1", 0)
            assert not (await value.start("127.0.0.1", 0))["ok"]
            response = await api.post(
                module.PREFIX + "/http/restart",
                json=dict(host="127.0.0.1", port=one["port"]),
            )
            assert response.status == 200 and (await response.json())["ok"]
            await value.close()
            assert (
                await api.post(module.PREFIX + "/http/start", json={})
            ).status == 503
            server = await asyncio.start_server(
                lambda *_: None, "127.0.0.1", one["port"]
            )
            server.close()
            await server.wait_closed()

        await client(value, check)

    asyncio.run(run())


def test_close_during_import_never_publishes_the_pending_replacement(tmp_path):
    async def run():
        value = module.RepositoryRuntime(tmp_path / "repository")
        (value.uploads / "chosen.bin").write_bytes(b"original")
        real_writer = module.write_field_to_path

        async def close_after_write(field, path, maximum):
            await real_writer(field, path, maximum)
            await value.close()

        async def check(api):
            with patch.object(module, "write_field_to_path", close_after_write):
                assert (
                    await api.post(module.PREFIX + "/upload", data=form(b"new"))
                ).status == 503
            assert (value.uploads / "chosen.bin").read_bytes() == b"original"
            assert list(value.staging.iterdir()) == []

        await client(value, check)

    asyncio.run(run())


def test_repeated_range_failures_and_head_reads_do_not_leak_descriptors(tmp_path):
    fd_dir = (
        Path("/proc/self/fd") if Path("/proc/self/fd").is_dir() else Path("/dev/fd")
    )
    assert fd_dir.is_dir(), "This host check requires actual descriptor inventory"

    async def run():
        before = len(list(fd_dir.iterdir()))
        value = module.RepositoryRuntime(tmp_path / "repository")
        (value.uploads / "chosen.bin").write_bytes(b"chosen")
        await value.start("127.0.0.1", 0)
        try:
            async with ClientSession() as public:
                url = value.status()["http"]["url"] + "uploads/chosen.bin"
                for _ in range(128):
                    async with public.get(
                        url, headers={"Range": "bytes=100-"}
                    ) as response:
                        assert response.status == 416
                        await response.read()
                    async with public.head(url) as response:
                        assert response.status == 200 and response.content_length == 6
                    async with public.get(url) as response:
                        assert await response.read() == b"chosen"
        finally:
            await value.close()
        await asyncio.sleep(0.05)
        assert len(list(fd_dir.iterdir())) <= before + 1

    asyncio.run(run())


def test_bundled_files_are_hash_verified_read_only_and_unknown_files_are_not_shared(
    tmp_path,
):
    async def run():
        import hashlib

        source = tmp_path / "packaged"
        source.mkdir()
        data = b"an already bundled package fixture"
        name = "fixture-1.0-py3-none-any.whl"
        (source / name).write_bytes(data)
        (source / "not-for-sharing.txt").write_bytes(b"private fixture sentinel")
        with patch.object(
            module, "BUNDLED_PACKAGES", {name: hashlib.sha256(data).hexdigest()}
        ):
            value = module.RepositoryRuntime(
                tmp_path / "repository", bundled_source=source
            )

            async def check(api):
                assert value.entries() == [
                    dict(name=name, bytes=len(data), source="bundled")
                ]
                assert (
                    await api.delete(module.PREFIX + "/upload/" + name)
                ).status == 404
                await value.start("127.0.0.1", 0)
                async with ClientSession() as public:
                    url = value.status()["http"]["url"]
                    response = await public.get(url + "bundled/" + name)
                    assert response.status == 200 and await response.read() == data
                    assert (
                        await public.get(url + "bundled/not-for-sharing.txt")
                    ).status == 404
                    (source / name).write_bytes(b"changed after verification")
                    assert (await public.get(url + "bundled/" + name)).status == 404
                assert (
                    source / "not-for-sharing.txt"
                ).read_bytes() == b"private fixture sentinel"

            await client(value, check)

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["missing", "changed", "symlink"])
def test_unavailable_bundled_catalog_cannot_break_uploads_or_expose_an_unverified_file(
    tmp_path, kind
):
    async def run():
        import hashlib

        source = tmp_path / "packaged"
        source.mkdir()
        name = "fixture-1.0-py3-none-any.whl"
        if kind == "changed":
            (source / name).write_bytes(b"wrong")
        elif kind == "symlink":
            outside = tmp_path / "private"
            outside.write_bytes(b"expected")
            (source / name).symlink_to(outside)
        with patch.object(
            module, "BUNDLED_PACKAGES", {name: hashlib.sha256(b"expected").hexdigest()}
        ):
            value = module.RepositoryRuntime(
                tmp_path / "repository", bundled_source=source
            )

            async def check(api):
                assert value.bundled_error and value.entries() == []
                assert (
                    await api.post(module.PREFIX + "/upload", data=form(b"chosen"))
                ).status == 200
                await value.start("127.0.0.1", 0)
                async with ClientSession() as public:
                    url = value.status()["http"]["url"]
                    assert (await public.get(url + "bundled/" + name)).status == 404
                    assert (
                        await (await public.get(url + "uploads/chosen.bin")).read()
                        == b"chosen"
                    )

            await client(value, check)

    asyncio.run(run())
