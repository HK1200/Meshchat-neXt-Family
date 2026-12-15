"""The iOS FileSync adapter against the staged service on loopback."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
BACKEND=Path(os.environ["NEXT_TEST_BACKEND_SOURCE"]).resolve()
sys.path[:0]=[str(ROOT/"ios/NextRuntimeProbe"),str(BACKEND)]
import RNS


def payload(label,size):return hashlib.shake_256(label.encode()).digest(size)


def network(folder,server,port):
    folder.mkdir(parents=True,exist_ok=False)
    kind="TCPServerInterface" if server else "TCPClientInterface"
    endpoint="listen_ip = 127.0.0.1\nlisten_port = " if server else "target_host = 127.0.0.1\ntarget_port = "
    (folder/"config").write_text("[reticulum]\nshare_instance = No\nenable_transport = No\n[interfaces]\n[[Private FileSync wire]]\ntype = "+kind+"\nenabled = Yes\n"+endpoint+str(port)+"\n")
    result=RNS.Reticulum(configdir=str(folder),loglevel=1)
    RNS.Resource.MAX_EFFICIENT_SIZE=65536
    for interface in tuple(RNS.Transport.interfaces):interface.ingress_control=False
    return result


async def peer(folder,port,allowed):
    from rns_filesync.service import FileSyncService
    from rns_filesync.permissions import PermissionStore
    reticulum=network(folder/"rns",True,port)
    sync=folder/"sync";sync.mkdir()
    (sync/"from-peer.bin").write_bytes(payload("remote FileSync",320*1024))
    identity=RNS.Identity()
    service=FileSyncService(identity=identity,sync_directory=str(sync),reticulum=reticulum,
        permissions=PermissionStore({allowed:["read","write"]},enforce=True),own_reticulum=False)
    service.start(monitor=False,announce_interval=3600)
    adverts=[];original=service._on_resource_advert
    def receive(advert):
        accepted=original(advert);adverts.append(dict(index=getattr(advert,"i",1),accepted=accepted))
        (folder/"received-adverts.json").write_text(json.dumps(adverts))
        return accepted
    service._on_resource_advert=receive
    (folder/"ready.json").write_text(json.dumps(dict(identity=identity.hash.hex(),destination=service.destination.hash.hex(),whitelist=service.permissions.enabled)))
    announced=set();end=time.monotonic()+180
    try:
        while time.monotonic()<end and not (folder/"stop").exists():
            for interface in tuple(RNS.Transport.interfaces):
                if getattr(interface,"online",False) and getattr(interface,"OUT",False) and id(interface) not in announced:
                    service.destination.announce(attached_interface=interface);announced.add(id(interface))
            await asyncio.sleep(.05)
    finally:
        service.stop()
        (folder/"shutdown.json").write_text(json.dumps(dict(stopped=True,owned_reticulum=False)))
        RNS.Reticulum.exit_handler()


async def wait(check,label,seconds=60):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        result=check()
        if result:return result
        await asyncio.sleep(.1)
    raise TimeoutError(label)


async def trial(folder,port,identity,target):
    from aiohttp import web
    from aiohttp.test_utils import TestClient,TestServer
    from filesync_runtime import FileSyncRuntime
    reticulum=network(folder/"client-rns",False,port)
    async def publish(event):pass
    runtime=FileSyncRuntime(SimpleNamespace(reticulum=reticulum,source=SimpleNamespace(identity=identity)),folder/"mobile",lambda value:False,publish)
    assert runtime.handler.service is None
    assert runtime.handler.manager_upload(filename="from-mobile.bin",data=payload("mobile FileSync",256*1024))["ok"]
    app=web.Application();runtime.register(app.router)
    adverts=[]
    async with TestClient(TestServer(app)) as http:
        try:
            await wait(lambda:RNS.Transport.has_path(bytes.fromhex(target["destination"])),"Private FileSync peer announce did not arrive")
            response=await http.post("/api/v1/filesync/start",json={"monitor":False,"announce_interval":3600})
            assert response.status==200,await response.text()
            service=runtime.handler.service
            # Both endpoints must approve each other before exchanging files.
            # The destination is used for routing. Permissions use the peer identity.
            peer_identity = target["identity"]
            assert target["whitelist"] is True
            assert service.permissions.enabled and not service.permissions.can_connect(peer_identity)
            assert not service.permissions.can_connect(target["destination"])
            response = await http.post("/api/v1/filesync/acl", json={
                "identity_hash": peer_identity, "perms": ["read", "write"],
            })
            assert response.status == 200, await response.text()
            policy = await response.json()
            assert policy["enforce"] is True and service.permissions.enabled
            assert {k: v for k, v in policy["rules"].items() if v} == {
                "read": [peer_identity], "write": [peer_identity],
            }
            assert service.permissions.can_connect(peer_identity)
            assert not service.permissions.can_connect(target["destination"])
            original=service._on_resource_advert
            def receive(advert):
                accepted=original(advert);adverts.append(dict(index=getattr(advert,"i",1),accepted=accepted))
                return accepted
            service._on_resource_advert=receive
            response=await http.post("/api/v1/filesync/connect",json={"identity_hash":target["destination"]})
            assert response.status==200,await response.text()
            mobile_root=Path(runtime.handler._sync_directory)
            def same(path,expected):return path.is_file() and path.read_bytes()==expected
            await wait(lambda:same(mobile_root/"from-peer.bin",payload("remote FileSync",320*1024)),"The mobile adapter did not receive the exact peer bytes")
            await wait(lambda:same(folder/"peer/sync/from-mobile.bin",payload("mobile FileSync",256*1024)),"The standard peer did not receive the exact mobile bytes")
            peer_adverts=json.loads((folder/"peer/received-adverts.json").read_text())
            assert adverts and peer_adverts and all(row["accepted"] for row in adverts+peer_adverts)
            assert max(row["index"] for row in adverts)>1 and max(row["index"] for row in peer_adverts)>1
            before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in mobile_root.glob("*.bin")}
            response=await http.post("/api/v1/filesync/stop",json={})
            assert response.status==200 and runtime.handler.service is None
            assert RNS.Reticulum.get_instance() is reticulum
            assert {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in mobile_root.glob("*.bin")}==before
            assert not service._running and not service._threads and not service.reservations
            await runtime.close()
            reopened=FileSyncRuntime(SimpleNamespace(reticulum=reticulum,source=SimpleNamespace(identity=identity)),folder/"mobile",lambda value:False,publish)
            assert reopened.handler.service is None
            assert {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(reopened.handler._sync_directory).glob("*.bin")}==before
            await reopened.close()
            proof=dict(ok=True,standard_staged_FileSync_peer=True,loopback_only=True,own_reticulum=False,approved_remote_identity=True,remote_ACL_enforced=target["whitelist"],mobile_ACL_default_denied=True,mobile_ACL_single_peer=True,exact_bytes_both_directions=True,segmented_resources_both_directions=True,largest_mobile_segment_index=max(row["index"] for row in adverts),largest_peer_segment_index=max(row["index"] for row in peer_adverts),explicit_Stop_deregisters_and_releases_workers=True,existing_Reticulum_preserved=True,reopen_without_automatic_start_or_transmission=True,actual_iPad=False,public_packets=False)
            (folder/"proof.json").write_text(json.dumps(proof,indent=2)+"\n");print(json.dumps(proof),flush=True)
        finally:
            await runtime.close()
            RNS.Reticulum.exit_handler()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--folder",type=Path,required=True);parser.add_argument("--port",type=int);parser.add_argument("--allowed")
    args=parser.parse_args();folder=args.folder.resolve()
    if args.port is not None:
        asyncio.run(peer(folder,args.port,args.allowed));return
    folder.mkdir(parents=True,exist_ok=False);identity=RNS.Identity()
    with socket.socket() as sock:sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
    with (folder/"peer-private.log").open("w") as log:
        process=subprocess.Popen([sys.executable,__file__,"--folder",str(folder/"peer"),"--port",str(port),"--allowed",identity.hash.hex()],stdout=log,stderr=subprocess.STDOUT)
        try:
            end=time.monotonic()+25
            while time.monotonic()<end:
                if process.poll() is not None:raise RuntimeError("Private FileSync peer stopped; inspect retained original log")
                ready=folder/"peer/ready.json"
                if ready.exists():break
                time.sleep(.1)
            else:raise TimeoutError("Private FileSync peer did not start")
            asyncio.run(trial(folder,port,identity,json.loads(ready.read_text())))
        finally:
            (folder/"peer/stop").touch()
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.terminate();process.wait(timeout=5)

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Reticulum can replace the normal exception handler. Keep the failure
        # location visible on CI without printing peer identities or file data.
        import traceback
        frame = traceback.extract_tb(error.__traceback__)[-1]
        print(f"FileSync {type(error).__name__} in {frame.name} at line {frame.lineno}", file=sys.stderr, flush=True)
        raise
