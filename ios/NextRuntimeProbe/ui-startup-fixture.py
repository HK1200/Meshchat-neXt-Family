"""Observe fresh startup in one owned simulator before XCTest asks AX for a tree.

Read-only, loopback-only test helper. Never launches/stops an app, changes a
profile, grants permission, returns session credentials, or targets a device.
"""
import argparse
import ctypes
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import TCPServer
import importlib.util
import json
import math
import os
import plistlib
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('normal_start', HERE/'prepare-simulator-app.py')
normal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(normal)
MAX_SECONDS = normal.MAX_SECONDS


def read_json(path, maximum):
    if not path.is_file() or path.stat().st_size > maximum:
        return None
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def native_process_path(pid):
    """Read the actual macOS executable, independently of argv[0]. Host tests only."""
    if sys.platform != 'darwin' or type(pid) is not int or not 0 < pid < 2**31:
        return None
    function = ctypes.CDLL('/usr/lib/libproc.dylib', use_errno=True).proc_pidpath
    function.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    function.restype = ctypes.c_int
    buffer = ctypes.create_string_buffer(4096)
    length = function(pid, buffer, len(buffer))
    if not 0 < length < len(buffer):
        return None
    return os.fsdecode(buffer.value)


def current_container(binding, *, lookup_timeout=5):
    """Resolve this owned app again after XCTest may have reinstalled it."""
    device = normal.owned(binding['inventory'], binding['simulator'])
    def checked(value):
        folder = Path(value)
        parts = [p.lower() for p in folder.parts]
        expected = ['coresimulator', 'devices', device, 'data', 'containers', 'data', 'application']
        if (not folder.is_absolute() or '..' in folder.parts or not any(
                parts[i:i+len(expected)] == expected and len(parts) == i+len(expected)+1
                for i in range(len(parts)))):
            raise ValueError('Only the owned simulator application data folder is allowed')
        return folder
    checked(binding['container'])
    if not 0 < lookup_timeout <= 5:
        raise ValueError('Current-container lookup requires a bounded deadline')
    # XCTest can replace the data container while CoreSimulator's control
    # service is busy launching the test host. Read only its bounded local
    # registration metadata first; repeated simctl requests must not compete
    # with the launch that this observer is waiting for.
    base = checked(binding['container']).parent
    lookup_deadline = time.monotonic() + lookup_timeout
    registered = []
    try:
        folders = list(base.iterdir())
        if len(folders) <= 512:
            for folder in folders:
                if time.monotonic() >= lookup_deadline:
                    break
                if folder.is_symlink() or not folder.is_dir():
                    continue
                metadata = folder/'.com.apple.mobile_container_manager.metadata.plist'
                if metadata.is_symlink() or not metadata.is_file():
                    continue
                with metadata.open('rb') as stream:
                    raw = stream.read(65_537)
                if not 0 < len(raw) <= 65_536:
                    continue
                try:
                    value = plistlib.loads(raw)
                except (ValueError, plistlib.InvalidFileException):
                    continue
                if isinstance(value, dict) and value.get('MCMMetadataIdentifier') == normal.BUNDLE:
                    registered.append(checked(folder))
    except OSError:
        pass
    if len(registered) == 1 and time.monotonic() < lookup_deadline:
        return registered[0]
    # Missing or ambiguous registration still needs the authoritative bounded
    # lookup. It never qualifies readiness by itself: the fresh runtime file,
    # actual kernel executable, painted page and authenticated backend follow.
    remaining = lookup_deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError('Owned simulator registration lookup exceeded its deadline')
    value = subprocess.check_output(
        ['xcrun', 'simctl', 'get_app_container', device, normal.BUNDLE, 'data'],
        text=True, timeout=remaining).strip()
    return checked(value)


def fresh_ready(binding, since, *, status=normal.fetch, executable=native_process_path,
                diagnostic=None, lookup_timeout=5):
    container_changed = None
    def condition(stage, **facts):
        if diagnostic is not None:
            diagnostic.clear()
            diagnostic.update(stage=stage, **facts)
            if container_changed is not None:
                diagnostic['data_container_changed_from_preflight'] = container_changed
    device = normal.owned(binding['inventory'], binding['simulator'])
    condition('current-owned-data-container')
    current = current_container(binding, lookup_timeout=lookup_timeout)
    container_changed = current != Path(binding['container'])
    folder = current/'Library/Application Support'
    info_file = folder/'next-runtime-info.json'
    render_file = folder/'next-interface-state.json'
    condition('fresh-runtime-file', present=info_file.is_file())
    if not info_file.is_file() or info_file.stat().st_mtime < since:
        return False
    info = read_json(info_file, 4096)
    entries = read_json(render_file, 32768)
    condition('bounded-runtime-session', valid_pid=isinstance(info, dict) and type(info.get('pid')) is int)
    if not isinstance(info, dict) or type(info.get('pid')) is not int or info['pid'] <= 0:
        return False
    origin, capability = normal.session(info, info['pid'])
    # Kernel process identity cannot be shortened or replaced through argv[0].
    # The executable must still be this exact app in this owned simulator.
    path = executable(info['pid'])
    normalized = path.lower() if isinstance(path, str) else ''
    own_device = '/coresimulator/devices/'+device+'/' in normalized
    own_bundle = normalized.endswith('/nextruntimeprobe.app/nextruntimeprobe')
    condition('owned-live-executable', found=bool(normalized),
              expected_simulator=own_device, expected_bundle=own_bundle)
    if not own_device or not own_bundle:
        return False
    condition('fresh-painted-page', render_records=len(entries) if isinstance(entries, list) else 0)
    if not isinstance(entries, list) or not normal.painted(entries, since):
        return False
    condition('authenticated-backend')
    ready = status(origin, capability)
    condition('ready' if ready else 'authenticated-backend', authenticated_status_200=bool(ready))
    return ready


def wait_ready(binding_file, since, *, clock=time.time, sleep=time.sleep,
               observe=fresh_ready, maximum=MAX_SECONDS):
    if type(since) not in (float, int) or not math.isfinite(since) or not 0 <= clock()-since <= maximum:
        raise ValueError('Readiness must belong to this fresh bounded launch')
    deadline = since + maximum
    while clock() < deadline:
        binding = read_json(binding_file, 65536)
        if isinstance(binding, dict):
            try:
                if observe(binding, since):
                    return True
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
        sleep(0.25)
    return False


class NumericLoopbackServer(ThreadingHTTPServer):
    def server_bind(self):
        # HTTPServer normally resolves its server name after binding. This
        # literal loopback fixture needs no DNS; hosted Mac lookups can stall.
        TCPServer.server_bind(self)
        self.server_name = '127.0.0.1'
        self.server_port = self.server_address[1]


def make_server(folder):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    token = secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_POST(self):
            if self.path != '/ready' or not hmac.compare_digest(self.headers.get('X-neXt-Fixture', ''), token):
                self.send_error(403); return
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if not 1 <= size <= 256:
                    raise ValueError('Invalid bounded request')
                value = json.loads(self.rfile.read(size))
                if set(value) != {'since', 'nonce'} or not isinstance(value['nonce'], str) or not re.fullmatch(r'[A-Fa-f0-9-]{36}', value['nonce']):
                    raise ValueError('Invalid launch request')
                diagnostic = {}
                def observe(binding, since):
                    try:
                        remaining = since + MAX_SECONDS - time.time()
                        if remaining <= 0:
                            return False
                        return fresh_ready(binding, since, diagnostic=diagnostic,
                                           lookup_timeout=min(5, remaining))
                    except (OSError, ValueError, subprocess.SubprocessError) as error:
                        diagnostic['error_kind'] = type(error).__name__
                        raise
                ready = wait_ready(folder/'binding.json', value['since'], observe=observe)
                report = dict(ready=ready, since=value['since'], nonce=value['nonce'], observed_at=time.time(), last_condition=diagnostic, physical_device_touched=False, permissions_changed=False, profiles_changed=False)
                (folder/(value['nonce']+'.json')).write_text(json.dumps(report)+'\n')
                body = json.dumps(dict(ready=ready, since=value['since'], nonce=value['nonce'])).encode()
                self.send_response(200 if ready else 504)
                self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
            except (OSError, ValueError, TypeError):
                self.send_error(400)
    server = NumericLoopbackServer(('127.0.0.1', 0), Handler)
    (folder/'fixture.json').write_text(json.dumps(dict(startupReadyPort=server.server_address[1], startupReadyToken=token))+'\n')
    os.chmod(folder/'fixture.json', 0o600)
    return server


def serve(folder):
    if sys.platform != 'darwin':
        raise ValueError('This fixture is only for an owned macOS simulator')
    with make_server(folder) as server:
        server.serve_forever()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    serve(args.folder)
