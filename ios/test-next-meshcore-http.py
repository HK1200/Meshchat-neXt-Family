"""Actual bounded aiohttp selection requests against the checksum-pinned backend.

Only the radio transport is replaced: no Bluetooth, RF, public network or
owner profile is accessed. The HTTP handler, request stream, fleet and saved
selection are real, including error responses when a private fixture is offline.
"""
import asyncio
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

ROOT = Path(__file__).resolve().parents[1]
BACKEND = Path(os.environ['NEXT_TEST_BACKEND_SOURCE']).resolve()
assert (BACKEND / 'meshchatnext/src/backend/http/uploads.py').is_file()
sys.path[:0] = [str(ROOT / 'ios/NextRuntimeProbe'), str(BACKEND), str(ROOT / 'app/src/main/python')]
from meshcore_runtime import NextMeshCore
from meshchatnext.src.backend.meshcore_fleet import MeshCoreFleet
from meshchatnext.src.backend.meshcore_service import MeshCoreService

UUID = 'c890bd27-5ed4-4a28-aed6-e64892abb835'


@asynccontextmanager
async def endpoint(folder, *, device=True):
    attempts = []

    class OfflineRadio:
        async def connect(self, kind, target):
            attempts.append((kind, target))
            raise ConnectionError('Private test radio intentionally offline')

        async def disconnect(self):
            pass

    def service(path, **kwargs):
        return MeshCoreService(path, session_factory=OfflineRadio, poll_interval=3600, **kwargs)

    fleet = MeshCoreFleet(folder, service_factory=service)
    await fleet.start()
    adapter = NextMeshCore.__new__(NextMeshCore)
    adapter.device = device
    adapter.fleet = fleet
    adapter.owner = SimpleNamespace(meshcore_service=fleet, config=None)
    app = web.Application()
    adapter.register(app.router)
    try:
        async with TestClient(TestServer(app)) as client:
            yield client, fleet, attempts
    finally:
        await fleet.close()


def test_real_streaming_radio_add_reaches_saved_fleet(tmp_path):
    async def run():
        async with endpoint(tmp_path) as (client, fleet, attempts):
            response = await client.post('/api/v1/meshcore/radio-add', json={
                'kind': 'ble', 'target': UUID, 'label': 'Private fixture',
                'receive': False, 'auto_reconnect': True,
            })
            body = await response.json()
            assert response.status == 200, body
            radio_id = body['result']['added_radio_id']
            selection = json.loads((tmp_path / 'radios' / radio_id / 'connection.json').read_text())
            assert selection['kind'] == 'ble' and selection['target'].upper() == UUID.upper()
            assert selection['receive'] is False and selection['auto_reconnect'] is True
            assert not attempts and not (tmp_path / 'connection.json').exists()
            assert len(fleet.radio_rows()) == 2
    asyncio.run(run())


def test_real_connect_reaches_transport_instead_of_empty_body_error(tmp_path):
    async def run():
        async with endpoint(tmp_path) as (client, _, attempts):
            response = await client.post('/api/v1/meshcore/connect', json={
                'kind': 'ble', 'target': UUID, 'receive': False, 'auto_reconnect': False,
            })
            assert response.status == 503, await response.json()
            assert len(attempts) == 1 and attempts[0][0] == 'ble' and attempts[0][1].upper() == UUID.upper()
            assert json.loads((tmp_path / 'connection.json').read_text())['receive'] is False
    asyncio.run(run())


@pytest.mark.parametrize('body', [
    {'kind': 'usb', 'target': '/dev/usb', 'label': 'No'},
    {'kind': 'ble', 'target': 'AA:BB:CC:DD:EE:FF', 'label': 'No'},
    {'kind': 'ble', 'target': UUID},
    {'kind': 'ble', 'target': UUID, 'label': 'No', 'receive': 'yes'},
    {'kind': 'ble', 'target': UUID, 'label': 'No', 'unexpected': True},
    [], None,
])
def test_invalid_selection_never_saves_or_opens_a_radio(tmp_path, body):
    async def run():
        async with endpoint(tmp_path) as (client, fleet, attempts):
            response = await client.post('/api/v1/meshcore/radio-add', data=json.dumps(body), headers={'Content-Type': 'application/json'})
            assert response.status == 400
            assert [r['id'] for r in fleet.radio_rows()] == ['default']
            assert not attempts and not (tmp_path / 'radios.json').exists()
    asyncio.run(run())


@pytest.mark.parametrize('chunked', [False, True])
def test_selection_body_limit_applies_before_json_or_saved_intent(tmp_path, chunked):
    async def run():
        payload = json.dumps({'kind': 'ble', 'target': UUID, 'label': 'x' * 17000}).encode()
        async def stream():
            for offset in range(0, len(payload), 512):
                yield payload[offset:offset + 512]
        async with endpoint(tmp_path) as (client, fleet, attempts):
            response = await client.post('/api/v1/meshcore/radio-add', data=stream() if chunked else payload, headers={'Content-Type': 'application/json'})
            assert response.status == 413, await response.text()
            assert [r['id'] for r in fleet.radio_rows()] == ['default'] and not attempts
            assert not (tmp_path / 'radios.json').exists()
    asyncio.run(run())


def test_other_radio_controls_keep_the_shared_handler(tmp_path):
    async def run():
        async with endpoint(tmp_path) as (client, fleet, attempts):
            added = await fleet.add(kind='ble', target=UUID, label='Temporary', receive=False, auto_reconnect=True)
            response = await client.post('/api/v1/meshcore/radio-remove', json={'radio_id': added['added_radio_id']})
            assert response.status == 200, await response.text()
            assert [r['id'] for r in fleet.radio_rows()] == ['default'] and not attempts
    asyncio.run(run())


@pytest.mark.parametrize('action', ['connect', 'radio-add'])
def test_simulator_requests_cannot_start_or_save_radios(tmp_path, action):
    async def run():
        async with endpoint(tmp_path, device=False) as (client, fleet, attempts):
            response = await client.post('/api/v1/meshcore/' + action, json={'kind': 'ble', 'target': UUID, 'label': 'No'})
            assert response.status == 403
            assert [r['id'] for r in fleet.radio_rows()] == ['default'] and not attempts
            assert not (tmp_path / 'radios.json').exists()
    asyncio.run(run())


def test_connect_query_preserves_the_original_radio_profile(tmp_path):
    async def run():
        async with endpoint(tmp_path) as (client, fleet, attempts):
            added = await fleet.add(kind='ble', target=UUID, label='Temporary', receive=False, auto_reconnect=True)
            radio_id = added['added_radio_id']
            response = await client.post('/api/v1/meshcore/connect?radio=' + radio_id, json={
                'kind': 'ble', 'target': UUID, 'receive': False, 'auto_reconnect': False,
            })
            assert response.status == 503
            assert len(attempts) == 1 and not (tmp_path / 'connection.json').exists()
            selection = json.loads((tmp_path / 'radios' / radio_id / 'connection.json').read_text())
            assert selection['auto_reconnect'] is False and selection['receive'] is False
    asyncio.run(run())


def test_duplicate_selection_does_not_rewrite_the_saved_radio_list(tmp_path):
    async def run():
        async with endpoint(tmp_path) as (client, fleet, attempts):
            await fleet.add(kind='ble', target=UUID, label='Keep original', receive=False, auto_reconnect=True)
            before = (tmp_path / 'radios.json').read_bytes()
            response = await client.post('/api/v1/meshcore/radio-add', json={
                'kind': 'ble', 'target': UUID.upper(), 'label': 'Duplicate',
                'receive': False, 'auto_reconnect': True,
            })
            assert response.status == 400
            assert (tmp_path / 'radios.json').read_bytes() == before and len(fleet.radio_rows()) == 2
            assert not attempts
    asyncio.run(run())


@pytest.mark.parametrize('size,status', [(16384, 200), (16385, 413)])
def test_exact_selection_body_boundary(tmp_path, size, status):
    async def run():
        payload = json.dumps({'kind': 'ble', 'target': UUID, 'label': 'Private',
                              'receive': False, 'auto_reconnect': True}).encode()
        payload += b' ' * (size - len(payload))
        async with endpoint(tmp_path) as (client, fleet, attempts):
            response = await client.post('/api/v1/meshcore/radio-add', data=payload, headers={'Content-Type': 'application/json'})
            assert response.status == status, await response.text()
            assert len(fleet.radio_rows()) == (2 if status == 200 else 1) and not attempts
    asyncio.run(run())
