"""Observe fresh startup in one owned simulator before XCTest asks AX for a tree.

Read-only, loopback-only test helper. Never launches/stops an app, changes a
profile, grants permission, returns session credentials, or targets a device.
"""
import argparse
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import TCPServer
import importlib.util
import json
import math
import os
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


def fresh_ready(binding, since, *, status=normal.fetch, process=subprocess.run):
    device = normal.owned(binding['inventory'], binding['simulator'])
    folder = Path(binding['container'])/'Library/Application Support'
    parts = [p.lower() for p in folder.parts]
    if not any(parts[i:i+3] == ['coresimulator', 'devices', device] for i in range(len(parts)-2)):
        raise ValueError('Only the owned simulator data folder is allowed')
    info_file = folder/'next-runtime-info.json'
    render_file = folder/'next-interface-state.json'
    if not info_file.is_file() or info_file.stat().st_mtime < since:
        return False
    info = read_json(info_file, 4096)
    entries = read_json(render_file, 32768)
    if not isinstance(info, dict) or type(info.get('pid')) is not int or info['pid'] <= 0:
        return False
    origin, capability = normal.session(info, info['pid'])
    # A stale PID/paint from the previous launch cannot qualify the new one.
    running = process(['ps', '-p', str(info['pid']), '-o', 'command='], capture_output=True,
                      text=True, timeout=5, check=False)
    executable = running.stdout.strip().lower()
    if running.returncode or '/coresimulator/devices/'+device+'/' not in executable or not re.search(r'/nextruntimeprobe\.app/nextruntimeprobe(?:\s|$)', executable):
        return False
    if not isinstance(entries, list) or not normal.painted(entries, since):
        return False
    return status(origin, capability)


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
                ready = wait_ready(folder/'binding.json', value['since'])
                report = dict(ready=ready, since=value['since'], nonce=value['nonce'], observed_at=time.time(), physical_device_touched=False, permissions_changed=False, profiles_changed=False)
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
