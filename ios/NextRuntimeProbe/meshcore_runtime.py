"""neXt's existing MeshCore service using the native iOS BLE transport.

Keeps radio identity/history isolated from Reticulum and never opens a radio
until it has been explicitly selected. Family approval rules are not reused.
"""

import asyncio
from contextvars import ContextVar
from pathlib import Path
from types import SimpleNamespace

from aiohttp import web



# Only the explicitly started native location task carries this guard. Ordinary
# chat/admin writes retain the backend's existing behavior and permission checks.
NATIVE_LOCATION_GUARD = ContextVar("next_native_meshcore_location_guard", default=None)


def protect_native_location_writes(connection):
    original = connection.send

    async def send(data):
        context = NATIVE_LOCATION_GUARD.get()
        if context is None:
            return await original(data)
        from meshchatnext.src.backend.meshcore_private_location import WRITE_GUARD, LocationPermissionChanged
        asynchronous, synchronous = context
        if not await asynchronous():
            raise LocationPermissionChanged("Native location sharing stopped before the radio write")
        inherited = WRITE_GUARD.get()

        def check():
            if inherited is not None: inherited()
            try: permitted = synchronous()
            except (OSError, RuntimeError, ValueError, TypeError) as error:
                raise LocationPermissionChanged("Native location permission could not be checked") from error
            if not permitted:
                raise LocationPermissionChanged("Native location sharing changed before the radio handoff")

        token = WRITE_GUARD.set(check)
        try:
            return await original(data)
        finally:
            WRITE_GUARD.reset(token)

    connection.send = send
    return connection


def ble_target(kind, target, *, device):
    if not device:
        raise ValueError("Radios are disabled in the private simulator profile")
    if kind != "ble":
        raise ValueError("Choose Bluetooth LE on iPhone or iPad")
    from family_ios_bluetooth import device_id
    return device_id(target)


async def bluetooth_devices(*, device):
    if not device:
        return []
    from family_ios_bluetooth import request
    # CBCentralManager reports unknown/resetting briefly after its first use.
    # Let its delegate deliver the real state before treating startup as a
    # permission failure. These reads never pair, connect or transmit.
    problems = {2: "Bluetooth LE is not supported on this device",
                3: "Allow Bluetooth for neXt in iOS Settings, then scan again",
                4: "Turn on Bluetooth in iOS Settings, then scan again"}
    for attempt in range(31):
        reply = await asyncio.to_thread(request, "devices")
        state = reply.get("state")
        if type(state) is int and state == 5: break
        if type(state) is not int or state not in (0, 1):
            raise ConnectionError((problems.get(state) if type(state) is int else None)
                                  or "Bluetooth status is unavailable; try scanning again")
        if attempt == 30:
            raise ConnectionError("Bluetooth is still starting; try scanning again shortly")
        await asyncio.sleep(0.1)
    await asyncio.to_thread(request, "scan")
    await asyncio.sleep(6)
    reply = await asyncio.to_thread(request, "devices")
    state = reply.get("state")
    if type(state) is not int or state != 5:
        raise ConnectionError((problems.get(state) if type(state) is int else None)
                              or "Bluetooth changed during scanning; try again")
    return [{"address": row["id"], "name": row.get("name") or "Bluetooth radio"}
            for row in reply.get("devices", [])]


def session_factory(*, device):
    from meshchatnext.src.backend.meshcore_session import MeshCoreSession
    from meshchatnext.src.backend.meshcore_transport import AndroidConnection
    from family_ios_bluetooth import NativeSession

    def connection(kind, target, **options):
        target = ble_target(kind, target, device=device)
        return protect_native_location_writes(AndroidConnection(kind, target, native_factory=NativeSession, **options))
    return MeshCoreSession(connection_factory=connection)


def service_factory(folder, *, device, **options):
    from meshchatnext.src.backend.meshcore_service import MeshCoreService

    class IOSService(MeshCoreService):
        def status(self):
            result = super().status()
            result.update(radio_platform="ios", bluetooth_discovery_supported=device)
            return result

    return IOSService(folder, session_factory=lambda: session_factory(device=device), **options)


class NextMeshCore:
    def __init__(self, folder, identity, contacts, broadcast, *, device):
        from meshchatnext.src.backend.meshcore_fleet import MeshCoreFleet
        self.device = device
        self.folder = Path(folder) / "meshcore"
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        from meshcore_notices import MeshCoreNotices
        self.notices = MeshCoreNotices(self.folder / "native-alerts.sqlite3")

        async def notify(event):
            await asyncio.to_thread(self.notices.save, event)
            await broadcast(event)

        self.fleet = MeshCoreFleet(
            self.folder,
            service_factory=lambda folder, **options: service_factory(folder, device=device, **options),
            notification_sink=notify,
        )
        self.owner = SimpleNamespace(
            identity=identity, config=None, meshcore_service=self.fleet,
            database=SimpleNamespace(contacts=SimpleNamespace(
                get_contact=lambda contact_id: next(
                    (entry for entry in contacts().values() if entry["id"] == contact_id), None))),
        )

    async def start(self):
        await self.fleet.start()

    async def close(self):
        await self.fleet.close()

    async def location_recipients(self):
        """Saved private users with existing explicit share permission only."""
        rows = {}
        for radio in self.fleet.radio_rows():
            owner = radio.get("owner")
            if not isinstance(owner, str) or len(owner) != 64: continue
            service = self.fleet.resolve(radio["id"], owner)
            store = service._store
            if store is None: continue
            def read():
                result = []
                for contact in store.contacts(owner):
                    if contact["kind"] != 1 or not contact["active"]: continue
                    try: policy = store.private_location_policy(owner, contact["peer"])
                    except ValueError: continue
                    if policy["share"] and policy["generation"]:
                        result.append((contact, policy))
                return result
            selected = await asyncio.to_thread(read)
            # Reading disk can overlap a radio removal or identity replacement.
            try:
                if self.fleet.resolve(radio["id"], owner) is not service: continue
            except ValueError:
                continue
            for contact, policy in selected:
                key = "meshcore:" + owner + ":" + contact["peer"] + ":" + policy["generation"]
                rows[key] = dict(name=contact["name"] + " (" + radio.get("label", "MeshCore") + ")", service="meshcore", online=radio.get("connected") is True,
                    address=contact["peer"], owner=owner, radio=radio["id"], generation=policy["generation"])
        return rows

    async def send_native_location(self, target, fix, asynchronous, synchronous):
        import uuid
        service = self.fleet.resolve(target["radio"], target["owner"])
        if not await asynchronous(): return False
        token = NATIVE_LOCATION_GUARD.set((asynchronous, synchronous))
        try:
            result = await service.call("messages", "send_private_location", peer=target["address"],
                fix=fix, request_id=uuid.uuid4().hex, generation=target["generation"], expected_owner=target["owner"])
            return result.get("state") == "accepted"
        finally:
            NATIVE_LOCATION_GUARD.reset(token)

    async def notification_candidates(self):
        owners = {row["owner"] for row in self.fleet.radio_rows() if row.get("owner")}
        return await asyncio.to_thread(
            self.notices.candidates,
            lambda: self.fleet._shared_store(self.folder / "history.sqlite"),
            owners,
        )

    async def _select_radio(self, request, action):
        # Consume selection JSON once, with the same 16 KiB limit as the
        # shared handler. Re-reading its consumed stream loses the selection.
        headers = {"Cache-Control": "no-store", "Pragma": "no-cache"}
        try:
            body = await request.clone(client_max_size=16 * 1024).json()
            if not isinstance(body, dict):
                raise ValueError("Expected a JSON object")
            required = {"kind", "target", "label"} if action == "radio-add" else {"kind", "target"}
            if not required <= body.keys() or body.keys() - required - {"receive", "auto_reconnect"}:
                raise ValueError("Invalid request fields")
            body["target"] = ble_target(body["kind"], body["target"], device=self.device)
            if action == "radio-add":
                result = await self.fleet.add(**body)
            else:
                result = await self.fleet.connect(radio_id=request.query.get("radio"), **body)
            return web.json_response({"result": result}, headers=headers)
        except web.HTTPRequestEntityTooLarge:
            return web.json_response({"message": "MeshCore request exceeds size limit"}, status=413, headers=headers)
        except (ValueError, TypeError, KeyError, UnicodeDecodeError) as error:
            message = str(error) if isinstance(error, ValueError) else "Invalid MeshCore request"
            return web.json_response({"message": message}, status=400, headers=headers)
        except (ConnectionError, RuntimeError, OSError):
            return web.json_response({"message": "MeshCore operation unavailable; inspect connection status before retrying"}, status=503, headers=headers)

    def register(self, router):
        from meshchatnext.src.backend.meshcore_http import register_meshcore_routes
        definitions = web.RouteTableDef()
        register_meshcore_routes(definitions, self.owner)
        original = definitions[0].handler

        async def handle(request):
            action = request.match_info["action"]
            if request.method == "GET" and action == "bluetooth-devices":
                try:
                    devices = await bluetooth_devices(device=self.device)
                    return web.json_response({"result": devices}, headers={"Cache-Control": "no-store"})
                except ConnectionError as error:
                    return web.json_response({"message": str(error)}, status=503)
            if request.method == "GET" and action == "usb-devices":
                return web.json_response({"result": []}, headers={"Cache-Control": "no-store"})
            if request.method == "POST":
                if not self.device:
                    return web.json_response({"message": "Radios are disabled in the private simulator profile"}, status=403)
                if action in ("connect", "radio-add"):
                    return await self._select_radio(request, action)
                if action == "usb-permission":
                    return web.json_response({"message": "Use Bluetooth LE on iPhone or iPad"}, status=400)
            return await original(request)

        router.add_get("/api/v1/meshcore/{action}", handle)
        router.add_post("/api/v1/meshcore/{action}", handle)
