# SPDX-License-Identifier: 0BSD
"""Private management keys and bounded standard Reticulum read-only requests."""
import asyncio
import contextlib
import os
from pathlib import Path
import re
import secrets
import stat
import threading

import RNS


class RemoteDiagnosticsError(RuntimeError):
    pass


class ManagementIdentities:
    PREFIX = 'ios-management:'
    NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z')
    LIMIT = 64

    def __init__(self, root):
        self.root = Path(root) / 'mobile-management-identities'
        self.lock = threading.RLock()

    def directory(self):
        self.root.mkdir(mode=0o700, exist_ok=True)
        return os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)

    def name(self, value):
        if not isinstance(value, str) or not self.NAME.fullmatch(value):
            raise ValueError('Identity name must be 1–64 letters, digits, dots, underscores or hyphens')
        # Keep the filesystem boundary a direct basename independently of
        # the stricter display-name validation above.
        return os.path.basename(value)

    def load_at(self, directory, name):
        requested = self.name(name)
        # A request selects an existing directory entry, never a filesystem
        # path. Keep this boundary independent of the display-name validator.
        # listdir returns direct children only; O_NOFOLLOW and fstat below
        # still reject symlink/hardlink substitution before the key is read.
        saved = next((entry for entry in os.listdir(directory) if entry == requested), None)
        if saved is None:
            raise FileNotFoundError('The selected management identity is not saved')
        file = os.open(saved, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=directory)
        try:
            info = os.fstat(file)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size != 64:
                raise ValueError('The saved management identity is invalid; keep the file for recovery')
            data = os.read(file, 65)
            if len(data) != 64:
                raise ValueError('The saved management identity could not be read')
            identity = RNS.Identity(create_keys=False)
            identity.load_private_key(data)
            if identity.get_private_key() != data:
                raise ValueError('The saved management identity could not be verified')
            return identity
        finally:
            os.close(file)

    def info(self, name, identity):
        return dict(name=name, path=self.PREFIX + name, hash=identity.hash.hex())

    def list(self):
        with self.lock:
            directory = self.directory()
            try:
                names = sorted(name for name in os.listdir(directory) if not name.startswith('.pending-'))
                if len(names) > self.LIMIT:
                    raise ValueError('Too many saved management identities')
                return [self.info(name, self.load_at(directory, name)) for name in names]
            finally:
                os.close(directory)

    def create(self, name):
        name = self.name(name)
        with self.lock:
            directory = self.directory()
            try:
                if len(os.listdir(directory)) >= self.LIMIT:
                    raise ValueError('At most 64 management identities can be saved')
                identity = RNS.Identity()
                temporary = '.pending-' + secrets.token_hex(16)
                file = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                               0o600, dir_fd=directory)
                try:
                    data = identity.get_private_key()
                    while data:
                        written = os.write(file, data)
                        if written <= 0:
                            raise OSError('Could not save the management identity')
                        data = data[written:]
                    os.fsync(file)
                    # Publish only a complete durable key, without replacing
                    # any existing key even if another process created it.
                    os.link(temporary, name, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
                finally:
                    os.close(file)
                    os.unlink(temporary, dir_fd=directory)
                os.fsync(directory)
                return self.info(name, self.load_at(directory, name))
            finally:
                os.close(directory)

    def resolve(self, *, path=None, name=None):
        if path:
            if not isinstance(path, str) or not path.startswith(self.PREFIX):
                raise ValueError('Select a saved iOS management identity')
            selected = self.name(path[len(self.PREFIX):])
            if name and name != selected:
                raise ValueError('Management identity selections do not match')
        else:
            selected = self.name(name)
        with self.lock:
            directory = self.directory()
            try:
                return self.load_at(directory, selected)
            finally:
                os.close(directory)


class RemoteDiagnostics:
    def __init__(self, blocked, prepare_request):
        self.blocked, self.prepare_request = blocked, prepare_request
        self.slots = asyncio.Semaphore(2)
        self.pending = set()
        self.closed = False

    async def close(self):
        self.closed = True
        tasks = tuple(self.pending)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def request(self, remote, identity, path, data, timeout, *, cancelled=None):
        # Only these authenticated, read-only rnstatus/rnpath protocol requests
        # are exposed. No remote drop, blacklist, config or shell actions.
        valid = path == '/status' and len(data) == 1 and type(data[0]) is bool
        valid |= path == '/path' and (data == ['rates', None] or
                 len(data) == 3 and data[:2] == ['table', None] and
                 (data[2] is None or type(data[2]) is int and 0 <= data[2] <= 128))
        if not valid or not re.fullmatch('[a-f0-9]{32}', remote):
            raise ValueError('Invalid remote diagnostics request')
        if type(timeout) not in (int, float) or not 1 <= timeout <= 600:
            raise ValueError('Choose a timeout from 1 to 600 seconds')
        destination_hash = RNS.Destination.hash_from_name_and_identity('rnstransport.remote.management', bytes.fromhex(remote))
        task = asyncio.current_task()
        self.pending.add(task)
        acquired = False
        link = None
        future = None
        def guard():
            if cancelled is not None and cancelled():
                raise asyncio.CancelledError()
            if self.closed:
                raise RemoteDiagnosticsError('Remote diagnostics are stopping')
            if self.blocked(remote) or self.blocked(destination_hash.hex()):
                raise ValueError('This remote destination is blocked')
        try:
            await self.slots.acquire()
            acquired = True
            guard()
            loop = asyncio.get_running_loop()
            deadline = loop.time() + timeout
            if not RNS.Transport.has_path(destination_hash):
                self.prepare_request(destination_hash)
            while not RNS.Transport.has_path(destination_hash):
                guard()
                if loop.time() >= deadline:
                    raise TimeoutError('No path to the remote transport within the selected timeout')
                await asyncio.sleep(min(.1, max(0, deadline - loop.time())))
            guard()
            remote_identity = RNS.Identity.recall(destination_hash)
            if remote_identity is None:
                raise RemoteDiagnosticsError('Receive a verified announce for the remote transport first')
            destination = RNS.Destination(remote_identity, RNS.Destination.OUT, RNS.Destination.SINGLE,
                                          'rnstransport', 'remote', 'management')
            if destination.hash != destination_hash:
                raise ValueError('The remote transport identity does not match')
            future = loop.create_future()
            def fail(error):
                if not future.done():
                    future.set_exception(error)
            def dispatch(function, *args):
                with contextlib.suppress(RuntimeError):
                    loop.call_soon_threadsafe(function, *args)
            def response(receipt):
                if not future.done():
                    try:
                        guard()
                        future.set_result(receipt.response)
                    except asyncio.CancelledError:
                        future.cancel()
                    except Exception as error:
                        fail(error)
            def established(value):
                if future.done():
                    return
                try:
                    guard()
                    remaining = deadline - loop.time()
                    if remaining <= 0:
                        raise TimeoutError('Remote management setup timed out')
                    value.identify(identity)
                    value.request(path, data=data, timeout=remaining, max_response_size=1_048_576,
                                  response_callback=lambda receipt: dispatch(response, receipt),
                                  failed_callback=lambda receipt: dispatch(fail, RemoteDiagnosticsError(
                                      'The remote query was not confirmed; check its connection and allowed management identities')))
                except asyncio.CancelledError:
                    future.cancel()
                except Exception as error:
                    fail(error)
            link = RNS.Link(destination, established_callback=lambda value: dispatch(established, value),
                            closed_callback=lambda value: dispatch(fail, RemoteDiagnosticsError('The remote management link closed; retry after checking the remote connection')))
            while True:
                guard()
                remaining = deadline - loop.time()
                if remaining <= 0:
                    raise TimeoutError('Remote management request timed out')
                try:
                    return await asyncio.wait_for(asyncio.shield(future), min(.1, remaining))
                except asyncio.TimeoutError:
                    if future.done():
                        return future.result()
        finally:
            if future is not None:
                if not future.done():
                    future.cancel()
                elif not future.cancelled():
                    future.exception()
            if link is not None:
                with contextlib.suppress(Exception):
                    link.teardown()
            if acquired:
                self.slots.release()
            self.pending.discard(task)
