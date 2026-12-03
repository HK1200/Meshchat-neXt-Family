# SPDX-License-Identifier: 0BSD
"""Standard peer requests to iOS static hosting; every interface is loopback."""
import asyncio
import base64
from contextlib import ExitStack
import json
import os
from pathlib import Path
import socket
import sys
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from test_next_ios_tcp_integration import SESSIONS, api, backend, start, wait

PAGE = '`!Private iOS host`!\nCafé 🌲\n[:/file/visible.png]\n'
FILE = bytes(range(256)) * 1024


def reader(folder, port, pipe):
    import RNS
    from RNS.Interfaces.TCPInterface import TCPServerInterface
    folder.mkdir()
    (folder / 'config').write_text('[reticulum]\nshare_instance=No\nenable_transport=Yes\n[interfaces]\n[[Private]]\ntype=TCPServerInterface\nenabled=Yes\nlisten_ip=127.0.0.1\nlisten_port=' + str(port) + '\n')
    RNS.Reticulum(configdir=str(folder), loglevel=1)
    listeners = [i for i in RNS.Transport.interfaces if isinstance(i, TCPServerInterface)]
    assert len(listeners) == 1 and listeners[0].bind_ip == '127.0.0.1'
    listeners[0].ingress_control = False
    pipe.send('ready')
    links = {}
    while True:
        command = pipe.recv()
        if not isinstance(command, dict): return
        destination = bytes.fromhex(command['address'])
        RNS.Transport.request_path(destination)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and not RNS.Transport.has_path(destination): time.sleep(.05)
        identity = RNS.Identity.recall(destination)
        if identity is None:
            pipe.send({'error': 'No private test route'}); continue
        target = RNS.Destination(identity, RNS.Destination.OUT, RNS.Destination.SINGLE, 'nomadnetwork', 'node')
        link = links.get(destination)
        if link is None or link.status != RNS.Link.ACTIVE:
            link = RNS.Link(target); links[destination] = link
        deadline = time.monotonic() + 15
        while link.status != RNS.Link.ACTIVE and time.monotonic() < deadline: time.sleep(.05)
        if link.status != RNS.Link.ACTIVE:
            pipe.send({'error': 'Private link did not connect'}); continue
        done = threading.Event(); response = {}
        def received(receipt):
            value = receipt.response
            if hasattr(value, 'read'):
                with value: payload = value.read(1024 * 1024 + 1)
                assert len(payload) <= 1024 * 1024
                name = receipt.metadata['name']
                response['value'] = [name.decode() if isinstance(name, bytes) else name, payload]
            else: response['value'] = value
            done.set()
        def failed(receipt): response['error'] = 'Request was not served'; done.set()
        link.request(command['path'], response_callback=received, failed_callback=failed, timeout=8)
        if not done.wait(12): response['error'] = 'Private request timed out'
        pipe.send(response)



def server(folder, ready, settings, pipe):
    sys.path[:0] = [str(ROOT / 'ios/NextRuntimeProbe'), os.environ['NEXT_TEST_BACKEND_SOURCE'], str(ROOT / 'app/src/main/python')]
    from loopback_probe import serve
    from nomad_runtime import NomadRuntime
    frontend = folder / 'frontend'; frontend.mkdir(exist_ok=True)
    (frontend / 'index.html').write_text('<html>Private static hosting fixture</html>')
    asyncio.run(serve(ready, frontend, settings, device=True, nomad_factory=NomadRuntime))


def test_static_host_uses_actual_authenticated_api_and_standard_reticulum_requests(tmp_path):
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0)); port = listener.getsockname()[1]
    folder = tmp_path / 'app'; folder.mkdir()
    settings = folder / 'settings.json'
    settings.write_text(json.dumps({'peers': [{'id': 'private', 'host': '127.0.0.1', 'port': port, 'enabled': True}]}))
    ready = folder / 'backend.url'
    with ExitStack() as stack:
        _, remote = start(stack, reader, tmp_path / 'reader', port)
        assert remote.poll(10) and remote.recv() == 'ready'
        process, _ = start(stack, server, folder, ready, settings)
        wait(ready.exists); base = backend(ready)
        wait(lambda: api(base, 'preview/reticulum-connections')[1]['peers'][0]['online'])
        origin = 'http://' + urlsplit(base).netloc
        with pytest.raises(HTTPError) as denied:
            urlopen(origin + '/api/v1/page-nodes', timeout=5)
        assert denied.value.code == 403
        assert api(base, 'page-nodes', body={'name': 'No CSRF'})[0] == 403
        assert api(base, 'page-nodes')[1] == []
        head = Request(origin + '/api/v1/page-nodes', method='HEAD',
            headers={'X-neXt-Session': SESSIONS[urlsplit(base).netloc]})
        with urlopen(head, timeout=5) as response:
            assert response.status == 200 and response.read() == b''
        token = api(base, 'auth/csrf')[1]['csrf_token']
        for bad in (None, 3, {'not': 'a name'}, 'bad\nname', 'x' * 65):
            assert api(base, 'page-nodes', body={'name': bad}, token=token)[0] == 400
        assert api(base, 'page-nodes', body={'name': 'Script', 'executable_pages_enabled': True}, token=token)[0] == 400
        assert api(base, 'page-nodes')[1] == []
        status, node = api(base, 'page-nodes', body={'name': 'Private iOS host', 'announce_enabled': False}, token=token)
        assert status == 200 and node['running'] is False and node['executable_pages_supported'] is False
        identifier = node['node_id']; endpoint = 'page-nodes/' + identifier
        assert api(base, endpoint + '/pages', body={'name': 'index.mu', 'content': PAGE}, token=token)[0] == 200
        # Unsupported execution cannot partially change the announce policy.
        assert api(base, endpoint + '/announce-settings', body={'announce_enabled': True, 'executable_pages_enabled': True}, method='PATCH', token=token)[0] == 400
        assert api(base, endpoint)[1]['announce_enabled'] is False
        # A complete one-pixel PNG; generating the fixture must not add Pillow
        # as a new dependency of the iOS runtime or its protocol checks.
        image_bytes = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aR5kAAAAASUVORK5CYII=')
        async def upload():
            import aiohttp
            async with aiohttp.ClientSession() as session:
                for name, content in [('sample.bin', FILE), ('visible.png', image_bytes)]:
                    data = aiohttp.FormData(); data.add_field('file', content, filename=name, content_type='application/octet-stream')
                    async with session.post(origin + '/api/v1/' + endpoint + '/files', data=data,
                            headers={'X-neXt-Session': SESSIONS[urlsplit(base).netloc], 'Origin': origin, 'X-CSRF-Token': token}) as response:
                        assert response.status == 200, await response.text()
                        assert (await response.json())['name'] == name
        asyncio.run(upload())
        status, started = api(base, endpoint + '/start', body={}, token=token)
        assert status == 200 and len(started['destination_hash']) == 32
        address = started['destination_hash']
        assert api(base, endpoint + '/announce', body={}, token=token)[0] == 200
        assert any(row['destination_hash'] == address for row in api(base, 'announces?aspect=nomadnetwork.node')[1]['announces'])
        named = api(base, 'announces?destination_hash=' + address + '&limit=1')[1]['announces']
        assert len(named) == 1 and named[0]['display_name'] == 'Private iOS host'
        assert api(base, 'announces?destination_hash=' + address.upper() + '&limit=1')[1]['announces'] == named
        assert api(base, 'announces')[1]['announces'] == [], 'Ordinary discovery remains a messaging-client list'
        for path, expected in [('/page/index.mu', PAGE.encode()), ('/file/sample.bin', ['sample.bin', FILE])]:
            remote.send({'address': address, 'path': path})
            assert remote.poll(35)
            response = remote.recv()
            assert response.get('value') == expected, response.get('error', 'Wrong standard response bytes')
        # Repeated streamed responses must release their files and resources.
        # The CI protocol fixture runs on Linux, independently of iOS UI tests.
        descriptors = Path('/proc') / str(process.pid) / 'fd'
        if descriptors.is_dir():
            before = len(list(descriptors.iterdir()))
            for _ in range(12):
                remote.send({'address': address, 'path': '/file/sample.bin'})
                assert remote.poll(20)
                assert remote.recv().get('value') == ['sample.bin', FILE]
            wait(lambda: len(list(descriptors.iterdir())) <= before + 2, timeout=5)
        # The running app uses the local shortcut through its real protected
        # WebSocket, rather than linking to its own Reticulum destination.
        async def local_page():
            import aiohttp
            async with aiohttp.ClientSession(headers={'X-neXt-Session': SESSIONS[urlsplit(base).netloc]}) as session:
                async with session.ws_connect(origin + '/ws') as ws:
                    async def exchange(socket, kind, field, body, identifier):
                        await socket.send_json({'type': kind, 'request_id': identifier, field: body})
                        async with asyncio.timeout(10):
                            while True:
                                result = await socket.receive_json()
                                if result.get('request_id') == identifier and result[field]['status'] in {'success', 'failure'}:
                                    return result[field]
                    page = await exchange(ws, 'nomadnet.page.download', 'nomadnet_page_download',
                        {'destination_hash': address, 'page_path': '/page/index.mu', 'private': True}, 'own-page')
                    assert page['status'] == 'success' and page['page_content'] == PAGE
                    body = {'destination_hash': address, 'file_path': '/file/visible.png', 'private': True,
                            'data': {'image_id': 'private-inline-image', 'page_path': '/page/index.mu'}}
                    image = await exchange(ws, 'nomadnet.file.download', 'nomadnet_file_download', body, 'own-image')
                    assert image['status'] == 'success'
                    assert base64.b64decode(image['file_bytes'], validate=True) == image_bytes
                    async with session.ws_connect(origin + '/ws') as stranger:
                        rejected = await exchange(stranger, 'nomadnet.file.download', 'nomadnet_file_download', body, 'other-socket')
                        assert rejected['status'] == 'failure'
        asyncio.run(local_page())
        assert api(base, endpoint + '/stop', body={}, token=token)[0] == 200
        assert api(base, endpoint)[1]['running'] is False
        # Reopening keeps its content and identity, but never republishes the
        # saved node automatically. Restarting explicitly preserves its hash.
        process.terminate(); process.join(5)
        assert not process.is_alive()
        ready.unlink()
        start(stack, server, folder, ready, settings)
        wait(ready.exists); base = backend(ready)
        token = api(base, 'auth/csrf')[1]['csrf_token']
        assert api(base, endpoint)[1]['running'] is False
        assert api(base, endpoint + '/pages/index.mu')[1]['content'] == PAGE
        assert api(base, endpoint + '/start', body={}, token=token)[1]['destination_hash'] == address
        assert api(base, endpoint, method='DELETE', token=token)[0] == 200
        assert api(base, 'page-nodes')[1] == []
        assert not (folder / 'page_nodes' / identifier).exists()
