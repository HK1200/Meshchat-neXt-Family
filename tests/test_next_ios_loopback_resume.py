"""Real loopback sockets recover without replacing the application or its access key."""
import asyncio
from pathlib import Path
import socket
import sys

import pytest
from aiohttp import ClientSession, web

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ios/NextRuntimeProbe'))
from loopback_listener import ResumableListener


def test_reclaimed_listener_recovers_on_the_same_port_and_keeps_private_state():
    async def run():
        epoch = [0]
        retained = {"message": "private saved fixture", "session": "synthetic-session"}
        async def status(request):
            if request.headers.get("X-Session") != retained["session"]:
                raise web.HTTPForbidden()
            return web.json_response(retained)
        app = web.Application(); app.router.add_get('/status', status)
        runner = web.AppRunner(app); await runner.setup()
        listener = ResumableListener(runner, lambda: epoch[0])
        try:
            host, port = await listener.start()
            assert host == '127.0.0.1'
            endpoint = f'http://{host}:{port}/status'
            async with ClientSession() as client:
                async with client.get(endpoint, headers={'X-Session': retained['session']}) as response:
                    assert await response.json() == retained
                assert not await listener.recover()
                # Simulate a listener whose transport no longer accepts connections.
                listener.site._server.close(); await listener.site._server.wait_closed()
                with pytest.raises(OSError):
                    await asyncio.open_connection(host, port)
                epoch[0] += 1
                assert await listener.recover()
                assert listener.port == port
                async with client.get(endpoint, headers={'X-Session': retained['session']}) as response:
                    assert response.status == 200 and await response.json() == retained
                async with client.get(endpoint, headers={'X-Session': 'stale-token'}) as response:
                    assert response.status == 403
                assert not await listener.recover()
        finally:
            await runner.cleanup()
    asyncio.run(run())


def test_a_failed_resume_bind_can_retry_without_losing_its_requested_generation():
    async def run():
        epoch = [0]; app = web.Application(); runner = web.AppRunner(app)
        await runner.setup(); listener = ResumableListener(runner, lambda: epoch[0])
        blocker = socket.socket(); blocker.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            host, port = await listener.start()
            await listener.site.stop(); listener.site = None
            blocker.bind((host, port)); blocker.listen()
            epoch[0] = 1
            with pytest.raises(OSError): await listener.recover()
            assert listener.seen == 0 and listener.port == port
            blocker.close()
            assert await listener.recover()
            reader, writer = await asyncio.open_connection(host, port)
            writer.close(); await writer.wait_closed()
            assert listener.seen == 1
        finally:
            blocker.close(); await runner.cleanup()
    asyncio.run(run())


def test_repeated_resume_does_not_accumulate_listeners_or_file_descriptors():
    async def run():
        epoch = [0]; runner = web.AppRunner(web.Application()); await runner.setup()
        listener = ResumableListener(runner, lambda: epoch[0])
        try:
            await listener.start()
            baseline = len(list(Path('/proc/self/fd').iterdir())) if Path('/proc/self/fd').exists() else None
            for _ in range(25):
                epoch[0] += 1
                assert await listener.recover()
                assert len(runner.addresses) == 1
                assert runner.addresses[0] == ('127.0.0.1', listener.port)
            if baseline is not None:
                assert len(list(Path('/proc/self/fd').iterdir())) <= baseline + 1
        finally:
            await runner.cleanup()
    asyncio.run(run())


def test_private_recovery_rotates_port_and_credentials_with_old_port_occupied(tmp_path):
    from runtime_access import RuntimeAccess, HEADER, COOKIE
    import json
    from types import SimpleNamespace

    async def run():
        epoch = [0]
        runner = web.AppRunner(web.Application())
        await runner.setup()
        listener = ResumableListener(runner, lambda: epoch[0])
        first = RuntimeAccess(tmp_path)
        replacement = RuntimeAccess(tmp_path)
        with socket.socket() as blocker:
            try:
                host, old = await listener.start()
                first.write_info(f"http://{host}:{old}", generation=0)
                await listener.site.stop()
                listener.site = None
                blocker.bind((host, old))
                blocker.listen()
                epoch[0] = 1

                def publish(host, port, generation):
                    assert port != old
                    assert (host, port) in runner.addresses
                    replacement.write_info(f"http://{host}:{port}", generation=generation)

                assert await listener.recover_private(publish)
                assert listener.port != old
                assert not await listener.recover_private(publish)
                info = json.loads(first.path.read_text())
                assert info["origin"] == f"http://127.0.0.1:{listener.port}"
                assert info["generation"] == 1
                assert info["capability"] == replacement.capability != first.capability
                assert not replacement.allowed(SimpleNamespace(headers={HEADER: first.capability}, cookies={}))
                assert not replacement.allowed(SimpleNamespace(headers={}, cookies={COOKIE: first.capability}))
                epoch[0] = 2
                def fail(*args):
                    raise OSError("synthetic metadata failure")
                with pytest.raises(OSError):
                    await listener.recover_private(fail)
                assert listener.seen == 1
                assert runner.addresses == [(host, listener.port)]
                assert json.loads(first.path.read_text()) == info
            finally:
                await runner.cleanup()
    asyncio.run(run())


def test_private_listener_publication_order_and_failed_bind_retry(monkeypatch):
    from types import SimpleNamespace
    epoch = [0]
    events = []
    ports = iter([50000, 50001, 50002])

    class Candidate:
        def __init__(self, runner, host, port):
            assert (host, port) == ("127.0.0.1", 0)
            self.bound = next(ports)
            self._server = SimpleNamespace(sockets=[self])

        def getsockname(self):
            return ("127.0.0.1", self.bound)

        async def start(self):
            events.append(("start", self.bound))

        async def stop(self):
            events.append(("stop", self.bound))

    async def run():
        listener = ResumableListener(object(), lambda: epoch[0])
        listener.port = 50000
        epoch[0] += 1

        def publish(host, port, generation):
            assert generation == 1
            assert listener.seen == 0
            events.append(("published", port))

        with pytest.raises(OSError):
            await listener.recover_private(publish)
        assert listener.seen == 0
        def fail(*args):
            raise OSError("publish failure")
        with pytest.raises(OSError):
            await listener.recover_private(fail)
        assert listener.seen == 0 and listener.port == 50000
        assert await listener.recover_private(publish)
        assert listener.port == 50002 and listener.seen == 1
        assert events == [("start", 50000), ("stop", 50000), ("start", 50001),
                          ("stop", 50001), ("start", 50002), ("published", 50002)]

    monkeypatch.setattr(web, "TCPSite", Candidate)
    asyncio.run(run())


def test_private_inbox_survives_failed_publication_and_credential_rotation(tmp_path):
    """Exercise real HTTP on both generations with a private, in-memory inbox."""
    import json
    from runtime_access import RuntimeAccess, HEADER, COOKIE

    async def run():
        generation = [0]
        active = RuntimeAccess(tmp_path)
        history = [{"id": "owned-fixture", "read": False}]

        async def unread(request):
            if not active.allowed(request):
                raise web.HTTPUnauthorized()
            return web.json_response({"messages": history})

        app = web.Application()
        app.router.add_get("/api/v1/preview/unread-messages", unread)
        runner = web.AppRunner(app)
        await runner.setup()
        listener = ResumableListener(runner, lambda: generation[0])
        try:
            host, original_port = await listener.start()
            first = f"http://{host}:{original_port}"
            active.write_info(first, generation=0)
            previous = active.capability
            generation[0] += 1

            def publish(host, port, current):
                nonlocal active
                replacement = RuntimeAccess(tmp_path)
                replacement.write_info(f"http://{host}:{port}", generation=current)
                active = replacement

            def unavailable(*_):
                raise OSError("Temporary publication failure")

            with pytest.raises(OSError, match="Temporary publication failure"):
                await listener.recover_private(unavailable)
            assert json.loads(active.path.read_text())["origin"] == first
            assert active.capability == previous
            assert await listener.recover_private(publish)
            metadata = json.loads(active.path.read_text())
            assert metadata["generation"] == 1
            assert metadata["origin"] != first
            assert runner.addresses == [(host, listener.port)]
            endpoint = metadata["origin"] + "/api/v1/preview/unread-messages"
            async with ClientSession() as client:
                for headers in ({}, {HEADER: previous}, {"Cookie": f"{COOKIE}={previous}"}):
                    async with client.get(endpoint, headers=headers) as response:
                        assert response.status == 401
                async with client.get(endpoint, headers={HEADER: metadata["capability"]}) as response:
                    assert response.status == 200
                    assert await response.json() == {"messages": history}
        finally:
            await runner.cleanup()

    asyncio.run(run())
