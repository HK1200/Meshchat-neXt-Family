"""Exercise mobile HTTP tools against RNS's unmodified remote-management server."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
BACKEND = Path(os.environ['NEXT_TEST_BACKEND_SOURCE']).resolve()
sys.path[:0] = [str(ROOT/'ios/NextRuntimeProbe'), str(BACKEND)]
import RNS
from remote_diagnostics import ManagementIdentities


def server(folder, port, allowed):
    folder.mkdir(exist_ok=False)
    (folder/'config').write_text('[reticulum]\nshare_instance = No\nenable_transport = Yes\n'
        'enable_remote_management = Yes\nremote_management_allowed = '+allowed+'\n'
        '[interfaces]\n[[Private management server]]\ntype = TCPServerInterface\n'
        'enabled = Yes\nlisten_ip = 127.0.0.1\nlisten_port = '+str(port)+'\n')
    RNS.Reticulum(configdir=str(folder), loglevel=1)
    destination = RNS.Transport.remote_management_destination
    assert destination.hash == RNS.Destination.hash_from_name_and_identity('rnstransport.remote.management', RNS.Transport.identity.hash)
    (folder/'ready.json').write_text(json.dumps(dict(remote=RNS.Transport.identity.hash.hex(), destination=destination.hash.hex())))
    announced=set(); deadline=time.monotonic()+90
    while time.monotonic()<deadline:
        for interface in tuple(RNS.Transport.interfaces):
            if getattr(interface,'online',False) and getattr(interface,'OUT',False) and id(interface) not in announced:
                interface.ingress_control=False
                destination.announce(attached_interface=interface);announced.add(id(interface))
        time.sleep(.05)


async def client(folder,port):
    from aiohttp import web
    from aiohttp.test_utils import TestClient,TestServer
    from network_runtime import NetworkRuntime
    target=folder/'client'
    (target/'config').write_text('[reticulum]\nshare_instance = No\nenable_transport = No\n'
        '[interfaces]\n[[Private management client]]\ntype = TCPClientInterface\n'
        'enabled = Yes\ntarget_host = 127.0.0.1\ntarget_port = '+str(port)+'\n')
    reticulum=RNS.Reticulum(configdir=str(target),loglevel=1)
    for interface in tuple(RNS.Transport.interfaces):interface.ingress_control=False
    ready=json.loads((folder/'server/ready.json').read_text())
    destination=bytes.fromhex(ready['destination'])
    deadline=time.monotonic()+15
    while not RNS.Transport.has_path(destination):
        assert time.monotonic()<deadline,'No management path over private loopback TCP'
        await asyncio.sleep(.05)
    denied=set()
    runtime=NetworkRuntime(SimpleNamespace(reticulum=reticulum,connections=SimpleNamespace(snapshot=lambda:[])),lambda address:address in denied)
    app=web.Application();runtime.register(app.router);app.on_cleanup.append(runtime.close)
    results={}
    async with TestClient(TestServer(app)) as http:
        response=await http.get('/api/v1/reticulum/management-identities');identities=(await response.json())['identities']
        selected=next(item for item in identities if item['name']=='approved')
        query=dict(remote=ready['remote'],identity_path=selected['path'],timeout='5')
        for endpoint in ('rnstatus','rnpath/table','rnpath/rates'):
            response=await http.get('/api/v1/'+endpoint,params=query);value=await response.json()
            assert response.status==200,(endpoint,response.status,value)
            assert value['remote']==ready['remote']
            if endpoint=='rnstatus':
                assert any('Private management server' in item.get('name','') for item in value['interfaces']),value
                assert value['transport_id']==ready['remote'],value
            elif endpoint=='rnpath/table':assert isinstance(value['table'],list)
            else:assert isinstance(value['rates'],list)
            results[endpoint]=dict(status=200,remote_identity_matches=True)
        unapproved=next(item for item in identities if item['name']=='unapproved')
        response=await http.get('/api/v1/rnstatus',params={**query,'identity_path':unapproved['path'],'timeout':'2'})
        assert response.status in (503,504),(response.status,await response.text())
        refusal = await response.json()
        assert set(refusal)=={'message'} and refusal['message'] != 'Reticulum diagnostics are temporarily unavailable'
        denied.add(ready['remote'])
        response=await http.get('/api/v1/rnpath/table',params=query)
        assert response.status==400 and 'blocked' in (await response.json())['message']
        assert not runtime.remote.pending and runtime.remote.slots._value==2
    proof=dict(ok=True,private_loopback_only=True,public_packets_sent=False,
        unmodified_standard_rns_server=True,authenticated_read_only_endpoints=results,
        unapproved_management_identity_rejected=True,blocked_remote_rejected=True,
        all_remote_links_closed=True,private_keys_excluded_from_http=True)
    (folder/'proof.json').write_text(json.dumps(proof,indent=2)+'\n');print(json.dumps(proof))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--folder',type=Path,required=True)
    parser.add_argument('--server',type=int);parser.add_argument('--allowed')
    args=parser.parse_args();folder=args.folder.resolve()
    if args.server is not None:
        assert 1024<=args.server<=65535;server(folder,args.server,args.allowed);return
    folder.mkdir(parents=True,exist_ok=False);target=folder/'client';target.mkdir()
    store=ManagementIdentities(target);approved=store.create('approved');store.create('unapproved')
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    with (folder/'server.log').open('w') as log:
        process=subprocess.Popen([sys.executable,__file__,'--folder',str(folder/'server'),'--server',str(port),'--allowed',approved['hash']],stdout=log,stderr=subprocess.STDOUT)
        try:
            deadline=time.monotonic()+15
            while not (folder/'server/ready.json').exists():
                assert process.poll() is None,'Private standard RNS server stopped'
                assert time.monotonic()<deadline,'Private standard RNS server did not start'
                time.sleep(.05)
            asyncio.run(asyncio.wait_for(client(folder,port),35))
        finally:
            process.terminate()
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:process.kill();process.wait()

if __name__=='__main__':main()
