"""Prove the desktop 64-MiB FileSync boundary in the real protected iOS server."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import resource
import sys

from aiohttp import ClientSession, ClientTimeout, FormData

ROOT = Path(__file__).resolve().parents[1]
BACKEND = Path(os.environ["NEXT_TEST_BACKEND_SOURCE"]).resolve()
sys.path[:0] = [str(ROOT / "ios/NextRuntimeProbe"), str(BACKEND), str(ROOT / "app/src/main/python")]
from loopback_probe import serve
from filesync_runtime import FileSyncRuntime

LIMIT = 64 * 1024 * 1024
CHUNK = bytes((index * 17 + index // 257) % 256 for index in range(65536))


def expected_hash():
    result = hashlib.sha256()
    for _ in range(LIMIT // len(CHUNK)):
        result.update(CHUNK)
    return result.hexdigest()


async def upload_body(size):
    while size:
        part = CHUNK[:min(len(CHUNK), size)]
        yield part
        size -= len(part)


def form(size):
    data = FormData()
    data.add_field("file", upload_body(size), filename="boundary.bin", content_type="application/octet-stream")
    return data


async def check(folder):
    folder.mkdir(parents=True, exist_ok=False)
    frontend = folder / "frontend"
    frontend.mkdir()
    (frontend / "index.html").write_text("<!doctype html><title>Private FileSync boundary fixture</title>")
    fixture = folder / "peers.json"
    fixture.write_text(json.dumps({"peers": []}))
    ready = folder / "ready.json"
    task = asyncio.create_task(serve(ready, frontend, fixture, filesync_factory=FileSyncRuntime))
    try:
        async with asyncio.timeout(20):
            while not ready.exists():
                if task.done():
                    await task
                await asyncio.sleep(.05)
        info = json.loads((folder / "next-runtime-info.json").read_text())
        origin = info["origin"]
        endpoint = origin + "/api/v1/filesync"
        headers = {"X-neXt-Session": info["capability"]}
        async with ClientSession(timeout=ClientTimeout(total=180)) as client:
            response = await client.get(origin + "/api/v1/auth/csrf", headers=headers)
            assert response.status == 200
            headers["X-CSRF-Token"] = (await response.json())["csrf_token"]
            peak_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            response = await client.post(endpoint + "/upload", headers=headers, data=form(LIMIT))
            assert response.status == 200, await response.text()
            digest = expected_hash()
            response = await client.get(endpoint + "/content", headers=headers, params={"path": "boundary.bin"})
            assert response.status == 200 and response.content_length == LIMIT
            actual = hashlib.sha256()
            received = 0
            async for part in response.content.iter_chunked(65536):
                actual.update(part)
                received += len(part)
            assert received == LIMIT and actual.hexdigest() == digest
            # A rejected replacement must leave the existing selected file intact.
            response = await client.post(endpoint + "/upload", headers=headers, data=form(LIMIT + 1))
            assert response.status == 413, await response.text()
            response = await client.get(endpoint + "/content", headers=headers, params={"path": "boundary.bin"})
            assert response.status == 200 and response.content_length == LIMIT
            after = hashlib.sha256()
            async for part in response.content.iter_chunked(65536):
                after.update(part)
            assert after.hexdigest() == digest
            assert not list(folder.rglob(".rns-xfer-upload-*.tmp"))
            response = await client.get(endpoint + "/content", headers={**headers, "Range": "bytes=4096-8191"}, params={"path": "boundary.bin"})
            assert response.status == 206 and await response.read() == CHUNK[4096:8192]
            peak_after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            peak_growth = (peak_after - peak_before) * (1 if sys.platform == "darwin" else 1024)
            # This is a process-wide high-water observation, not an iPad RAM
            # measurement or a guarantee about transient allocations.
            response = await client.delete(endpoint + "/entry", headers=headers, json={"path": "boundary.bin"})
            assert response.status == 200
            status = await (await client.get(endpoint + "/status", headers=headers)).json()
            assert status["running"] is False
        proof = dict(ok=True, actual_protected_server=True, exact_64_MiB_import_and_export=True,
                     extra_byte_rejected_413=True, rejected_replacement_preserves_existing_file=True,
                     native_download_range_bytes_exact=True, no_upload_sidecars_left=True,
                     host_process_high_water_growth_bytes=peak_growth, public_peers_enabled=False,
                     FileSync_started=False, physical_device_accessed=False)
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
    asyncio.run(check(Path(sys.argv[1]).resolve()))
