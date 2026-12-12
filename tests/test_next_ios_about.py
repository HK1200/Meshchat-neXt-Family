"""Real bundle versions and live database sizes without invented health claims."""
import importlib.util
from pathlib import Path
import plistlib
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'ios/NextRuntimeProbe'), str(ROOT/'app/src/main/python')]
from loopback_probe import app_information


def test_bundle_metadata_wins_and_only_this_database_is_counted(tmp_path):
    app = tmp_path/'App.app'
    frontend = app/'staged/frontend'
    frontend.mkdir(parents=True)
    (app/'Info.plist').write_bytes(plistlib.dumps({'CFBundleShortVersionString':'9.8.7','CFBundleVersion':'17.3'}))
    database = tmp_path/'history.sqlite'
    with sqlite3.connect(database) as db:
        db.execute('CREATE TABLE messages(content TEXT)')
        db.execute("INSERT INTO messages VALUES ('private metadata test')")
        db.commit()
        info = app_information(frontend, db)
    assert info['version'] == '9.8.7' and info['build'] == '17.3'
    assert info['database_file_size'] == database.stat().st_size > 0
    assert info['rns_version'] and info['lxmf_version'] and info['python_version']
    assert set(info) == {'managed_by','version','build','rns_version','lxmf_version','lxst_version','python_version','database_file_size','tutorial_seen','changelog_seen_version'}
    assert 'private metadata test' not in str(info) and str(tmp_path) not in str(info)


def test_missing_or_invalid_bundle_metadata_is_reported_without_fake_build(tmp_path):
    frontend=tmp_path/'App.app/staged/frontend';frontend.mkdir(parents=True)
    with sqlite3.connect(':memory:') as db:
        for raw in (None,b'invalid plist',plistlib.dumps({'CFBundleVersion':['unexpected']})):
            path=frontend.parent.parent/'Info.plist'
            if raw is not None: path.write_bytes(raw)
            info=app_information(frontend,db)
            assert info['build'] is None and info['database_file_size']==0
            assert 'integrity_issues' not in info and 'health' not in info


def test_pinned_about_adapter_rejects_changes_and_preserves_upstream_module(tmp_path):
    import hashlib
    import subprocess
    spec=importlib.util.spec_from_file_location('about_frontend',ROOT/'ios/NextRuntimeProbe/about_frontend.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    source=(ROOT/'tests/fixtures/next-044-about-page.js.txt').read_bytes()
    assert hashlib.sha256(source).hexdigest()==module.SHA256
    path=tmp_path/module.CHUNK;path.parent.mkdir(parents=True);path.write_bytes(source)
    module.stage(tmp_path)
    patched=path.read_text()
    assert source.decode().replace(module.EXPORT,'') in patched
    subprocess.run(['node','--input-type=module','--check'],input=patched.encode(),check=True)
    import pytest
    with pytest.raises(ValueError): module.stage(tmp_path)
    assert path.read_text()==patched


def test_setup_completion_and_app_info_are_authenticated_and_persist(tmp_path):
    from contextlib import ExitStack
    import json
    from urllib.error import HTTPError
    from urllib.request import urlopen
    from urllib.parse import urljoin
    import pytest
    from test_next_ios_tcp_integration import start,run_server,wait,backend,api
    (tmp_path/'Info.plist').write_bytes(plistlib.dumps({'CFBundleShortVersionString':'9.8.7','CFBundleVersion':'17.3'}))
    folder=tmp_path/'backend';folder.mkdir()
    frontend=folder/'frontend';frontend.mkdir()
    (frontend/'next-release-notes.md').write_text('<Original release notes>')
    ready=folder/'backend.url';settings=folder/'peers.json'
    settings.write_text(json.dumps({'peers':[{'id':'off','host':'127.0.0.1','port':9,'enabled':False}]}))
    for attempt in range(2):
        with ExitStack() as stack:
            start(stack,run_server,folder,ready,settings)
            wait(ready.exists)
            base=backend(ready)
            with pytest.raises(HTTPError) as denied: urlopen(urljoin(base,'/api/v1/app/info'),timeout=5)
            assert denied.value.code==403
            status,data=api(base,'app/info');assert status==200
            assert data['app_info']['tutorial_seen'] is bool(attempt)
            changelog=api(base,'app/changelog')
            assert changelog[0]==200 and '&lt;Original release notes&gt;' in changelog[1]['html']
            if not attempt:
                assert api(base,'app/tutorial/seen',method='POST')[0]==403
                token=api(base,'auth/csrf')[1]['csrf_token']
                assert api(base,'app/tutorial/seen',method='POST',token=token)[0]==200
                assert api(base,'app/changelog/seen',method='POST',token=token)[0]==200
            assert api(base,'app/info')[1]['app_info']['changelog_seen_version']==data['app_info']['version']
            if attempt:
                token=api(base,'auth/csrf')[1]['csrf_token']
                assert api(base,'app/changelog/seen',method='POST',token=token,body={'version':'invalid'})[0]==400
                assert api(base,'app/changelog/seen',method='POST',token=token,body={'version':'999.999.999'})[0]==200
                assert api(base,'app/info')[1]['app_info']['changelog_seen_version']=='999.999.999'
        ready.unlink()
