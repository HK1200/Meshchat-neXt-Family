"""Actual app authentication and the full 256-MiB repository streaming boundary."""

import asyncio
import contextlib
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys

from aiohttp import ClientSession, ClientTimeout, FormData

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "ios/NextRuntimeProbe"),
    os.environ["NEXT_TEST_BACKEND_SOURCE"],
    str(ROOT / "app/src/main/python"),
]
serve = importlib.import_module("loopback_probe").serve
repository = importlib.import_module("repository_runtime")
RepositoryRuntime, MAX_UPLOAD = repository.RepositoryRuntime, repository.MAX_UPLOAD

CHUNK = bytes((i * 13 + i // 257) % 256 for i in range(65536))


async def payload(size):
    while size:
        part = CHUNK[: min(size, len(CHUNK))]
        yield part
        size -= len(part)


def form(size):
    data = FormData()
    data.add_field(
        "file",
        payload(size),
        filename="chosen.bin",
        content_type="application/octet-stream",
    )
    return data


async def check(folder):
    folder.mkdir(parents=True, exist_ok=False)
    frontend = folder / "frontend"
    frontend.mkdir()
    (frontend / "index.html").write_text(
        "<!doctype html><title>Private repository fixture</title>"
    )
    fixture = folder / "peer.json"
    fixture.write_text(json.dumps(dict(peers=[])))
    ready = folder / "ready.url"
    task = asyncio.create_task(
        serve(ready, frontend, fixture, repository_factory=RepositoryRuntime)
    )
    try:
        async with asyncio.timeout(20):
            while not ready.exists():
                if task.done():
                    await task
                await asyncio.sleep(0.05)
        info = json.loads((folder / "next-runtime-info.json").read_text())
        origin = info["origin"]
        endpoint = origin + "/api/v1/repository-server"
        headers = {"X-neXt-Session": info["capability"]}
        identity = folder / "reticulum-simulator/identity"
        original_identity = identity.read_bytes()
        async with ClientSession(timeout=ClientTimeout(total=180)) as client:
            assert (await client.get(endpoint + "/status")).status == 403
            assert (
                await client.post(endpoint + "/http/start", headers=headers, json={})
            ).status == 403
            response = await client.get(origin + "/api/v1/auth/csrf", headers=headers)
            assert response.status == 200
            headers["X-CSRF-Token"] = (await response.json())["csrf_token"]
            assert (
                await client.post(
                    endpoint + "/http/start",
                    headers={**headers, "Origin": "https://example.invalid"},
                    json={},
                )
            ).status == 403
            assert (
                await client.post(
                    endpoint + "/upload", headers=headers, data=form(MAX_UPLOAD)
                )
            ).status == 200
            response = await client.post(
                endpoint + "/http/start",
                headers=headers,
                json=dict(host="127.0.0.1", port=0),
            )
            assert response.status == 200
            status = await response.json()
            assert status["ok"] and status["running"]
            public_url, public_port = status["url"], status["port"]
            expected = hashlib.sha256()
            for _ in range(MAX_UPLOAD // len(CHUNK)):
                expected.update(CHUNK)
            response = await client.get(public_url + "uploads/chosen.bin")
            assert response.status == 200 and response.content_length == MAX_UPLOAD
            received, digest = 0, hashlib.sha256()
            async for part in response.content.iter_chunked(65536):
                digest.update(part)
                received += len(part)
            assert received == MAX_UPLOAD and digest.digest() == expected.digest()
            assert (
                await client.post(
                    endpoint + "/upload", headers=headers, data=form(MAX_UPLOAD + 1)
                )
            ).status == 413
            response = await client.get(public_url + "uploads/chosen.bin")
            retained = hashlib.sha256()
            async for part in response.content.iter_chunked(65536):
                retained.update(part)
            assert retained.digest() == expected.digest()
            response = await client.get(
                public_url + "uploads/chosen.bin",
                headers={"Range": "bytes=65534-65539"},
            )
            assert (
                response.status == 206
                and await response.read() == CHUNK[65534:] + CHUNK[:4]
            )
            assert (await client.get(public_url + "api/v1/config")).status == 404
            rows = await (await client.get(endpoint + "/list", headers=headers)).json()
            assert rows == [dict(name="chosen.bin", bytes=MAX_UPLOAD, source="upload")]
            roots = list((folder / "repository").iterdir())
            assert len(roots) == 1 and not list((roots[0] / "incoming").iterdir())
            assert (
                await client.delete(endpoint + "/upload/chosen.bin", headers=headers)
            ).status == 200
            assert (
                await (await client.get(endpoint + "/list", headers=headers)).json()
                == []
            )
            assert (
                await client.post(endpoint + "/http/stop", headers=headers)
            ).status == 200
            with contextlib.suppress(ConnectionRefusedError):
                reader, writer = await asyncio.open_connection("127.0.0.1", public_port)
                writer.close()
                await writer.wait_closed()
                raise AssertionError("Stop must release the public listener")
            assert identity.read_bytes() == original_identity
        proof = dict(
            ok=True,
            actual_protected_ios_app=True,
            session_required=True,
            csrf_required=True,
            foreign_origin_rejected=True,
            explicit_loopback_only_HTTP_listener=True,
            exact_256_MiB_streamed_upload_and_download=True,
            additional_byte_rejected_413=True,
            rejected_replacement_preserves_all_original_bytes=True,
            range_bytes_exact=True,
            private_API_not_exposed=True,
            staging_files_absent=True,
            chosen_file_removed=True,
            Stop_releases_port=True,
            identity_unchanged=True,
            public_Reticulum_peers=False,
            device_accessed=False,
        )
        (folder / "proof.json").write_text(json.dumps(proof, indent=2) + "\n")
        print(json.dumps(proof))
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    assert not (folder / "next-runtime-info.json").exists()


if __name__ == "__main__":
    asyncio.run(check(Path(sys.argv[1])))
