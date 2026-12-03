# SPDX-License-Identifier: 0BSD
"""Explicit static Nomad hosting on the app's existing Reticulum stack.

Uses the released page/file protocol and confinement checks. Nodes are loaded
stopped, and dynamic executable pages are neither run nor exposed as source.
"""
import json
import os
from pathlib import Path
import stat
import uuid

from meshchatnext.src.backend.page_node import PageNode, normalize_announce_interval_seconds, resolve_persisted_announce_interval
from meshchatnext.src.backend.page_node_manager import PageNodeManager


def _node_id(value):
    if not isinstance(value, str):
        return False
    try:
        return str(uuid.UUID(value)) == value
    except ValueError:
        return False


def _name(value):
    if not isinstance(value, str):
        raise ValueError('Enter a page-node name')
    text = value.strip()
    if not text or any(ord(c) < 32 or ord(c) == 127 for c in text) or len(text.encode('utf-8')) > 64:
        raise ValueError('Use a page-node name of at most 64 UTF-8 bytes')
    return text


class StaticPageNode(PageNode):
    def _check_layout(self):
        for value in [self.base_dir, self.pages_dir, self.files_dir, self.media_cache_dir]:
            try:
                info = os.lstat(value)
            except FileNotFoundError:
                continue
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
                raise ValueError('Page-node storage is not a private directory')

        for value in [self.identity_path, os.path.join(self.base_dir, 'config.json')]:
            try: info = os.lstat(value)
            except FileNotFoundError: continue
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
                raise ValueError('Page-node identity or settings are not private regular files')

    def setup(self):
        self._check_layout()
        return super().setup()

    def set_executable_pages_enabled(self, enabled):
        if enabled:
            raise ValueError('Executable pages require the desktop app. iOS can host static pages and files.')
        return super().set_executable_pages_enabled(False)

    def set_page_executable(self, name, enabled):
        if enabled:
            raise ValueError('Executable pages require the desktop app. Save this as a static page instead.')
        return super().set_page_executable(name, False)

    def add_page(self, name, content, executable=None):
        self._check_layout()
        if executable:
            raise ValueError('Executable pages require the desktop app. Save this as a static page instead.')
        if not isinstance(content, (str, bytes)):
            raise ValueError('Page content must be text or bytes')
        return super().add_page(name, content, executable=executable)

    def add_file(self, name, data):
        self._check_layout()
        if not isinstance(data, (str, bytes)):
            raise ValueError('File content must be bytes')
        return super().add_file(name, data)

    def _should_execute_page(self, page_path):
        return False

    def _read_static_page_bytes(self, page_path):
        self._check_layout()
        # Do not publish a restored executable page's source as static text.
        if self._is_page_marked_executable(page_path):
            raise ValueError('Executable pages are unavailable on iOS')
        return super()._read_static_page_bytes(page_path)

    def get_status(self):
        self._check_layout()
        result = super().get_status()
        result.update(executable_pages_supported=False, starts_automatically=False)
        return result


class StaticPageNodeManager(PageNodeManager):
    maximum_nodes = 32

    def __init__(self, storage_dir, on_announce=None):
        root = Path(storage_dir) / 'page_nodes'
        if root.exists() or root.is_symlink():
            info = root.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
                raise ValueError('Page-node storage is not a private directory')
        super().__init__(str(storage_dir), on_announce=on_announce)
        self.load_errors = 0

    def create_node(self, name, node_id=None, announce_enabled=True,
                    announce_interval_seconds=None, executable_pages_enabled=False):
        name = _name(name)
        if type(announce_enabled) is not bool or type(executable_pages_enabled) is not bool:
            raise ValueError('Page-node settings must use true or false')
        if executable_pages_enabled:
            raise ValueError('Executable pages require the desktop app. iOS can host static pages and files.')
        if len(self.nodes) >= self.maximum_nodes:
            raise ValueError('Remove an unused page node before adding another')
        identifier = str(uuid.uuid4()) if node_id is None else node_id
        if not _node_id(identifier):
            raise ValueError('Invalid page-node identifier')
        base = Path(self.storage_dir) / identifier
        if os.path.lexists(base) or identifier in self.nodes:
            raise ValueError('That page node already exists')
        base.mkdir(mode=0o700)
        try:
            node = StaticPageNode(identifier, name, str(base), announce_enabled=announce_enabled,
                announce_interval_seconds=normalize_announce_interval_seconds(announce_interval_seconds),
                executable_pages_enabled=False, on_announce=self.on_announce)
            node.save_config()
        except BaseException:
            # A failed create owns this new directory only; never touch an old node.
            import shutil
            shutil.rmtree(base)
            raise
        self.nodes[identifier] = node
        return node

    def load_nodes(self):
        for base in sorted(Path(self.storage_dir).iterdir()):
            if not _node_id(base.name) or base.name in self.nodes:
                continue
            try:
                if len(self.nodes) >= self.maximum_nodes:
                    raise ValueError('Too many saved page nodes')
                info = base.lstat()
                if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
                    raise ValueError('Invalid saved page-node directory')
                file = os.open(base / 'config.json', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                with os.fdopen(file, 'rb') as stream:
                    info = os.fstat(stream.fileno())
                    if not stat.S_ISREG(info.st_mode) or info.st_size > 65_536:
                        raise ValueError('Invalid saved page-node settings')
                    config = json.loads(stream.read(65_537))
                if not isinstance(config, dict) or config.get('node_id') != base.name:
                    raise ValueError('Saved page-node identity does not match its directory')
                enabled = config.get('announce_enabled', True)
                if type(enabled) is not bool:
                    raise ValueError('Invalid announce setting')
                node = StaticPageNode(base.name, _name(config.get('name')), str(base),
                    announce_enabled=enabled,
                    announce_interval_seconds=normalize_announce_interval_seconds(resolve_persisted_announce_interval(config)),
                    executable_pages_enabled=False, executable_page_names=config.get('executable_page_names'),
                    on_announce=self.on_announce)
                node._check_layout()
                self.nodes[base.name] = node
            except (OSError, ValueError, TypeError, UnicodeError):
                self.load_errors += 1
                # Invalid/unavailable saved data is kept for recovery.

    def get_node(self, identifier):
        return self.nodes.get(identifier) if _node_id(identifier) else None

    def rename_node(self, identifier, name):
        return super().rename_node(identifier, _name(name))
