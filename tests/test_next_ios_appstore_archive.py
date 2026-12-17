"""Reject mixed personal/simulator builds before retaining a production archive."""
import importlib.util
import plistlib
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('next_archive', Path(__file__).resolve().parents[1] / 'ios/NextRuntimeProbe/verify-appstore-archive.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


@pytest.fixture
def archive(tmp_path):
    app = tmp_path / 'Products/Applications/NextRuntimeProbe.app'
    app.mkdir(parents=True)
    info = dict(CFBundleIdentifier=module.BUNDLE, CFBundleShortVersionString='0.1.46',
                CFBundleVersion='1.1', CFBundleExecutable='NextRuntimeProbe',
                CFBundleSupportedPlatforms=['iPhoneOS'], UIDeviceFamily=[1, 2],
                DTSDKName='iphoneos26.2', DTXcode='2620',
                MinimumOSVersion='17.0', NextPushEnvironment='production', UIBackgroundModes=['audio', 'voip', 'location', 'bluetooth-central'])
    info['UISupportedInterfaceOrientations'] = ['UIInterfaceOrientationPortrait',
                                              'UIInterfaceOrientationLandscapeLeft', 'UIInterfaceOrientationLandscapeRight']
    info['UISupportedInterfaceOrientations~ipad'] = info['UISupportedInterfaceOrientations'] + ['UIInterfaceOrientationPortraitUpsideDown']
    audio = app / 'Frameworks/audioop._audioop.framework'
    audio.mkdir(parents=True)
    (audio / 'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleExecutable='audioop._audioop', MinimumOSVersion='17.0')))
    (audio / 'audioop._audioop').write_bytes(b'fixture')
    for key in ('NSMicrophoneUsageDescription', 'NSBluetoothAlwaysUsageDescription',
                'NSLocalNetworkUsageDescription', 'NSCameraUsageDescription',
                'NSPhotoLibraryUsageDescription', 'NSPhotoLibraryAddUsageDescription',
                'NSLocationWhenInUseUsageDescription'):
        info[key] = 'Explicitly chosen feature'
    info['CFBundleIcons'] = {'CFBundlePrimaryIcon': {'CFBundleIconName': 'AppIcon', 'CFBundleIconFiles': ['AppIcon60x60']}}
    info['CFBundleIcons~ipad'] = {'CFBundlePrimaryIcon': {'CFBundleIconName': 'AppIcon', 'CFBundleIconFiles': ['AppIcon76x76']}}
    info['UTExportedTypeDeclarations'] = [dict(UTTypeIdentifier='org.meshchat.next.private-profile-backup', UTTypeConformsTo=['public.data', 'public.content'], UTTypeTagSpecification={'public.filename-extension': ['nxtbackup']})]
    (app / 'Info.plist').write_bytes(plistlib.dumps(info))
    (tmp_path / 'Info.plist').write_bytes(plistlib.dumps(dict(ApplicationProperties=dict(
        ApplicationPath='Applications/NextRuntimeProbe.app', CFBundleIdentifier=module.BUNDLE,
        CFBundleShortVersionString='0.1.46', CFBundleVersion='1.1'))))
    (app / 'PrivacyInfo.xcprivacy').write_bytes(plistlib.dumps(dict(NSPrivacyAccessedAPITypes=[dict(NSPrivacyAccessedAPIType='NSPrivacyAccessedAPICategory'+key,NSPrivacyAccessedAPITypeReasons=values) for key,values in [('UserDefaults',['CA92.1']),('SystemBootTime',['35F9.1']),('FileTimestamp',['C617.1','3B52.1']),('DiskSpace',['E174.1'])]])) )
    for name in ('NextRuntimeProbe', 'Assets.car', 'AppIcon60x60@2x.png', 'AppIcon76x76@2x.png', 'Frameworks/Python.framework/Python',
                 'Frameworks/FamilyVoiceCodecs.framework/FamilyVoiceCodecs',
                 'staged/frontend/index.html', 'staged/nomad_crawler.py', 'staged/network_runtime.py', 'staged/remote_diagnostics.py',
                 'staged/page_host.py', 'staged/voice_runtime.py', 'staged/lxmf_reconnect.py', 'staged/file_runtime.py', 'staged/mobile_rncp_guard.py', 'staged/terminal_runtime.py', 'staged/rnx_runtime.py',
                 'staged/filesync_runtime.py', 'staged/repository_runtime.py', 'staged/forwarder_runtime.py',
                 'staged/forwarder_journal.py', 'staged/native_lxmf_aliases.py', 'staged/bot_runtime.py', 'staged/bot_controls.py', 'staged/lxmfy/core.py', 'staged/notices/LXMFy-LICENSE.txt', 'SIP-NOTICES.txt',
                 'staged/runtime-notices/Meshchat-LICENSE.txt', 'staged/runtime-notices/Reticulum-License.txt',
                 'staged/runtime-notices/pycparser-LICENSE.txt',
                 'staged/voice-notices/Opus-COPYING', 'staged/voice-notices/Codec2-COPYING',
                 'staged/voice-notices/audioop-LICENSE'):
        target = app / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b'Fixture for metadata gate only, not an executable qualification')
    return tmp_path, app


def test_accepts_only_unsigned_production_metadata(archive):
    result = module.verify(archive[0])
    assert result['iphone_and_ipad'] and result['compiled_app_icon_verified'] and not result['release_ready']
    assert result['submission_toolchain_verified'] and result['sdk']=='iphoneos26.2' and result['xcode']=='2620'
    assert not result['apple_enrollment_performed'] and not result['app_store_submission_performed']


@pytest.mark.parametrize('name', ['embedded.mobileprovision', '_CodeSignature', 'staged/peer.json', 'staged/sip-account.json', 'bad.xctest'])
def test_rejects_personal_signing_or_fixture_contamination(archive, name):
    path = archive[1] / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'Not for production')
    with pytest.raises(AssertionError):
        module.verify(archive[0])


@pytest.mark.parametrize('key,value', [('CFBundleIdentifier', 'org.meshchat.next.ios.runtimeprobe'),
    ('CFBundleSupportedPlatforms', ['iPhoneSimulator']), ('UIDeviceFamily', [2]),
    ('UISupportedInterfaceOrientations', []), ('UISupportedInterfaceOrientations~ipad', ['UIInterfaceOrientationPortrait']),
    ('NextPushEnvironment', 'development'), ('NextPushEnvironment', ''), ('NSMicrophoneUsageDescription', ''),
    ('UIBackgroundModes', ['audio']), ('CFBundleVersion', 'stale')])
def test_rejects_wrong_build_or_missing_native_capability(archive, key, value):
    target = archive[1] / 'Info.plist'
    info = plistlib.loads(target.read_bytes())
    info[key] = value
    target.write_bytes(plistlib.dumps(info))
    with pytest.raises(AssertionError):
        module.verify(archive[0])


@pytest.mark.parametrize('flag', [b'--check-disposable-restore', b'--check-backup-passwords', b'--check-private-backup'])
def test_rejects_development_backup_controls_in_production_executable(archive, flag):
    target = archive[1] / 'NextRuntimeProbe'
    target.write_bytes(target.read_bytes() + flag)
    with pytest.raises(AssertionError, match='Backup diagnostic'):
        module.verify(archive[0])


def test_rejects_developer_web_inspection_in_production_executable(archive):
    target = archive[1] / 'NextRuntimeProbe'
    target.write_bytes(target.read_bytes() + b'--inspect-web-interface')
    with pytest.raises(AssertionError, match='Web Inspector'):
        module.verify(archive[0])


@pytest.mark.parametrize('key,value', [
    ('DTSDKName', 'iphoneos18.5'), ('DTSDKName', 'iphonesimulator26.2'),
    ('DTSDKName', ''), ('DTSDKName', None), ('DTSDKName', 'iphoneos26garbage'),
    ('DTXcode', '1640'), ('DTXcode', ''), ('DTXcode', None),
    ('DTXcode', '26.2'), ('DTXcode', True),
])
def test_rejects_older_missing_or_malformed_submission_toolchain(archive, key, value):
    target=archive[1]/'Info.plist'
    info=plistlib.loads(target.read_bytes())
    if value is None: info.pop(key)
    else: info[key]=value
    target.write_bytes(plistlib.dumps(info))
    with pytest.raises(AssertionError, match='SDK|Xcode'):
        module.verify(archive[0])


def test_rejects_missing_mobile_remote_diagnostics(archive):
    (archive[1] / 'staged/remote_diagnostics.py').unlink()
    with pytest.raises(AssertionError, match='remote_diagnostics'):
        module.verify(archive[0])


@pytest.mark.parametrize('declarations', [[],
    [dict(UTTypeIdentifier='different.type')],
    [dict(UTTypeIdentifier='org.meshchat.next.private-profile-backup', UTTypeConformsTo=['public.content'])],
    [dict(UTTypeIdentifier='org.meshchat.next.private-profile-backup', UTTypeConformsTo=['public.data', 'public.content'], UTTypeTagSpecification={'public.filename-extension': ['wrong']})],
])
def test_rejects_backup_archives_that_files_cannot_recognize(archive, declarations):
    path = archive[1] / 'Info.plist'
    info = plistlib.loads(path.read_bytes())
    info['UTExportedTypeDeclarations'] = declarations
    path.write_bytes(plistlib.dumps(info))
    with pytest.raises(AssertionError, match='backup'):
        module.verify(archive[0])


def test_rejects_missing_optional_crawler_module_before_shipping(archive):
    (archive[1] / 'staged/nomad_crawler.py').unlink()
    with pytest.raises(AssertionError, match='nomad_crawler'):
        module.verify(archive[0])


@pytest.mark.parametrize('key', ['CFBundleIcons', 'CFBundleIcons~ipad'])
def test_rejects_an_archive_missing_a_device_family_app_icon(archive, key):
    target = archive[1] / 'Info.plist'
    info = plistlib.loads(target.read_bytes())
    info.pop(key)
    target.write_bytes(plistlib.dumps(info))
    with pytest.raises(AssertionError, match='icon'):
        module.verify(archive[0])


@pytest.mark.parametrize('filename', ['Assets.car', 'AppIcon60x60@2x.png', 'AppIcon76x76@2x.png'])
def test_rejects_a_declared_but_unbundled_app_icon(archive, filename):
    (archive[1] / filename).unlink()
    with pytest.raises(AssertionError, match='icon'):
        module.verify(archive[0])


def test_committed_app_icon_is_the_released_vector_rendered_without_alpha():
    import hashlib
    import json
    import struct
    root = Path(__file__).resolve().parents[1] / 'ios/NextRuntimeProbe'
    provenance = json.loads((root / 'Brand/icon-provenance.json').read_text())
    assert hashlib.sha256((root / 'Brand/logo.svg').read_bytes()).hexdigest() == provenance['source_sha256'] == '9b8347764893ea228af05b7916c77669c2c4717bcd773f9260c736bdc4202bdd'
    icon = root / 'App/Assets.xcassets/AppIcon.appiconset'
    metadata = json.loads((icon / 'Contents.json').read_text())
    assert metadata['images'] == [dict(filename='AppIcon.png', idiom='universal', platform='ios', size='1024x1024')]
    raw = (icon / 'AppIcon.png').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == provenance['generated_png_sha256']
    assert raw[:8] == b'\x89PNG\r\n\x1a\n' and struct.unpack('>II', raw[16:24]) == (1024, 1024)
    assert raw[24:26] == bytes([8, 2])


@pytest.mark.parametrize('category', ['UserDefaults', 'SystemBootTime', 'FileTimestamp', 'DiskSpace'])
def test_rejects_missing_required_reason_category(archive, category):
    target = archive[1] / 'PrivacyInfo.xcprivacy'
    value = plistlib.loads(target.read_bytes())
    value['NSPrivacyAccessedAPITypes'] = [row for row in value['NSPrivacyAccessedAPITypes'] if row['NSPrivacyAccessedAPIType'] != 'NSPrivacyAccessedAPICategory' + category]
    target.write_bytes(plistlib.dumps(value))
    with pytest.raises(AssertionError, match='Required-reason'):
        module.verify(archive[0])


def test_rejects_missing_mobile_remote_command_runtime(archive):
    (archive[1] / 'staged/rnx_runtime.py').unlink()
    with pytest.raises(AssertionError, match='rnx_runtime'):
        module.verify(archive[0])


@pytest.mark.parametrize('filename', ['filesync_runtime.py', 'repository_runtime.py', 'forwarder_runtime.py', 'forwarder_journal.py', 'native_lxmf_aliases.py'])
def test_rejects_missing_mobile_file_sharing_runtime(archive, filename):
    relative = 'staged/' + filename
    (archive[1] / relative).unlink()
    with pytest.raises(AssertionError) as error:
        module.verify(archive[0])
    assert error.value.args == (relative,)


@pytest.mark.parametrize('platform,version', [(2, 17), (2, 18), (7, 17)])
def test_device_audioop_metadata_matches_binary(archive, platform, version):
    import runpy
    import struct
    finalize = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'ios/finalize-audioop.py'))['finalize']
    root, app = archive
    folder = app / 'Frameworks/audioop._audioop.framework'
    plist = folder / 'Info.plist'
    original = dict(MinimumOSVersion='13.0', CFBundleExecutable='audioop._audioop', CFBundleVersion='1')
    plist.write_bytes(plistlib.dumps(original))
    with pytest.raises(AssertionError, match='audioop minimum'):
        module.verify(root)
    binary = struct.pack('<8I6I', 0xfeedfacf, 0x0100000c, 0, 6, 1, 24, 0, 0,
                         0x32, 24, platform, version << 16, 0, 0)
    (folder / 'audioop._audioop').write_bytes(binary)
    signed = []
    if (platform, version) != (2, 17):
        with pytest.raises(ValueError, match='deployment target'):
            finalize(app, signed.append)
        assert not signed and plistlib.loads(plist.read_bytes()) == original
        return
    finalize(app, signed.append)
    finalize(app, signed.append)
    assert signed == [folder]
    assert plistlib.loads(plist.read_bytes()) == dict(original, MinimumOSVersion='17.0')
    assert (folder / 'audioop._audioop').read_bytes() == binary
    module.verify(root)


@pytest.mark.parametrize('name', ['Meshchat-LICENSE.txt', 'pycparser-LICENSE.txt', 'Reticulum-License.txt'])
def test_rejects_missing_runtime_notice(archive, name):
    path = archive[1] / 'staged/runtime-notices' / name
    path.unlink()
    with pytest.raises(AssertionError, match='runtime-notices'):
        module.verify(archive[0])
