"""FileSync operates only on explicitly shared files with bounded, authenticated peers."""
import asyncio
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from aiohttp import FormData, web
from aiohttp.test_utils import TestClient, TestServer

ROOT=Path(__file__).resolve().parents[1]
BACKEND=Path(os.environ["NEXT_TEST_BACKEND_SOURCE"]).resolve()
sys.path[:0]=[str(ROOT/"ios/NextRuntimeProbe"),str(BACKEND)]
import RNS
import filesync_runtime as module


def runtime(tmp_path):
    return module.FileSyncRuntime(SimpleNamespace(reticulum=object(),source=SimpleNamespace(identity=RNS.Identity())),
        tmp_path/"own-sync-service",lambda address:address=="ff"*16,AsyncMock())


async def with_client(value, operation):
    app=web.Application();value.register(app.router)
    async with TestClient(TestServer(app)) as client:
        try:return await operation(client)
        finally:await value.close()


def test_restored_settings_cannot_share_private_data_or_follow_a_symlink(tmp_path):
    async def run():
        private=tmp_path/"identity";private.write_bytes(b"private-sentinel")
        value=runtime(tmp_path);root=Path(value.handler._sync_directory)
        (root/"escape").symlink_to(tmp_path,target_is_directory=True)
        async def check(client):
            original=(await (await client.get("/api/v1/filesync/status")).json())["sync_directory"]
            for path in [str(tmp_path),str(private),"../../identity",str(root/"escape")]:
                response=await client.patch("/api/v1/filesync/settings",json={"sync_directory":path})
                assert response.status==400
            assert (await (await client.get("/api/v1/filesync/status")).json())["sync_directory"]==original
            assert private.read_bytes()==b"private-sentinel" and value.handler.service is None
            tree=await (await client.get("/api/v1/filesync/tree")).json()
            assert all(x["name"]!="escape" for x in tree["entries"])
        await with_client(value,check)
    asyncio.run(run())


@pytest.mark.parametrize("nested",["filesync","filesync/sync"])
def test_service_root_symlinks_are_rejected_before_any_private_file_read_or_write(tmp_path,nested):
    async def run():
        root=tmp_path/"own-sync-service";root.mkdir()
        outside=tmp_path/"outside";outside.mkdir();(outside/"sentinel").write_bytes(b"unchanged")
        path=root/nested;path.parent.mkdir(parents=True,exist_ok=True);path.symlink_to(outside,target_is_directory=True)
        with pytest.raises(ValueError):runtime(tmp_path)
        assert sorted(p.name for p in outside.iterdir())==["sentinel"]
        assert (outside/"sentinel").read_bytes()==b"unchanged"
    asyncio.run(run())


@pytest.mark.parametrize("data",[[],True,{"monitor":"false"},{"announce_interval":True},{"announce_interval":59},{"announce_interval":86401},{"unknown":"field"}])
def test_invalid_start_cannot_create_a_destination_or_announce(tmp_path,data):
    async def run():
        value=runtime(tmp_path)
        async def check(client):
            with patch.object(module.MobileFileSyncService,"start") as start:
                response=await client.post("/api/v1/filesync/start",json=data)
                assert response.status==400;start.assert_not_called()
                assert value.handler.service is None
        await with_client(value,check)
    asyncio.run(run())


def test_import_export_and_delete_keep_exact_chosen_bytes_and_private_files_untouched(tmp_path):
    async def run():
        value=runtime(tmp_path);private=tmp_path/"identity";private.write_bytes(b"private-identity")
        chosen=b"A chosen file\n"*1000
        async def check(client):
            data=FormData();data.add_field("file",chosen,filename="chosen.txt",content_type="application/octet-stream")
            response=await client.post("/api/v1/filesync/upload",data=data)
            assert response.status==200,await response.text()
            response=await client.get("/api/v1/filesync/content",params={"path":"chosen.txt"})
            assert response.status==200 and await response.read()==chosen
            for path in ["../identity",str(private),"../../identity"]:
                response=await client.get("/api/v1/filesync/content",params={"path":path})
                assert response.status==400
            response=await client.delete("/api/v1/filesync/entry",json={"path":"chosen.txt"})
            assert response.status==200
            assert private.read_bytes()==b"private-identity"
            assert not (Path(value.handler._sync_directory)/"chosen.txt").exists()
        await with_client(value,check)
    asyncio.run(run())


def test_saved_settings_and_files_reopen_stopped_without_retransmitting(tmp_path):
    async def run():
        value=runtime(tmp_path)
        assert value.handler.update_settings(monitor=False,announce_interval=3600)["ok"]
        assert value.handler.manager_upload(filename="kept.txt",data=b"kept")["ok"]
        await value.close()
        with patch.object(module.MobileFileSyncService,"start") as start:
            reopened=runtime(tmp_path)
            try:
                assert reopened.handler.get_status()["running"] is False
                assert reopened.handler.get_status()["monitor"] is False
                assert reopened.handler.get_status()["announce_interval"]==3600
                assert (Path(reopened.handler._sync_directory)/"kept.txt").read_bytes()==b"kept"
                start.assert_not_called()
            finally:await reopened.close()
    asyncio.run(run())


def test_folder_browser_stays_inside_the_actual_sync_root(tmp_path):
    async def run():
        value=runtime(tmp_path);root=Path(value.handler._sync_directory);(root/"chosen").mkdir()
        try:
            first=value.handler.list_directories()
            assert first["ok"] and first["current"]==str(root) and first["parent"] is None
            assert value.handler.suggest_shared_sync_directory()==dict(
                ok=True,path=str(root),android=False,requires_all_files_access=False)
            assert first["directories"]==[dict(name="chosen",path=str(root/"chosen"))]
            assert value.handler.list_directories(str(root/"chosen"))["parent"]==str(root)
            assert value.handler.list_directories(str(tmp_path))["ok"] is False
        finally:await value.close()
    asyncio.run(run())


def test_closed_runtime_rejects_a_late_start(tmp_path):
    async def run():
        value=runtime(tmp_path)
        async def check(client):
            await value.close()
            with patch.object(module.MobileFileSyncService,"start") as start:
                response=await client.post("/api/v1/filesync/start",json={})
                assert response.status==503;start.assert_not_called()
        await with_client(value,check)
    asyncio.run(run())


def test_receiver_rejects_unidentified_blocked_oversize_and_low_disk_resources(tmp_path):
    identity=RNS.Identity();blocked=set()
    service=module.MobileFileSyncService(identity=RNS.Identity(),sync_directory=str(tmp_path),reticulum=object(),
        blocked=blocked.__contains__,active=lambda:True)
    service._running=True
    link=SimpleNamespace(get_remote_identity=lambda:identity,initiator=False)
    key=b"a"*32
    def advert(size):return SimpleNamespace(link=link,get_data_size=lambda:size,get_hash=lambda:key,o=key,i=1,l=1)
    with patch("filesync_runtime.shutil.disk_usage",return_value=SimpleNamespace(free=module.RESERVE+1000)):
        with patch.object(module.FileSyncService, "_on_resource_advert") as reserve:
            assert not service._on_resource_advert(advert(1001))
            reserve.assert_not_called()
        assert not service._on_resource_advert(advert(module.MAX_RESOURCE+1))
        blocked.add(RNS.Destination.hash_from_name_and_identity("lxmf.delivery",identity).hex())
        assert not service._on_resource_advert(advert(1))
        blocked.clear();link.get_remote_identity=lambda:None
        assert not service._on_resource_advert(advert(1))
    assert not service.reservations


def test_contact_blocked_before_resource_completion_cannot_commit_received_bytes(tmp_path):
    identity=RNS.Identity();blocked=set()
    service=module.MobileFileSyncService(identity=RNS.Identity(),sync_directory=str(tmp_path),reticulum=object(),
        blocked=blocked.__contains__,active=lambda:True)
    service._running=True
    private=tmp_path/"kept.txt";private.write_bytes(b"unchanged")
    link=SimpleNamespace(get_remote_identity=lambda:identity,initiator=False)
    resource=SimpleNamespace(link=link,hash=b"a"*32,cancel=Mock())
    service._inbound_resources[id(link)]={"link":link,"path":None}
    service.reservations[(id(link),resource.hash)]=(100,1,1,resource.hash)
    blocked.add(identity.hash.hex())
    with patch.object(module.FileSyncService,"_on_resource_concluded") as commit:
        service._on_resource_concluded(resource);commit.assert_not_called()
    resource.cancel.assert_called_once()
    assert not service._inbound_resources and not service.reservations
    assert private.read_bytes()==b"unchanged"


@pytest.mark.parametrize("failure",["cancelled","oversized","closed"])
def test_interrupted_import_removes_its_own_staging_file_without_committing(tmp_path,failure):
    async def run():
        value=runtime(tmp_path);staged=[]
        field=SimpleNamespace(name="file",filename="partial.txt")
        reader=SimpleNamespace(next=AsyncMock(side_effect=[field,None]))
        request=SimpleNamespace(multipart=AsyncMock(return_value=reader))
        async def interrupted(field,path,maximum):
            Path(path).write_bytes(b"partial bytes");staged.append(Path(path))
            if failure=="cancelled":raise asyncio.CancelledError()
            if failure=="oversized":raise module.PayloadTooLargeError()
            value.closed=True
        try:
            with patch("filesync_runtime.write_field_to_path",interrupted),patch.object(value.handler,"manager_upload_file") as commit:
                if failure=="cancelled":
                    with pytest.raises(asyncio.CancelledError):await value.upload(request)
                elif failure=="closed":
                    with pytest.raises(web.HTTPServiceUnavailable):await value.upload(request)
                else:assert (await value.upload(request)).status==413
                commit.assert_not_called()
            assert len(staged)==1 and not staged[0].exists()
            assert not list(Path(value.handler._sync_directory).glob("partial*"))
        finally:await value.close()
    asyncio.run(run())


def test_low_storage_rejects_an_import_before_creating_any_staging_file(tmp_path):
    async def run():
        value=runtime(tmp_path)
        async def check(client):
            with patch("filesync_runtime.shutil.disk_usage",return_value=SimpleNamespace(free=module.RESERVE)),patch.object(value.handler,"manager_upload_staging_path") as stage:
                data=FormData();data.add_field("file",b"chosen",filename="chosen.txt")
                response=await client.post("/api/v1/filesync/upload",data=data)
                assert response.status==507
                stage.assert_not_called()
        await with_client(value,check)
    asyncio.run(run())



def test_Stop_remains_responsive_during_peer_lookup_and_cannot_resurrect_a_late_connection(tmp_path):
    import threading
    async def run():
        value=runtime(tmp_path);entered=threading.Event();release=threading.Event();disconnected=[]
        class Peer:
            def connect_peer(self,peer,timeout):
                assert timeout==60;entered.set();assert release.wait(3)
                return dict(ok=True,peer_id=peer)
            def stop(self):pass
            def disconnect_peer(self,peer):disconnected.append(peer)
        value.handler.service=Peer()
        task=asyncio.create_task(asyncio.to_thread(value.handler.connect_peer,"ab"*16))
        try:
            assert await asyncio.to_thread(entered.wait,1)
            await asyncio.wait_for(asyncio.to_thread(value.handler.stop),.5)
            assert value.handler.service is None
            release.set();result=await asyncio.wait_for(task,1)
            assert result["ok"] is False and disconnected==["ab"*16]
        finally:
            release.set();await task;await value.close()
    asyncio.run(run())


def test_link_opened_after_Stop_is_immediately_closed_without_inventory_handlers(tmp_path):
    service=module.MobileFileSyncService(identity=RNS.Identity(),sync_directory=str(tmp_path),reticulum=object(),
        blocked=lambda value:False,active=lambda:True)
    service._running=False
    link=SimpleNamespace(teardown=Mock(),get_remote_identity=Mock(return_value=None),set_remote_identified_callback=Mock())
    service._on_link_established(link)
    link.teardown.assert_called_once();link.get_remote_identity.assert_not_called();link.set_remote_identified_callback.assert_not_called()
