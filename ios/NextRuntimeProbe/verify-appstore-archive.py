# SPDX-License-Identifier: 0BSD
"""Check the unsigned production artifact; never enroll, sign, or upload it."""
import hashlib
import json
import plistlib
import re
import sys
from pathlib import Path

BUNDLE = 'org.meshchat.next.ios'


def verify(archive):
    """The original unsigned archive gate never accepts provisioning or signatures."""
    app = Path(archive) / 'Products/Applications/NextRuntimeProbe.app'
    assert not (app / 'embedded.mobileprovision').exists(), 'Unsigned archive contains a personal profile'
    assert not (app / '_CodeSignature').exists(), 'Unsigned app unexpectedly signed'
    return dict(verify_contents(archive), unsigned=True, personal_profile_absent=True)


def verify_contents(archive):
    """Common payload checks. The caller verifies the expected signing state."""
    archive = Path(archive)
    metadata = plistlib.loads((archive / 'Info.plist').read_bytes())
    properties = metadata['ApplicationProperties']
    assert properties['ApplicationPath'] == 'Applications/NextRuntimeProbe.app'
    app = archive / 'Products' / properties['ApplicationPath']
    info = plistlib.loads((app / 'Info.plist').read_bytes())
    assert info['CFBundleIdentifier'] == properties['CFBundleIdentifier'] == BUNDLE
    assert info['CFBundleShortVersionString'] == properties['CFBundleShortVersionString'] == '0.1.46'
    assert info['CFBundleVersion'] == properties['CFBundleVersion'] and info['CFBundleVersion']
    assert info['CFBundleExecutable'] == 'NextRuntimeProbe'
    backup_types = info.get('UTExportedTypeDeclarations', [])
    backup = [row for row in backup_types if row.get('UTTypeIdentifier') == 'org.meshchat.next.private-profile-backup']
    assert len(backup) == 1, 'Encrypted backup file type must be declared once'
    assert {'public.data', 'public.content'} <= set(backup[0].get('UTTypeConformsTo', [])), 'Encrypted backup file type must support Files and sharing'
    assert backup[0].get('UTTypeTagSpecification', {}).get('public.filename-extension') == ['nxtbackup'], 'Encrypted backup filename extension is missing'
    assert info['CFBundleSupportedPlatforms'] == ['iPhoneOS']
    # Apple's submission minimum effective April 28, 2026. Check the built
    # artifact, not merely the runner image or the app's deployment target.
    sdk = info.get('DTSDKName', '')
    toolchain = info.get('DTXcode', '')
    match = re.fullmatch(r'iphoneos(\d+)(?:\.\d+){0,2}', sdk) if isinstance(sdk, str) else None
    assert match and int(match[1]) >= 26, 'App Store archive requires the iOS 26 SDK or later'
    assert isinstance(toolchain, str) and re.fullmatch(r'\d{4,6}', toolchain) and int(toolchain) >= 2600, 'App Store archive requires Xcode 26 or later'
    assert sorted(info['UIDeviceFamily']) == [1, 2]
    phone = {'UIInterfaceOrientation' + value for value in ('Portrait', 'LandscapeLeft', 'LandscapeRight')}
    assert set(info.get('UISupportedInterfaceOrientations', [])) == phone, 'Missing iPhone orientations'
    assert set(info.get('UISupportedInterfaceOrientations~ipad', [])) == phone | {
        'UIInterfaceOrientationPortraitUpsideDown'}, 'Missing iPad multitasking orientations'
    audio = app / 'Frameworks/audioop._audioop.framework'
    audio_info = plistlib.loads((audio / 'Info.plist').read_bytes())
    assert audio_info['MinimumOSVersion'] == '17.0', 'Incorrect audioop minimum iOS version'
    assert audio_info['CFBundleExecutable'] == 'audioop._audioop' and (audio / 'audioop._audioop').is_file()
    assert (app / 'Assets.car').is_file() and (app / 'Assets.car').stat().st_size > 0, 'Compiled app icon catalog is missing'
    for key in ('CFBundleIcons', 'CFBundleIcons~ipad'):
        primary = info.get(key, {}).get('CFBundlePrimaryIcon', {})
        assert primary.get('CFBundleIconName') == 'AppIcon', 'Primary app icon declaration is missing: ' + key
        files = primary.get('CFBundleIconFiles', [])
        assert isinstance(files, list) and files, 'Compiled app icon files are missing: ' + key
        for name in files:
            assert isinstance(name, str) and re.fullmatch(r'AppIcon[A-Za-z0-9@.-]*', name), 'Unsafe or unexpected app icon filename'
            assert any(path.is_file() for path in app.glob(name.removesuffix('.png') + '*.png')), 'Declared app icon resource is missing'

    assert tuple(map(int, info['MinimumOSVersion'].split('.'))) >= (17, 0)
    assert info.get('NextPushEnvironment') == 'production', 'App Store push environment must be production'
    assert {'audio', 'voip', 'location', 'bluetooth-central'} <= set(info['UIBackgroundModes'])
    for key in ('NSMicrophoneUsageDescription', 'NSBluetoothAlwaysUsageDescription',
                'NSLocalNetworkUsageDescription', 'NSCameraUsageDescription',
                'NSPhotoLibraryUsageDescription', 'NSPhotoLibraryAddUsageDescription',
                'NSLocationWhenInUseUsageDescription'):
        assert isinstance(info[key], str) and info[key].strip(), key
    privacy = plistlib.loads((app / 'PrivacyInfo.xcprivacy').read_bytes())
    reasons = {row['NSPrivacyAccessedAPIType']: set(row.get('NSPrivacyAccessedAPITypeReasons', [])) for row in privacy.get('NSPrivacyAccessedAPITypes', [])}
    required = {'NSPrivacyAccessedAPICategoryUserDefaults': {'CA92.1'}, 'NSPrivacyAccessedAPICategorySystemBootTime': {'35F9.1'}, 'NSPrivacyAccessedAPICategoryFileTimestamp': {'C617.1', '3B52.1'}, 'NSPrivacyAccessedAPICategoryDiskSpace': {'E174.1'}}
    assert all(reasons.get(key, set()) >= values for key, values in required.items()), 'Required-reason API declarations missing or incomplete'
    assert privacy.get('NSPrivacyTracking', False) is False
    assert not privacy.get('NSPrivacyTrackingDomains', [])
    for name in ('NextRuntimeProbe', 'Frameworks/Python.framework/Python',
                 'Frameworks/FamilyVoiceCodecs.framework/FamilyVoiceCodecs',
                 'staged/frontend/index.html', 'staged/nomad_crawler.py', 'staged/network_runtime.py', 'staged/remote_diagnostics.py',
                 'staged/page_host.py', 'staged/voice_runtime.py', 'staged/lxmf_reconnect.py', 'staged/file_runtime.py', 'staged/mobile_rncp_guard.py', 'staged/terminal_runtime.py', 'staged/rnx_runtime.py', 'staged/filesync_runtime.py', 'staged/repository_runtime.py', 'staged/forwarder_runtime.py', 'staged/forwarder_journal.py', 'staged/native_lxmf_aliases.py', 'staged/bot_runtime.py', 'staged/bot_controls.py', 'staged/lxmfy/core.py', 'staged/notices/LXMFy-LICENSE.txt',
                 'staged/runtime-notices/Meshchat-LICENSE.txt', 'staged/runtime-notices/Reticulum-License.txt',
                 'staged/runtime-notices/pycparser-LICENSE.txt',
                 'SIP-NOTICES.txt', 'staged/voice-notices/Opus-COPYING',
                 'staged/voice-notices/Codec2-COPYING', 'staged/voice-notices/audioop-LICENSE'):
        assert (app / name).is_file() and (app / name).stat().st_size > 0, name
    executable = (app / 'NextRuntimeProbe').read_bytes()
    assert b'--inspect-web-interface' not in executable, 'Developer Web Inspector opt-in leaked into production'
    for flag in (b'--check-disposable-restore', b'--check-backup-passwords', b'--check-private-backup'):
        assert flag not in executable, 'Backup diagnostic leaked into production'
    fixtures = {'peer.json', 'sip-account.json', 'sip-incoming.json', 'sip-outgoing.json'}
    assert not any(path.name in fixtures or path.suffix in ('.xctest', '.xctestrun')
                   for path in app.rglob('*')), 'Test fixture included in production archive'
    return dict(bundle_identifier=BUNDLE, version=info['CFBundleShortVersionString'],
                build=info['CFBundleVersion'], sdk=sdk, xcode=toolchain, submission_toolchain_verified=True,
                compiled_app_icon_verified=True, production_push_configuration_present=True, live_APNs_delivery_verified=False,
                simulator_fixtures_absent=True, developer_web_inspection_absent=True, iphone_and_ipad=True,
                privacy_manifest_present=True, native_runtime_and_notices_present=True,
                executable_sha256=hashlib.file_digest((app / 'NextRuntimeProbe').open('rb'), 'sha256').hexdigest(),
                apple_enrollment_performed=False, app_store_submission_performed=False,
                release_ready=False)


if __name__ == '__main__':
    result = verify(sys.argv[1])
    import runpy
    coverage = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'install-framework-privacy.py'))
    app = Path(sys.argv[1]) / 'Products/Applications/NextRuntimeProbe.app'
    result['embedded_framework_privacy'] = coverage['prepare'](app, check_only=True)
    Path(sys.argv[2]).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))
