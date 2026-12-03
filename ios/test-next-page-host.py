# SPDX-License-Identifier: 0BSD
"""Public static content uses the standard host without exposing executable source."""
import importlib.util
import json
from pathlib import Path
import uuid

import pytest

SPEC = importlib.util.spec_from_file_location('next_ios_page_host', Path(__file__).resolve().parents[1] / 'ios/NextRuntimeProbe/page_host.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def manager(tmp_path, **options):
    return MODULE.StaticPageNodeManager(tmp_path / 'hosting', **options)


def test_standard_page_and_file_bytes_survive_restart_without_autostart(tmp_path):
    announces = []
    first = manager(tmp_path, on_announce=announces.append)
    node = first.create_node('Private static test', announce_enabled=False)
    node.add_page('index.mu', 'Hello 🌲 café')
    node.add_file('sample.txt', b'exact private file bytes')
    assert node.serve_page_content('index.mu') == 'Hello 🌲 café'.encode()
    assert node.read_hosted_file('sample.txt') == ('sample.txt', b'exact private file bytes')
    assert not node.running and node.get_status()['executable_pages_supported'] is False
    reopened = manager(tmp_path, on_announce=announces.append)
    reopened.load_nodes()
    saved = reopened.get_node(node.node_id)
    assert saved.serve_page_content('index.mu') == 'Hello 🌲 café'.encode()
    assert saved.read_hosted_file('sample.txt') == ('sample.txt', b'exact private file bytes')
    assert not saved.running and saved.destination is None and announces == []


def test_executable_opt_in_is_rejected_before_writing_any_page(tmp_path, monkeypatch):
    monkeypatch.setattr('subprocess.run', lambda *a, **k: pytest.fail('iOS must not run page scripts'))
    value = manager(tmp_path)
    node = value.create_node('Static', announce_enabled=False)
    node.add_page('index.mu', 'keep existing page')
    with pytest.raises(ValueError): node.add_page('index.mu', 'changed', executable=True)
    with pytest.raises(ValueError): value.set_executable_pages_enabled(node.node_id, True)
    with pytest.raises(ValueError): value.create_node('Dynamic', executable_pages_enabled=True)
    assert node.serve_page_content('index.mu') == b'keep existing page'
    assert len(value.nodes) == 1


def test_restored_desktop_script_is_neither_run_nor_disclosed_as_source(tmp_path, monkeypatch):
    value = manager(tmp_path)
    node = value.create_node('Restored desktop node', announce_enabled=False)
    node.add_page('private.mu', 'private script source, not a public response')
    config = Path(node.base_dir) / 'config.json'
    payload = json.loads(config.read_text())
    payload.update(executable_pages_enabled=True, executable_page_names=['private.mu'])
    config.write_text(json.dumps(payload)); original = config.read_bytes()
    monkeypatch.setattr('subprocess.run', lambda *a, **k: pytest.fail('A restored script must not execute'))
    reopened = manager(tmp_path); reopened.load_nodes()
    restored = reopened.get_node(node.node_id)
    assert restored is not None and not restored.executable_pages_enabled
    assert restored.serve_page_content('private.mu') is None
    assert restored.get_page_content('private.mu') == 'private script source, not a public response'
    assert config.read_bytes() == original
    restored.set_page_executable('private.mu', False)
    assert restored.serve_page_content('private.mu') == b'private script source, not a public response'


@pytest.mark.parametrize('name', ['', 'bad\nname', 'x' * 65, 12, None, '\ud800'])
def test_invalid_names_do_not_create_a_node(tmp_path, name):
    value = manager(tmp_path)
    with pytest.raises(ValueError): value.create_node(name)
    assert not value.nodes and list(Path(value.storage_dir).iterdir()) == []


def test_renaming_keeps_content_and_rejects_invalid_names(tmp_path):
    value = manager(tmp_path); node = value.create_node('Original')
    node.add_page('index.mu', 'keep content')
    value.rename_node(node.node_id, 'Café node')
    assert node.name == 'Café node'
    with pytest.raises(ValueError): value.rename_node(node.node_id, 'bad\nname')
    assert node.name == 'Café node' and node.serve_page_content('index.mu') == b'keep content'


def test_existing_node_identifier_cannot_be_recreated_or_overwritten(tmp_path):
    value = manager(tmp_path); node = value.create_node('Original')
    original = (Path(node.base_dir) / 'config.json').read_bytes()
    for name in [node.node_id, '../escape', 'bad', True]:
        with pytest.raises(ValueError): value.create_node('Replacement', node_id=name)
    assert (Path(node.base_dir) / 'config.json').read_bytes() == original
    assert value.get_node('../escape') is None and value.get_node({}) is None


def test_failed_create_cleans_only_its_new_directory(tmp_path, monkeypatch):
    value = manager(tmp_path); node = value.create_node('Original')
    original = (Path(node.base_dir) / 'config.json').read_bytes()
    def failed(_): raise OSError('synthetic disk failure')
    monkeypatch.setattr(MODULE.StaticPageNode, 'save_config', failed)
    with pytest.raises(OSError): value.create_node('Failed')
    assert list(Path(value.storage_dir).iterdir()) == [Path(node.base_dir)]
    assert (Path(node.base_dir) / 'config.json').read_bytes() == original


def test_symbolic_storage_root_is_rejected_without_touching_its_target(tmp_path):
    folder = tmp_path / 'hosting'; folder.mkdir()
    outside = tmp_path / 'outside'; outside.mkdir(); (outside / 'keep').write_bytes(b'unchanged')
    (folder / 'page_nodes').symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError): MODULE.StaticPageNodeManager(folder)
    assert (outside / 'keep').read_bytes() == b'unchanged'


def test_symbolic_config_and_mismatched_id_are_kept_but_never_loaded(tmp_path):
    value = manager(tmp_path); node = value.create_node('Saved')
    base = Path(node.base_dir); config = base / 'config.json'
    outside = tmp_path / 'outside.json'; outside.write_bytes(config.read_bytes()); config.unlink(); config.symlink_to(outside)
    another = Path(value.storage_dir) / str(uuid.uuid4()); another.mkdir()
    (another / 'config.json').write_text(json.dumps({'node_id': str(uuid.uuid4()), 'name': 'Mismatch'}))
    reopened = manager(tmp_path); reopened.load_nodes()
    assert not reopened.nodes and reopened.load_errors == 2
    assert config.is_symlink() and (another / 'config.json').exists()
    assert json.loads(outside.read_text())['name'] == 'Saved'


def test_symbolic_content_directory_cannot_start_or_publish_outside_data(tmp_path, monkeypatch):
    value = manager(tmp_path); node = value.create_node('Saved')
    outside = tmp_path / 'outside'; outside.mkdir(); (outside / 'secret.mu').write_text('private outside data')
    Path(node.pages_dir).symlink_to(outside, target_is_directory=True)
    monkeypatch.setattr(MODULE.PageNode, 'setup', lambda _: pytest.fail('Unsafe layout must be rejected before RNS setup'))
    with pytest.raises(ValueError): node.setup()
    with pytest.raises(ValueError): node.add_page('secret.mu', 'overwritten')
    assert (outside / 'secret.mu').read_text() == 'private outside data'
    assert node.serve_page_content('secret.mu') is None


def test_standard_name_confinement_never_changes_outside_files(tmp_path):
    value = manager(tmp_path); node = value.create_node('Saved')
    outside = tmp_path / 'outside'; outside.write_bytes(b'keep outside')
    saved_page = node.add_page('../../outside', 'explicit page upload')
    assert saved_page == 'outside.mu' and node.serve_page_content(saved_page) == b'explicit page upload'
    saved = node.add_file('../../outside', b'explicit upload')
    assert saved == 'outside' and node.read_hosted_file(saved) == ('outside', b'explicit upload')
    assert node.read_hosted_file('../../outside') == ('outside', b'explicit upload')
    assert outside.read_bytes() == b'keep outside'


def test_symbolic_identity_cannot_be_read_or_overwritten_during_start(tmp_path, monkeypatch):
    value = manager(tmp_path); node = value.create_node('Saved')
    outside = tmp_path / 'private-identity'; outside.write_bytes(b'x' * 64)
    Path(node.identity_path).symlink_to(outside)
    monkeypatch.setattr(MODULE.PageNode, 'setup', lambda _: pytest.fail('Unsafe identity must be rejected before RNS setup'))
    with pytest.raises(ValueError): node.setup()
    assert outside.read_bytes() == b'x' * 64 and Path(node.identity_path).is_symlink()
