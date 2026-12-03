# SPDX-License-Identifier: 0BSD
"""Real static bytes and per-socket grants through the released browser hooks."""
import asyncio
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ios/NextRuntimeProbe'))
from nomad_runtime import NomadRuntime

ADDRESS = bytes.fromhex('a1' * 16)
OTHER = bytes.fromhex('b2' * 16)

class Client: pass


def fixture(folder):
    runtime = NomadRuntime(folder, SimpleNamespace(source=SimpleNamespace(identity=None), reticulum=None), lambda _: False, lambda _: None, {})
    saved = runtime.page_node_manager.create_node('Private local page', announce_enabled=False)
    saved.add_page('index.mu', 'Local café 🌲\n[:/file/visible.png]')
    saved.add_file('visible.png', b'public image')
    saved.add_file('other.png', b'other public file')
    # The protocol test owns a real RNS destination. These direct hook checks
    # exercise actual disk reads without starting any transport in pytest.
    node = SimpleNamespace(running=True, destination=SimpleNamespace(hash=ADDRESS),
        serve_page_content=saved.serve_page_content, read_hosted_file=saved.read_hosted_file,
        serve_media=saved.serve_media)
    node.teardown = lambda: setattr(node, 'running', False)
    runtime.page_node_manager.nodes[saved.node_id] = node
    return runtime, node


def test_local_shortcuts_match_standard_paths_and_fail_closed_for_other_nodes(tmp_path):
    async def check():
        runtime, node = fixture(tmp_path)
        try:
            assert runtime._has_running_local_page_node(ADDRESS)
            assert not runtime._has_running_local_page_node(OTHER)
            for address in (None, 'bad', b'bad'):
                assert runtime._try_serve_local_page_node(address, '/page/index.mu') is None
            expected = 'Local café 🌲\n[:/file/visible.png]'
            for path in ('/page/index.mu', ADDRESS.hex() + ':/page/index.mu'):
                assert runtime._try_serve_local_page_node(ADDRESS, path) == expected
            for path in ('/index.mu', '/page/../../secret', '/page/sub/index.mu', '/page/sub\\index.mu', None):
                assert runtime._try_serve_local_page_node(ADDRESS, path) is None
            for path in ('/file/visible.png', ADDRESS.hex() + ':/file/visible.png'):
                assert runtime._try_serve_local_page_node_file(ADDRESS, path) == ('visible.png', b'public image')
            for path in ('/visible.png', '/file/../visible.png', '/file/sub/visible.png', '/file/sub\\visible.png'):
                assert runtime._try_serve_local_page_node_file(ADDRESS, path) is None
            node.running = False
            assert not runtime._has_running_local_page_node(ADDRESS)
            assert runtime._try_serve_local_page_node(ADDRESS, '/page/index.mu') is None
        finally: await runtime.close()
    asyncio.run(check())


def test_inline_image_grant_is_bound_to_real_socket_node_page_and_reference(tmp_path):
    async def check():
        runtime, _ = fixture(tmp_path)
        owner, stranger = Client(), Client()
        page = '/page/index.mu'
        def read(client=owner, path='/file/visible.png', source=page):
            return runtime._try_serve_local_page_node_file(ADDRESS, path, client=client, page_path=source, request_data={'image_id': 'image'})
        try:
            assert read() is None
            # Released handlers register with one proxy and download the image
            # using another; both proxies must share the same actual socket.
            runtime._register_page_file_grant(SimpleNamespace(owner=owner), ADDRESS, page,
                '[:/file/visible.png] [' + OTHER.hex() + ':/file/other.png]')
            assert read(client=SimpleNamespace(owner=owner)) == ('visible.png', b'public image')
            assert read(client=stranger) is None
            assert read(path='/file/other.png') is None
            assert read(source='/page/other.mu') is None
            assert runtime._check_page_file_grant(owner, OTHER, page, '/file/visible.png') is False
            assert read(path=ADDRESS.hex() + ':/file/visible.png', source=ADDRESS.hex() + ':' + page) == ('visible.png', b'public image')
            runtime.disconnect(owner)
            assert read() is None and not runtime._page_file_grants
        finally: await runtime.close()
    asyncio.run(check())


def test_grants_expire_and_replacing_a_page_revokes_its_old_image_references(tmp_path):
    async def check():
        runtime, _ = fixture(tmp_path); client = Client(); page = '/page/index.mu'
        try:
            runtime._register_page_file_grant(client, ADDRESS, page, '[:/file/visible.png]')
            assert runtime._check_page_file_grant(client, ADDRESS, page, '/file/visible.png')
            runtime._register_page_file_grant(client, ADDRESS, page, 'No images now')
            assert not runtime._check_page_file_grant(client, ADDRESS, page, '/file/visible.png')
            runtime._register_page_file_grant(client, ADDRESS, page, '[:/file/visible.png]', ttl=-1)
            assert not runtime._check_page_file_grant(client, ADDRESS, page, '/file/visible.png')
            assert not runtime._page_file_grants
        finally: await runtime.close()
    asyncio.run(check())


def test_repeated_clients_and_untrusted_page_links_cannot_grow_grants_without_bound(tmp_path):
    async def check():
        runtime, _ = fixture(tmp_path)
        try:
            for _ in range(600):
                runtime._register_page_file_grant(Client(), ADDRESS, '/page/index.mu', '[:/file/visible.png]')
            assert len(runtime._page_file_grants) == 512
            owner = Client()
            runtime._register_page_file_grant(owner, ADDRESS, '/page/index.mu',
                ' '.join('[:/file/x' + str(i) + '.png]' for i in range(400)))
            assert len(next(reversed(runtime._page_file_grants.values()))[1]) == 256
        finally: await runtime.close()
        assert not runtime._page_file_grants
    asyncio.run(check())
