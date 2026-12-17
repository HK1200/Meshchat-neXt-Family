"""Stage the actual pinned release through every mobile frontend adapter."""
import hashlib
import os
from pathlib import Path
import re
import runpy
import subprocess
import zipfile

import pytest

ROOT=Path(__file__).resolve().parents[1]
PROBE=ROOT/'ios/NextRuntimeProbe'
ADAPTERS=('sip_frontend.py','voice_frontend.py','audio_frontend.py','location_frontend.py',
          'rncp_frontend.py','terminal_frontend.py','rnx_frontend.py','filesync_frontend.py','repository_frontend.py','forwarder_frontend.py','bot_frontend.py','network_frontend.py','nomad_frontend.py','nomad_accessibility.py','updates_frontend.py')


@pytest.mark.parametrize("app_store", [False, True])
def test_actual_released_frontend_stages_all_native_adapters(tmp_path, app_store):
    configured=os.environ.get('NEXT_IOS_FRONTEND_ZIP')
    if not configured:
        pytest.skip('Release artifact supplied by the encrypted-media CI job')
    archive=Path(configured)
    script=(PROBE/'test-simulators.sh').read_text()
    pins=re.findall(r"'([0-9a-f]{64})  frontend.zip'",script)
    assert len(pins)==1
    with archive.open('rb') as stream:
        assert hashlib.file_digest(stream,'sha256').hexdigest()==pins[0]
    frontend=tmp_path/'frontend';frontend.mkdir()
    with zipfile.ZipFile(archive) as bundle:
        for name in bundle.namelist():
            assert not Path(name).is_absolute() and '..' not in Path(name).parts
        bundle.extractall(frontend)
    for name in ADAPTERS:
        module=runpy.run_path(str(PROBE/name))
        if name == 'updates_frontend.py':
            module['stage'](frontend, app_store=app_store)
        else:
            module['stage'](frontend)
    terminal=runpy.run_path(str(PROBE/'terminal_frontend.py'))
    layouts=frontend/terminal['SHARED_CHUNK']
    before=layouts.read_bytes()
    terminal['stage_controls'](frontend)
    assert before==layouts.read_bytes()
    filesync,=(frontend/'assets').glob('RnsFilesyncPage-*.js')
    assert 'createNativeFilesyncExport(path)' in filesync.read_text()
    assert 'Browse a folder inside neXt or choose Default' in filesync.read_text()
    assert 'requestAllFilesAccess' not in filesync.read_text()
    subprocess.run(['node','--input-type=module','--check'],input=filesync.read_bytes(),check=True)
    runpy.run_path(str(PROBE/'about_frontend.py'))['stage'](frontend)
    block = runpy.run_path(str(PROBE/'block_frontend.py'))
    block['stage'](frontend)
    for locale, text in block['WARNINGS'].items():
        chunk, = (frontend/'assets').glob(f'{locale}-*.js')
        assert chunk.read_text().count(text) == 4
        subprocess.run(['node','--input-type=module','--check'],input=chunk.read_bytes(),check=True)
    # The two message actions, call action and three node actions share four prompts.
    warning = 'This permanently deletes matching contacts and message history from this device.'
    assert (frontend/'assets/shared-async-BRKatcYR.js').read_text().count(warning) == 4
    shared=list((frontend/'assets').glob('shared-async-*.js'))
    assert len(shared)==1
    source = shared[0].read_text()
    assert '__nextCreateNativeLocationClient' in source
    assert 'iosManagedUpdates:!0' in source and 'googlePlayBuild' not in source
    assert ('The App Store manages app updates.' in source) is app_store
    assert ('For this test install, use iLoader' in source) is not app_store
    assert 'Google Play manages app updates.' not in source
    app=list((frontend/'assets').glob('app-*.js'))
    calls=list((frontend/'assets').glob('CallPage-*.js'))
    assert len(app)==len(calls)==1
    for file in app+calls:
        assert 'const __nextVoiceCall=this.activeCall?.call_id;' in file.read_text()
    remote = list((frontend/'assets').glob('RNXManagerPage-*.js'))
    assert len(remote) == 1
    text = remote[0].read_text()
    assert ',{id:"listen",label:"rnx.tab_listen"' not in text
    assert 'id:"execute"' in text and 'interactive:' in text
    assert 'remote command may continue' in text
    assert text.count('onKeydown:e=>{e.key==="Enter"&&e.target.blur()}') == 4
    subprocess.run(['node','--input-type=module','--check'],input=text.encode(),check=True)
    bots = frontend/'assets/BotsPage-Cq6wMPVZ.js'
    bot_source = bots.read_text()
    assert 'Bots run while neXt is active.' in bot_source
    assert bot_source.count('"aria-label":e.$t("bots.') == 7
    assert bot_source.count('["title","aria-label","onClick"]') == 7
    subprocess.run(['node','--input-type=module','--check'],input=bot_source.encode(),check=True)
    assert (frontend/'index.html').is_file()
    subprocess.run(['node', str(PROBE/'test-network-frontend.mjs'), str(frontend)], check=True)

    forwarder=frontend/'assets/ForwarderPage-DtLgUAGE.js'
    assert 'endpoint(){return "/api/v1/message-forwarder/rules"}' in forwarder.read_text()
    environment={**os.environ,'NEXT_FORWARDER_PAGE':str(forwarder)}
    subprocess.run(['node','--test',str(PROBE/'test-forwarder-frontend.mjs')],env=environment,check=True)
