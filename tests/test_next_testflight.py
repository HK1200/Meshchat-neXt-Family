# SPDX-License-Identifier: 0BSD
"""Exercise the neXt release path with disposable metadata and no Apple access."""
import base64
from datetime import datetime
import importlib.util
from pathlib import Path
import plistlib
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
PROBE = ROOT / "ios/NextRuntimeProbe"
SPEC = importlib.util.spec_from_file_location("next_testflight", PROBE / "next_testflight.py")
tf = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tf)
TEAM = "ABCDEFGHIJ"
UUID = "12345678-1234-1234-1234-123456789abc"
CERT = b"synthetic-distribution-cert"
IDENTITY = 'ABC1' * 10
PEM = tf.ssl.DER_cert_to_PEM_cert(CERT)


@pytest.fixture
def profile():
    return dict(TeamIdentifier=[TEAM], ApplicationIdentifierPrefix=[TEAM], UUID=UUID,
                Platform=['iOS'], ExpirationDate=datetime(2040, 1, 1), DeveloperCertificates=[CERT],
                Entitlements={'application-identifier': TEAM + '.org.meshchat.next.ios',
                              'com.apple.developer.team-identifier': TEAM,
                              'aps-environment': 'production', 'beta-reports-active': True,
                              'get-task-allow': False})


@pytest.mark.parametrize("field,value", [
    ("TeamIdentifier", ["OTHERTTEAM"]), ("ApplicationIdentifierPrefix", ["OTHER"]),
    ("Platform", ["macOS"]), ("ExpirationDate", datetime(2010, 1, 1)),
    ("ProvisionedDevices", ["test"]), ("ProvisionsAllDevices", True), ("UUID", "not-a-uuid"),
    ("application-identifier", TEAM + ".org.meshchat.family.ios.live"),
    ("application-identifier", TEAM + ".org.meshchat.next.ios.runtimeprobe"),
    ("application-identifier", TEAM + ".*"), ("com.apple.developer.team-identifier", "OTHER"),
    ("aps-environment", "development"), ("get-task-allow", True), ("beta-reports-active", False),
])
def test_profile_rejections(profile, field, value):
    target = profile['Entitlements'] if field in profile['Entitlements'] else profile
    target[field] = value
    with pytest.raises(SystemExit):
        tf.validate_profile(profile, TEAM)


def test_certificate_must_be_unique_and_in_profile(profile):
    listing = f'1) {IDENTITY} "Apple Distribution: Test"\n'
    for invalid in ('', listing * 2, listing.replace('Distribution', 'Development')):
        with pytest.raises(SystemExit):
            tf.select_identity(invalid, PEM, profile)
    for invalid in ('', PEM * 2, tf.ssl.DER_cert_to_PEM_cert(CERT + b'extra')):
        with pytest.raises(SystemExit, match='certificate'):
            tf.select_identity(listing, invalid, profile)
    assert tf.select_identity(listing, PEM, profile) == (IDENTITY, CERT)
    profile['DeveloperCertificates'] = [b'different']
    with pytest.raises(SystemExit, match='certificate'):
        tf.select_identity(listing, PEM, profile)


@pytest.fixture
def config(monkeypatch, tmp_path):
    env = {'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
           'GITHUB_REPOSITORY': 'HK1200/Meshchat-neXt-Family', 'NEXT_APPLE_DISTRIBUTION_ENABLED': 'true',
           'GITHUB_RUN_NUMBER': '17', 'GITHUB_RUN_ATTEMPT': '2', 'RUNNER_TEMP': str(tmp_path),
           'NEXT_APPLE_TEAM_ID': TEAM, 'HOME': str(tmp_path), 'APPLE_CERTIFICATE_PASSWORD': 'fixture',
           'APPLE_CONNECT_KEY_ID': '0123456789', 'APPLE_CONNECT_ISSUER_ID': UUID}
    for key in ['APPLE_CERTIFICATE_BASE64', 'NEXT_APPLE_PROFILE_BASE64', 'APPLE_CONNECT_KEY_BASE64']:
        env[key] = base64.b64encode(key.encode()).decode()
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    return env


@pytest.mark.parametrize("field,value", [
    ('GITHUB_EVENT_NAME', 'pull_request'), ('GITHUB_REF', 'refs/heads/other'),
    ('GITHUB_REPOSITORY', 'example/fork'), ('NEXT_APPLE_DISTRIBUTION_ENABLED', 'false'),
    ('NEXT_APPLE_TEAM_ID', ''), ('APPLE_CERTIFICATE_BASE64', ''), ('NEXT_APPLE_PROFILE_BASE64', ''),
    ('APPLE_CONNECT_KEY_ID', ''), ('APPLE_CONNECT_KEY_BASE64', ''), ('APPLE_CONNECT_ISSUER_ID', ''),
])
@pytest.mark.parametrize("mode", ["upload", "store-upload"])
def test_upload_fails_closed(config, monkeypatch, field, value, mode):
    monkeypatch.setenv('GITHUB_SHA', 'a' * 40)
    monkeypatch.setenv('NEXT_APPLE_STORE_SHA', 'a' * 40)
    monkeypatch.setenv(field, value)
    with pytest.raises(SystemExit):
        tf.settings(mode)


def test_no_candidate_inputs(tmp_path):
    result = subprocess.run(['bash', str(PROBE / 'test-simulators.sh'), str(PROBE.parent), 'testflight-prepare'],
                            env={'GITHUB_OUTPUT': str(tmp_path / 'output'), 'NEXT_IOS_CANDIDATE_INPUTS_DIR': 'test'},
                            text=True, capture_output=True, timeout=5)
    assert result.returncode == 2 and 'released inputs' in result.stderr


@pytest.mark.parametrize("mode,failure", [
    ("store-upload", None), ("store-upload", "export"), ("store-upload", "wrong-number"),
    ("check", None), ("sign", None), ("upload", None), ("upload", "profile"),
    ("upload", "entitlements"), ("upload", "leaf"), ("upload", "verify"), ("upload", "build"),
    ("upload", "export"), ("upload", "wrong-number"),
])
def test_full_command_order_and_cleanup(tmp_path, config, profile, monkeypatch, mode, failure):
    commands, exports = [], []
    project = tmp_path / 'project'
    (project / 'NextRuntimeProbe.xcodeproj').mkdir(parents=True)
    monkeypatch.setattr(sys, 'argv', ['testflight', mode, str(project)])
    uploading = mode in ('upload', 'store-upload')
    monkeypatch.setenv('GITHUB_SHA', 'a' * 40)
    monkeypatch.setenv('NEXT_APPLE_STORE_SHA', 'a' * 40)
    if not uploading:
        for k in config:
            if k.startswith("APPLE_CONNECT_"):
                monkeypatch.delenv(k)
    if mode == 'check':
        for k in config:
            if k.startswith(('APPLE_CERTIFICATE_', 'NEXT_APPLE_')):
                monkeypatch.delenv(k)

    def invoke(*args, cwd=None, capture=False):
        commands.append(args[:2])
        assert not any(tf.os.getenv(k) for k in config if k.startswith(('APPLE_', 'NEXT_APPLE_')))
        if args[:2] == ('security', 'cms'):
            return plistlib.dumps(profile)
        if args[:2] == ('security', 'list-keychains') and capture:
            return b'"/original login.keychain-db"'
        if args[:2] == ('security', 'find-certificate'):
            assert args[2:6] == ('-a', '-p', '-c', 'Apple Distribution:')
            return PEM.encode()
        if args[:2] == ('security', 'find-identity'):
            return f'1) {IDENTITY} "Apple Distribution: Test"'.encode()
        if args[:2] == ('xcodebuild', 'archive'):
            assert cwd == project
            assert 'PRODUCT_BUNDLE_IDENTIFIER=org.meshchat.next.ios' in args
            assert 'CURRENT_PROJECT_VERSION=17.2' in args
            assert 'NEXT_APNS_ENVIRONMENT=production' in args
            assert 'CODE_SIGN_ENTITLEMENTS=AppPush.entitlements' in args
            assert ('CODE_SIGNING_ALLOWED=NO' in args) == (mode == 'check')
            if failure == 'build':
                raise SystemExit('build')
            app = args[args.index('-archivePath')+1] / 'Products/Applications/NextRuntimeProbe.app'
            app.mkdir(parents=True)
            if mode != 'check':
                assert 'PROVISIONING_PROFILE_SPECIFIER=' + UUID in args
                assert 'CODE_SIGN_IDENTITY=' + IDENTITY in args
                (app / 'embedded.mobileprovision').write_bytes(
                    b'wrong' if failure == 'profile' else b'NEXT_APPLE_PROFILE_BASE64')
        if args[:2] == ('codesign', '--verify') and failure == 'verify':
            raise SystemExit('codesign')
        if '--extract-certificates' in args:
            (cwd / 'codesign0').write_bytes(b'wrong' if failure == 'leaf' else CERT)
        if '--entitlements' in args:
            assert args[:5] == ('codesign', '-d', '--entitlements', '-', '--xml') and capture
            if failure == 'entitlements':
                profile['Entitlements']['aps-environment'] = 'development'
            return plistlib.dumps(profile['Entitlements'])
        if args[:2] == ('xcodebuild', '-exportArchive'):
            assert ('codesign', '--verify') in commands
            assert ('-authenticationKeyPath' in args) == uploading
            if uploading:
                assert args[args.index('-authenticationKeyPath')+1].read_bytes() == b'APPLE_CONNECT_KEY_BASE64'
            opts = plistlib.loads(args[args.index('-exportOptionsPlist')+1].read_bytes())
            assert opts['testFlightInternalTestingOnly'] is (mode != 'store-upload')
            assert opts['manageAppVersionAndBuildNumber'] is False
            assert opts['provisioningProfiles'] == {'org.meshchat.next.ios': UUID}
            assert opts['destination'] == ('upload' if uploading else 'export')
            exports.append(opts)
            if failure == 'export':
                raise SystemExit('export')
            if mode == 'sign':
                folder = args[args.index('-exportPath')+1]
                folder.mkdir()
                (folder / 'test.ipa').touch()
        return b''

    monkeypatch.setattr(tf, 'command', invoke)
    def proof(archive):
        return dict(bundle_identifier=tf.BUNDLE, build='1' if failure == 'wrong-number' else '17.2',
                    version='0.1.46', sdk='iphoneos26', executable_sha256='fixture')
    monkeypatch.setitem(tf.CHECKS, 'verify' if mode == 'check' else 'verify_contents', proof)
    if failure:
        with pytest.raises(SystemExit):
            tf.main()
    else:
        tf.main()
    if mode == 'check':
        assert not any(c[0] in ('security', 'codesign') for c in commands)
    else:
        assert commands[-2:] == [('security', 'list-keychains'), ('security', 'delete-keychain')]
    assert len(exports) == int(mode != 'check' and failure in (None, 'export'))
    assert not list(tmp_path.rglob('*.mobileprovision'))
    assert not list(tmp_path.rglob('*.p8'))
    assert not list(tmp_path.rglob('*.p12'))


def test_workflow_scopes_credentials_to_manual_distribution_step():
    text = (ROOT / '.github/workflows/next-testflight.yml').read_text()
    check, distribution = text.split('\n  distribution:\n')
    assert 'default: check' in check and 'secrets.' not in check
    assert 'pull_request_target' not in text and 'upload-artifact' not in text
    assert 'environment: next-ios-beta' in distribution
    assert "github.ref == 'refs/heads/main'" in distribution
    assert "github.event_name == 'workflow_dispatch'" in distribution
    assert "vars.NEXT_APPLE_DISTRIBUTION_ENABLED == 'true'" in distribution
    assert 'secrets.APPLE_PROFILE_BASE64' not in text
    assert 'secrets.' not in distribution.split('Sign, verify and export neXt')[0]


def test_rejects_unparseable_signature_output(monkeypatch):
    monkeypatch.setattr(tf, 'command', lambda *args, **kwargs: b'[Dict] { 1 key/value pair }')
    with pytest.raises(plistlib.InvalidFileException):
        tf.signed_entitlements('fixture')


@pytest.mark.parametrize('pin', ['', 'main', 'a' * 7, 'b' * 40])
def test_store_upload_requires_exact_reviewed_commit(config, monkeypatch, pin):
    monkeypatch.setenv('GITHUB_SHA', 'a' * 40)
    monkeypatch.setenv('NEXT_APPLE_STORE_SHA', pin)
    with pytest.raises(SystemExit, match='commit'):
        tf.settings('store-upload')
