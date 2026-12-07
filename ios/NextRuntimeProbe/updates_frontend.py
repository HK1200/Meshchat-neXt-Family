"""Replace unsupported desktop installers in the pinned iOS Settings component."""
import hashlib
import json
from pathlib import Path

CHUNK = 'assets/shared-async-tRw8b6ol.js'
# Input is the pinned release after the existing native location adapter.
SOURCE_SHA256 = '9700aa4018754ca1fe31bc75d98ccf9bb42b04e089369ec416b2d9df0c1af948'
SETUP = 'setup:()=>({googlePlayBuild:!0===window.MeshchatNextAndroid?.googlePlayBuild?.()})'
WATCH = 'watch:{visible(e){e&&this.refresh()}},async mounted()'
STORE_MESSAGE = 'The App Store manages app updates. Update the existing app to keep your setup.'
TEST_MESSAGE = 'For this test install, use iLoader to install the new build over this app. Your setup stays on this device.'


def rewrite(source, *, app_store=False):
    if type(app_store) is not bool:
        raise ValueError('Choose the iOS distribution explicitly')
    if (source.count('name:"UpdatesSettingsSection"') != 1 or source.count(SETUP) != 1
            or source.count('googlePlayBuild') != 5 or source.count(WATCH) != 1
            or source.count('"Google Play manages app updates."') != 1):
        raise ValueError('The pinned update component changed; review the iOS update policy')
    source = source.replace(SETUP, 'setup:()=>({iosManagedUpdates:!0})', 1)
    source = source.replace('googlePlayBuild', 'iosManagedUpdates')
    source = source.replace(WATCH, 'watch:{visible(e){e&&!this.iosManagedUpdates&&this.refresh()}},async mounted()', 1)
    return source.replace('"Google Play manages app updates."', json.dumps(STORE_MESSAGE if app_store else TEST_MESSAGE), 1)


def stage(frontend, *, app_store=False):
    target = Path(frontend) / CHUNK
    data = target.read_bytes()
    if hashlib.sha256(data).hexdigest() != SOURCE_SHA256:
        raise ValueError('The pinned iOS frontend changed or native staging order is incorrect')
    changed = rewrite(data.decode(), app_store=app_store).encode()
    target.write_bytes(changed)
    return {'source_sha256': SOURCE_SHA256, 'staged_sha256': hashlib.sha256(changed).hexdigest(),
            'app_store': app_store, 'ios_managed_updates': True, 'desktop_installer_controls_offered': False}


if __name__ == '__main__':
    import sys
    mode = sys.argv[2] if len(sys.argv) == 3 else 'simulators'
    if len(sys.argv) not in (2, 3) or mode not in ('appstore', 'device', 'inspection-device', 'simulators'):
        raise SystemExit('Pass the frontend folder and a supported iOS build mode')
    print(json.dumps(stage(sys.argv[1], app_store=mode == 'appstore')))
