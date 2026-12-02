"""Mobile management keys, real HTTP formatting and cancellable RNS requests."""
import asyncio
import os
from pathlib import Path
import stat
import sys
import threading
from types import SimpleNamespace

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
import pytest

ROOT = Path(__file__).resolve().parents[1]
BACKEND = Path(os.environ['NEXT_TEST_BACKEND_SOURCE']).resolve()
sys.path[:0] = [str(ROOT/'ios/NextRuntimeProbe'), str(BACKEND)]
import RNS
from remote_diagnostics import ManagementIdentities, RemoteDiagnostics
from network_runtime import NetworkRuntime


def test_management_identity_restart_conflict_and_public_only_metadata(tmp_path):
    store = ManagementIdentities(tmp_path)
    created = store.create('My-node')
    key = store.resolve(path=created['path'])
    assert created == dict(name='My-node', path='ios-management:My-node', hash=key.hash.hex())
    assert ManagementIdentities(tmp_path).list() == [created]
    assert ManagementIdentities(tmp_path).resolve(name='My-node').get_private_key() == key.get_private_key()
    file = store.root/'My-node'
    assert stat.S_IMODE(file.stat().st_mode) == 0o600
    assert stat.S_IMODE(store.root.stat().st_mode) == 0o700
    original = file.read_bytes()
    with pytest.raises(FileExistsError): store.create('My-node')
    assert file.read_bytes() == original
    assert set(created) == {'name', 'path', 'hash'} and str(tmp_path) not in str(created)
    with pytest.raises(ValueError): store.resolve(path=created['path'], name='different')


@pytest.mark.parametrize('name', ['', '../key', '/key', 'x/y', 'x\\y', '.', '..', 'a'*65, 'kid\nname', None])
def test_invalid_identity_name_never_creates_files(tmp_path, name):
    store = ManagementIdentities(tmp_path)
    with pytest.raises(ValueError): store.create(name)
    assert list(tmp_path.iterdir()) == []


def test_identity_store_rejects_symlinks_hardlinks_and_oversize_without_changing_them(tmp_path):
    store = ManagementIdentities(tmp_path)
    created = store.create('valid')
    original = (store.root/'valid').read_bytes()
    outside = tmp_path/'outside'; outside.write_bytes(original)
    for filename in ('alias', 'hard', 'oversize', 'folder'):
        target = store.root/filename
        if filename == 'alias': target.symlink_to(outside)
        elif filename == 'hard': os.link(outside, target)
        elif filename == 'folder': target.mkdir()
        else: target.write_bytes(original+b'!')
        with pytest.raises((ValueError, OSError)): store.resolve(name=filename)
        with pytest.raises((ValueError, OSError)): store.list()
        if target.is_dir(): target.rmdir()
        else: target.unlink()
    with pytest.raises(ValueError): store.resolve(path=str(outside))
    assert outside.read_bytes() == original
    assert store.list() == [created]


@pytest.mark.parametrize('requested', ['../outside', '../../outside', '/outside', 'missing'])
def test_existing_entry_selection_never_opens_a_request_path(tmp_path, monkeypatch, requested):
    store = ManagementIdentities(tmp_path)
    store.create('valid')
    outside = tmp_path/'outside'
    outside.write_bytes((store.root/'valid').read_bytes())
    # Even if a later display-name edit weakens validation, reads must still
    # select a direct child returned by the private directory itself.
    monkeypatch.setattr(store, 'name', lambda value: value)
    opened = []
    actual_open = os.open
    def record_open(path, *args, **kwargs):
        opened.append(path)
        return actual_open(path, *args, **kwargs)
    monkeypatch.setattr(os, 'open', record_open)
    with pytest.raises(FileNotFoundError):
        store.resolve(name=requested)
    assert opened == [store.root]
    assert store.resolve(name='valid').get_private_key() == outside.read_bytes()
    assert opened[-1] == 'valid'


def test_private_identity_directory_is_not_followed(tmp_path):
    store = ManagementIdentities(tmp_path)
    outside = tmp_path/'outside'; outside.mkdir()
    store.root.symlink_to(outside, target_is_directory=True)
    with pytest.raises(OSError): store.create('key')
    assert not list(outside.iterdir())


def test_identity_count_and_repeated_reads_are_bounded(tmp_path):
    store = ManagementIdentities(tmp_path)
    first = store.create('key-0')
    raw = store.resolve(name='key-0').get_private_key()
    for index in range(1, store.LIMIT): (store.root/('key-'+str(index))).write_bytes(raw)
    with pytest.raises(ValueError): store.create('overflow')
    before = len(os.listdir('/proc/self/fd'))
    for _ in range(100):
        assert len(store.list()) == 64
        assert store.resolve(path=first['path']).hash.hex() == first['hash']
    assert len(os.listdir('/proc/self/fd')) <= before


def test_http_identity_picker_and_remote_tables_use_the_selected_key(tmp_path):
    calls = []
    class Reticulum:
        configdir = str(tmp_path)
        def get_path_table(self, **kwargs): pytest.fail('Remote request silently queried local paths')
        def get_rate_table(self): pytest.fail('Remote request silently queried local rates')
    async def run():
        runtime = NetworkRuntime(SimpleNamespace(reticulum=Reticulum()), lambda address: False)
        async def query(remote, identity, path, data, timeout, *, cancelled=None):
            assert callable(cancelled) and not cancelled()
            calls.append((remote, identity.hash.hex(), path, data, timeout))
            if data[0] == 'rates': return []
            return [dict(hash=bytes.fromhex('ab'*16), hops=2, via=bytes.fromhex('cd'*16),
                         interface='remote interface', expires=100, timestamp=90)]
        runtime.remote.request = query
        app = web.Application(); runtime.register(app.router)
        async with TestClient(TestServer(app)) as client:
            response = await client.post('/api/v1/reticulum/management-identities', json={'name':'test'})
            assert response.status == 200
            identity = (await response.json())['identity']
            response = await client.get('/api/v1/reticulum/management-identities')
            assert await response.json() == {'identities':[identity]}
            query = dict(remote='ef'*16, identity_path=identity['path'], timeout='20')
            response = await client.get('/api/v1/rnpath/table', params={**query,'search':'ab','limit':'5'})
            assert response.status == 200
            result = await response.json()
            assert result['remote'] == 'ef'*16 and result['total'] == 1 and result['table'][0]['hash'] == 'ab'*16
            response = await client.get('/api/v1/rnpath/rates', params=query)
            assert await response.json() == {'rates':[], 'remote':'ef'*16}
            assert calls == [('ef'*16,identity['hash'],'/path',['table',None,None],20),
                             ('ef'*16,identity['hash'],'/path',['rates',None],20)]
            count = len(calls)
            for endpoint, params in [('rnpath/table',{**query,'limit':'1001'}),
                                      ('rnpath/table',{**query,'identity_path':'/private/key'}),
                                      ('rnpath/rates',{**query,'timeout':'601'}),
                                      ('interface-stats',query)]:
                assert (await client.get('/api/v1/'+endpoint, params=params)).status == 400
            assert len(calls) == count
            response = await client.post('/api/v1/rnpath/drop',params=query,json={'destination_hash':'ab'*16})
            assert response.status == 400
            response = await client.post('/api/v1/reticulum/management-identities',json={'name':'test'})
            assert response.status == 409
            response = await client.post('/api/v1/reticulum/management-identities',json={'name':'test','force':True})
            assert response.status == 400
    asyncio.run(run())


def fake_link(monkeypatch, *, respond=True):
    identity = RNS.Identity(); links = []; sent = []
    destination_class = RNS.Destination
    class Destination:
        OUT = destination_class.OUT; SINGLE = destination_class.SINGLE
        hash_from_name_and_identity = staticmethod(destination_class.hash_from_name_and_identity)
        def __init__(self, remote, *args):
            self.hash = destination_class.hash_from_name_and_identity('rnstransport.remote.management', remote)
    class Link:
        def __init__(self, destination, established_callback, closed_callback):
            self.closed = False; self.identified = None; self.established = established_callback
            links.append(self)
            asyncio.get_running_loop().call_soon(established_callback,self)
        def identify(self, value): self.identified = value
        def request(self,path,**kwargs):
            sent.append((path,kwargs))
            if respond:
                worker = threading.Thread(target=lambda: kwargs['response_callback'](SimpleNamespace(response=['verified response'])))
                worker.start(); worker.join()
        def teardown(self): self.closed = True
    monkeypatch.setattr(RNS,'Destination',Destination)
    monkeypatch.setattr(RNS,'Link',Link)
    monkeypatch.setattr(RNS.Identity,'recall',lambda address:identity)
    monkeypatch.setattr(RNS.Transport,'has_path',lambda address:True)
    return identity, links, sent


def test_standard_request_identifies_limits_response_and_tears_down(monkeypatch):
    remote, links, sent = fake_link(monkeypatch)
    local = RNS.Identity()
    async def run():
        runtime = RemoteDiagnostics(lambda address:False,lambda address:pytest.fail('Known path requested again'))
        result = await runtime.request(remote.hash.hex(),local,'/status',[True],3)
        assert result == ['verified response']
        assert links[0].identified is local and links[0].closed
        assert sent[0][0] == '/status' and sent[0][1]['max_response_size'] == 1_048_576
        assert 0 < sent[0][1]['timeout'] <= 3
        assert not runtime.pending and runtime.slots._value == 2
    asyncio.run(run())


def test_revoking_permission_during_remote_request_closes_the_link(monkeypatch):
    remote, links, sent = fake_link(monkeypatch,respond=False)
    denied = set()
    async def run():
        runtime = RemoteDiagnostics(lambda address:address in denied,lambda address:None)
        task = asyncio.create_task(runtime.request(remote.hash.hex(),RNS.Identity(),'/path',['rates',None],3))
        while not sent: await asyncio.sleep(.01)
        denied.add(remote.hash.hex())
        with pytest.raises(ValueError,match='blocked'): await task
        assert links[0].closed and not runtime.pending and runtime.slots._value == 2
    asyncio.run(run())


def test_shutdown_cancels_active_and_waiting_requests_without_new_links(monkeypatch):
    remote, links, sent = fake_link(monkeypatch,respond=False)
    async def run():
        runtime = RemoteDiagnostics(lambda address:False,lambda address:None)
        tasks = [asyncio.create_task(runtime.request(remote.hash.hex(),RNS.Identity(),'/status',[False],30)) for _ in range(3)]
        while len(sent) < 2: await asyncio.sleep(.01)
        await runtime.close()
        assert all(task.cancelled() for task in tasks)
        assert len(links) == 2 and all(link.closed for link in links)
        assert not runtime.pending and runtime.slots._value == 2
    asyncio.run(run())


def test_path_wait_cancel_and_block_never_open_a_link(monkeypatch):
    requested=[];denied=set()
    monkeypatch.setattr(RNS.Transport,'has_path',lambda address:False)
    monkeypatch.setattr(RNS,'Link',lambda *a,**kw:pytest.fail('No valid path'))
    async def run():
        runtime=RemoteDiagnostics(lambda address:address in denied,requested.append)
        task=asyncio.create_task(runtime.request('ab'*16,RNS.Identity(),'/status',[False],30))
        while not requested:await asyncio.sleep(.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):await task
        assert not runtime.pending and runtime.slots._value==2
        denied.add('ab'*16);requested.clear()
        with pytest.raises(ValueError,match='blocked'):
            await runtime.request('ab'*16,RNS.Identity(),'/status',[False],30)
        assert not requested
    asyncio.run(run())


@pytest.mark.parametrize('operation', ['write', 'fsync', 'link'])
def test_failed_identity_save_never_publishes_a_partial_key(tmp_path, monkeypatch, operation):
    store = ManagementIdentities(tmp_path)
    original = store.create('original')
    def fail(*args, **kwargs): raise OSError('Synthetic storage failure')
    with monkeypatch.context() as changes:
        changes.setattr(os, operation, fail)
        with pytest.raises(OSError): store.create('failed')
    assert [file.name for file in store.root.iterdir()] == ['original']
    assert store.list() == [original]


def test_disconnecting_http_reader_cancels_the_remote_link(tmp_path, monkeypatch):
    remote, links, sent = fake_link(monkeypatch, respond=False)
    async def run():
        runtime = NetworkRuntime(SimpleNamespace(reticulum=SimpleNamespace(configdir=str(tmp_path))), lambda address: False)
        selected = runtime.management().create('disposable')
        app = web.Application(); runtime.register(app.router); app.on_shutdown.append(runtime.close)
        async with TestClient(TestServer(app)) as client:
            task = asyncio.create_task(client.get('/api/v1/rnstatus', params=dict(
                remote=remote.hash.hex(), identity_path=selected['path'], timeout='30')))
            async def started():
                while not sent:
                    if task.done(): pytest.fail('The private remote request did not start')
                    await asyncio.sleep(.01)
            await asyncio.wait_for(started(), 3)
            task.cancel()
            with pytest.raises(asyncio.CancelledError): await task
            async def closed():
                while not all(link.closed for link in links): await asyncio.sleep(.01)
            await asyncio.wait_for(closed(), 2)
            assert not runtime.remote.pending and runtime.remote.slots._value == 2
    asyncio.run(run())


def test_disconnecting_before_identification_sends_no_identity_or_request(monkeypatch):
    remote, links, sent = fake_link(monkeypatch, respond=False)
    cancelled = False
    async def run():
        nonlocal cancelled
        errors = []
        asyncio.get_running_loop().set_exception_handler(lambda loop, context: errors.append(context))
        runtime = RemoteDiagnostics(lambda address: False, lambda address: None)
        task = asyncio.create_task(runtime.request(remote.hash.hex(), RNS.Identity(), '/status', [False], 30,
                                                  cancelled=lambda: cancelled))
        await asyncio.sleep(0)
        cancelled = True
        with pytest.raises(asyncio.CancelledError): await task
        await asyncio.sleep(0)
        assert len(links) == 1 and links[0].closed and links[0].identified is None
        assert not sent and not errors and not runtime.pending and runtime.slots._value == 2
    asyncio.run(run())
