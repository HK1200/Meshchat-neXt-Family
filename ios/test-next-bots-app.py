"""Real protected neXt app bot controls and its actual signed messaging inbox."""
import asyncio
import contextlib
import importlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from aiohttp import ClientSession, ClientTimeout

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "ios/NextRuntimeProbe"), os.environ["NEXT_TEST_BACKEND_SOURCE"],
                str(ROOT / "app/src/main/python")]
from loopback_probe import serve
from bot_controls import BotRuntime
from network_runtime import NetworkRuntime
import RNS


async def check(folder):
    folder.mkdir(parents=True, exist_ok=False)
    frontend = folder / "frontend"
    frontend.mkdir()
    (frontend / "index.html").write_text("<!doctype html><title>Private bot fixture</title>")
    fixture = folder / "peer.json"
    fixture.write_text(json.dumps(dict(peers=[])))
    ready = folder / "ready.url"
    runtimes = []
    def factory(*args, **kwargs):
        value = BotRuntime(*args, **kwargs)
        runtimes.append(value)
        return value
    task = asyncio.create_task(serve(ready, frontend, fixture, bots_factory=factory, network_factory=NetworkRuntime))
    checks = []
    try:
        async with asyncio.timeout(15):
            while not ready.exists():
                if task.done():
                    await task
                await asyncio.sleep(0.02)
        info = json.loads((folder / "next-runtime-info.json").read_text())
        origin = info["origin"]
        endpoint = origin + "/api/v1/bots"
        identity = folder / "reticulum-simulator/identity"
        original_identity = identity.read_bytes()
        runtime = runtimes[0]
        assert not runtime.host.active and not RNS.Transport.interfaces
        async with ClientSession(timeout=ClientTimeout(total=15)) as client:
            assert (await client.get(endpoint + "/status")).status == 403
            headers = {"X-neXt-Session": info["capability"]}
            assert (await client.post(endpoint + "/start", headers=headers, json={"template_id":"echo"})).status == 403
            response = await client.get(origin + "/api/v1/auth/csrf", headers=headers)
            headers["X-CSRF-Token"] = (await response.json())["csrf_token"]
            assert (await client.post(endpoint + "/start", headers={**headers,"Origin":"https://example.invalid"}, json={"template_id":"echo"})).status == 403
            checks.append("Missing capability, missing CSRF and foreign origins are rejected by the unchanged app middleware")
            response = await client.get(endpoint + "/status", headers=headers)
            status = await response.json()
            assert status["status"]["bots"] == [] and len(status["templates"]) == 5
            assert (await client.post(endpoint + "/start", headers=headers, json={"template_id":"unknown"})).status == 400
            assert (await client.post(endpoint + "/start", headers=headers, json={"template_id":"custom"})).status == 400
            assert runtime.rows() == []
            private_settings = {"announce_enabled":False,"announce_immediately":False,"first_message_enabled":False}
            response = await client.post(endpoint + "/start", headers=headers,
                json={"template_id":"echo","name":"n"*257,"lxmf_config":private_settings})
            assert response.status == 400 and runtime.rows() == []
            response = await client.post(endpoint + "/start", headers=headers,
                json={"template_id":"echo","name":"n"*256,"lxmf_config":private_settings})
            assert response.status == 200, await response.text()
            long_name_id = (await response.json())["bot_id"]
            assert runtime.row(long_name_id)["entry"]["name"] == "n"*256
            assert (await client.post(endpoint + "/delete",headers=headers,json={"bot_id":long_name_id})).status == 200
            assert runtime.rows() == []
            checks.append("The actual API accepts the shipped 256-character bot-name limit and rejects overflow without creating a profile")
            response = await client.post(endpoint + "/start", headers=headers, json=dict(template_id="echo",name="Private App Echo",lxmf_config={"announce_enabled":False,"announce_immediately":False,"first_message_enabled":False}))
            assert response.status == 200, await response.text()
            identifier = (await response.json())["bot_id"]
            row = (await (await client.get(endpoint + "/status",headers=headers)).json())["status"]["bots"][0]
            assert row["id"] == identifier and row["running"] and row["pid"] is None
            address = row["lxmf_address"]
            response = await client.get(origin + "/api/v1/destination/" + address + "/path", headers=headers)
            assert response.status == 200, await response.text()
            local_path = await response.json()
            assert local_path["path"] == {"hops":0,"next_hop":address,"next_hop_interface":"Local"}
            assert local_path["path_stale"] is False and local_path["path_unresponsive"] is False
            checks.append("The actual diagnostic API identifies a running hosted bot as a zero-hop local destination, without claiming a radio or TCP route")
            core = runtime.host.active[identifier]["instance"].bot
            assert not row["effective_lxmf_config"]["propagation_fallback_enabled"]
            assert core.router.get_outbound_propagation_node() is None
            primary_router = runtime.host.probe.router
            primary_choice = primary_router.get_outbound_propagation_node()
            async def save_mailbox(node, enabled):
                response = await client.post(origin + "/api/v1/preview/mailbox", headers=headers,
                    json={"address": node, "send_fallback": enabled})
                assert response.status == 200, await response.text()
            node_a, node_b, private_node = "a1" * 16, "b2" * 16, "c3" * 16
            await save_mailbox(node_a, True)
            assert core.config.propagation_fallback_enabled
            assert core.config.propagation_node == node_a
            assert core.router.get_outbound_propagation_node() == bytes.fromhex(node_a)
            retired = []
            core.router.outbound_propagation_link = SimpleNamespace(teardown=lambda: retired.append("old relay closed"))
            await save_mailbox(node_b, True)
            assert retired == ["old relay closed"] and core.router.outbound_propagation_link is None
            assert core.router.get_outbound_propagation_node() == bytes.fromhex(node_b)
            # A separately selected per-bot relay is independent of the inherited choice.
            response = await client.post(endpoint + "/start", headers=headers, json=dict(
                template_id="echo", name="Private route override", lxmf_config={
                    "announce_enabled": False, "announce_immediately": False,
                    "first_message_enabled": False, "propagation_mode": "manual",
                    "propagation_node": private_node, "propagation_fallback_enabled": True}))
            assert response.status == 200, await response.text()
            override_id = (await response.json())["bot_id"]
            override_core = runtime.host.active[override_id]["instance"].bot
            assert override_core.router.get_outbound_propagation_node() == bytes.fromhex(private_node)
            response = await client.patch(origin + "/api/v1/config", headers=headers,
                json={"auto_send_failed_messages_to_propagation_node":False})
            assert response.status == 200, await response.text()
            assert not core.config.propagation_fallback_enabled
            assert core.router.get_outbound_propagation_node() is None
            assert override_core.router.get_outbound_propagation_node() == bytes.fromhex(private_node)
            # Returning to inherit must clear the saved override, not retain its node.
            response = await client.patch(endpoint + "/lxmf-config", headers=headers,
                json={"bot_id":override_id,"lxmf_config":{"propagation_mode":"inherit",
                                                          "propagation_fallback_enabled":None}})
            assert response.status == 200, await response.text()
            assert "propagation_node" not in runtime.row(override_id)["entry"]["lxmf_config"]
            assert "propagation_fallback_enabled" not in runtime.row(override_id)["entry"]["lxmf_config"]
            assert not override_core.config.propagation_fallback_enabled
            assert override_core.router.get_outbound_propagation_node() is None
            await save_mailbox(node_a, True)
            assert core.router.get_outbound_propagation_node() == bytes.fromhex(node_a)
            assert override_core.router.get_outbound_propagation_node() == bytes.fromhex(node_a)
            await save_mailbox("", False)
            assert core.router.get_outbound_propagation_node() is None
            assert override_core.router.get_outbound_propagation_node() is None
            assert primary_router.get_outbound_propagation_node() == primary_choice
            status = await (await client.get(endpoint + "/status", headers=headers)).json()
            assert all(not item["effective_lxmf_config"]["propagation_fallback_enabled"] for item in status["status"]["bots"])
            assert (await client.post(endpoint + "/delete",headers=headers,json={"bot_id":override_id})).status == 200
            assert not RNS.Transport.interfaces
            checks.append("Actual mailbox API changes reach inherited bots immediately, retire only their old relay cache, and clear it when disabled; explicit bot choices and the primary router remain independent")
            message_endpoint = origin + "/api/v1/lxmf-messages/send"
            response = await client.post(message_endpoint, headers=headers, json={"lxmf_message":{"destination_hash":address,"content":"echo Real app bot reply"}})
            assert response.status == 200, await response.text()
            outgoing = (await response.json())["lxmf_message"]
            async with asyncio.timeout(10):
                while True:
                    rows = (await (await client.get(origin + "/api/v1/lxmf-messages/conversation/" + address, headers=headers)).json())["lxmf_messages"]
                    if any(row["content"] == "Real app bot reply" and not row["is_outbound"] for row in rows):
                        break
                    await asyncio.sleep(0.05)
            assert any(row["hash"] == outgoing["hash"] and row["state"] == "delivered" for row in rows)
            assert any(row["content"] == "Real app bot reply" and row["source_hash"] == address and not row["is_outbound"] for row in rows)
            checks.append("The actual app Send API delivers to its hosted bot and saves the verified signed reply in the ordinary conversation")
            assert not RNS.Transport.interfaces
            assert (await client.post(endpoint + "/announce", headers=headers, json={"bot_id":identifier})).status == 409
            response = await client.post(endpoint + "/export", headers=headers, json={"bot_id":identifier})
            assert response.status == 200
            assert await response.read() == (runtime.host.directory(identifier) / "config/identity").read_bytes()
            checks.append("Explicit identity export is confined to the selected private bot; disabled announces do not report a successful transmission")
            assert (await client.patch(endpoint + "/update", headers=headers, json={"bot_id":identifier,"template_id":"note"})).status == 400
            assert (await client.patch(endpoint + "/update", headers=headers, json={"bot_id":identifier,"name":"Edited App Echo"})).status == 200
            assert (await client.post(endpoint + "/stop", headers=headers, json={"bot_id":identifier})).status == 200
            assert not runtime.host.active and runtime.row(identifier)["enabled"] is False
            response = await client.get(origin + "/api/v1/destination/" + address + "/path", headers=headers)
            assert response.status == 200 and (await response.json())["path"] is None
            assert (await client.post(endpoint + "/start", headers=headers, json={"bot_id":identifier})).status == 200
            assert runtime.row(identifier)["address"] == address
            assert (await client.post(endpoint + "/restart", headers=headers, json={"bot_id":identifier})).status == 200
            assert runtime.row(identifier)["address"] == address
            checks.append("Stop, restart and edits preserve the same saved bot identity")
            # Reopen only the optional bot runtime over the same primary app,
            # leaving the actual conversation store and its owner identity open.
            await runtime.close()
            restored = BotRuntime(runtime.host.probe, runtime.folder, runtime.host.blocked)
            runtimes.append(restored)
            assert restored.row(identifier)["enabled"] is True
            assert restored.host.active[identifier]["address"] == address
            await restored.configure("stop", {"bot_id":identifier})
            await restored.close()
            again = BotRuntime(runtime.host.probe, runtime.folder, runtime.host.blocked)
            runtimes.append(again)
            assert not again.host.active and again.row(identifier)["enabled"] is False
            await again.configure("delete", {"bot_id":identifier})
            assert again.rows() == [] and not (again.folder / identifier).exists()
            await again.close()
            checks.append("Enabled profiles resume with the original identity; stopped profiles stay stopped; deletion removes only the selected bot")
            assert identity.read_bytes() == original_identity
            assert not RNS.Transport.interfaces
        proof = dict(ok=True, checks=checks, actual_protected_app_API=True, actual_signed_bot_reply_in_history=True,
                     owner_identity_unchanged=True, radio_and_TCP_interfaces=0, owner_data_accessed=False,
                     native_interface_and_device_tests_still_required=True, public_release_qualified=False)
        (folder / "proof.json").write_text(json.dumps(proof,indent=2)+"\n")
        print(json.dumps(proof), flush=True)
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
        for value in runtimes:
            await value.close()
        RNS.Reticulum.exit_handler()

asyncio.run(check(Path(sys.argv[1]).resolve()))
