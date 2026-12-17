# SPDX-License-Identifier: 0BSD
"""Exercise real archive argument selection and profile metadata without Apple access."""
import datetime
import os
from pathlib import Path
import plistlib
import re
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]


def arguments(tmp_path, source, boundary, output, mode, variable, value):
    content = (ROOT / source).read_text().split(boundary, 1)
    assert len(content) == 2
    script = tmp_path / 'archive-prefix.sh'
    script.write_text(content[0] + '\nprintf "%s\\n" "${' + output + '[@]}"\n')
    binaries = tmp_path / 'bin'; binaries.mkdir()
    sdk = binaries / 'xcrun'; sdk.write_text('#!/bin/sh\nprintf "26.4\\n"\n'); sdk.chmod(0o700)
    env = {key: item for key, item in os.environ.items() if not key.startswith(('APPLE_', 'NEXT_APNS_', 'FAMILY_APNS_'))}
    env['PATH'] = str(binaries) + os.pathsep + env.get('PATH', '')
    if value is not None: env[variable] = value
    command = ['bash', str(script)]
    if source.endswith('test-simulators.sh'): command += [str(ROOT / 'ios')]
    command += [mode]
    return subprocess.run(command, env=env, capture_output=True, text=True, timeout=10)


@pytest.mark.parametrize('mode,environment,expected,success', [
    ('appstore', None, 'production', True), ('appstore', 'production', 'production', True),
    ('appstore', 'development', None, False), ('device', None, '', True),
    ('device', 'development', 'development', True), ('simulators', 'production', None, False),
])
def test_next_store_and_personal_push_modes_are_separate(tmp_path, mode, environment, expected, success):
    result = arguments(tmp_path, 'ios/NextRuntimeProbe/test-simulators.sh', 'simulator_families=(iPhone iPad)', 'push_settings', mode, 'NEXT_APNS_ENVIRONMENT', environment)
    assert (result.returncode == 0) is success, result.stderr
    if success:
        assert 'NEXT_APNS_ENVIRONMENT=' + expected in result.stdout.splitlines()
        assert ('CODE_SIGN_ENTITLEMENTS=AppPush.entitlements' in result.stdout.splitlines()) is bool(expected)


@pytest.mark.parametrize('mode,environment,expected,success', [
    ('appstore', None, 'production', True), ('appstore', 'production', 'production', True),
    ('appstore', 'development', None, False), ('unsigned', None, None, True),
    ('unsigned', 'development', 'development', True),
])
def test_family_store_and_free_device_signing_inputs_are_separate(tmp_path, mode, environment, expected, success):
    result = arguments(tmp_path, 'ios/archive-device.sh', 'bash prepare-live.sh', 'signing', mode, 'FAMILY_APNS_ENVIRONMENT', environment)
    assert (result.returncode == 0) is success, result.stderr
    if success:
        assert 'CODE_SIGNING_ALLOWED=NO' in result.stdout.splitlines()
        assert ('CODE_SIGN_ENTITLEMENTS=FamilyLive/FamilyPush.entitlements' in result.stdout.splitlines()) is bool(expected)
        if expected: assert 'FAMILY_APNS_ENVIRONMENT=' + expected in result.stdout.splitlines()


def profile_metadata(tmp_path, *, push='production', devices=False, expired=False, wrong_bundle=False):
    entitlement = {'application-identifier': 'ABCDEFGHIJ.org.meshchat.family.ios.' + ('wrong' if wrong_bundle else 'live'), 'get-task-allow': False}
    if push is not None: entitlement['aps-environment'] = push
    value = dict(TeamIdentifier=['ABCDEFGHIJ'], ApplicationIdentifierPrefix=['ABCDEFGHIJ'], Entitlements=entitlement,
                 ExpirationDate=datetime.datetime(2000 if expired else 2040, 1, 1))
    if devices: value['ProvisionedDevices'] = ['synthetic-device']
    path = tmp_path / 'synthetic-profile.plist'; path.write_bytes(plistlib.dumps(value))
    script = (ROOT / 'ios/archive-device.sh').read_text()
    match = re.search(r"<<'PY'\n(.*?)\nPY\n", script, re.S)
    assert match
    return subprocess.run([sys.executable, '-c', match[1], str(path)], capture_output=True, text=True, timeout=10)


def test_real_distribution_metadata_accepts_only_the_matching_production_profile(tmp_path):
    result = profile_metadata(tmp_path)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'ABCDEFGHIJ'


@pytest.mark.parametrize('environment', [None, '', 'development', 'prod', True])
def test_profile_without_production_push_is_rejected_before_key_import(tmp_path, environment):
    result = profile_metadata(tmp_path, push=environment)
    assert result.returncode != 0
    assert 'production push' in result.stderr


@pytest.mark.parametrize('change', [dict(devices=True), dict(expired=True), dict(wrong_bundle=True)])
def test_other_existing_distribution_profile_restrictions_remain_enforced(tmp_path, change):
    assert profile_metadata(tmp_path, **change).returncode != 0


@pytest.mark.parametrize('mode,internal', [('testflight', True), ('store-upload', False)])
def test_family_export_audience(tmp_path, mode, internal):
    script = (ROOT / 'ios/archive-device.sh').read_text()
    export = re.findall(r"<<'PY'\n(.*?)\nPY\n", script, re.S)[-1]
    path = tmp_path / 'ExportOptions.plist'
    subprocess.run([sys.executable, '-c', export, str(path), 'team', 'cert', 'uuid', mode],
                   check=True, timeout=10)
    opts = plistlib.loads(path.read_bytes())
    assert opts['testFlightInternalTestingOnly'] is internal
    assert opts['provisioningProfiles'] == {'org.meshchat.family.ios.live': 'uuid'}
    assert opts['method'] == 'app-store-connect' and opts['destination'] == 'upload'
    assert opts['manageAppVersionAndBuildNumber'] is False


@pytest.mark.parametrize('change', [{}, {'GITHUB_SHA': ''}, {'FAMILY_APPLE_STORE_SHA': 'b' * 40},
                                    {'GITHUB_REF': 'refs/heads/topic'}, {'GITHUB_EVENT_NAME': 'push'},
                                    {'GITHUB_REPOSITORY': 'other/fork'}, {'FAMILY_APPLE_STORE_SHA': ''}])
def test_family_store_guard_runs_before_using_signing_material(tmp_path, change):
    env = dict(GITHUB_SHA='a' * 40, FAMILY_APPLE_STORE_SHA='a' * 40, GITHUB_REF='refs/heads/main',
               GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_REPOSITORY='HK1200/Meshchat-neXt-Family')
    env.update(change)
    prefix, boundary, _ = (ROOT / 'ios/archive-device.sh').read_text().partition('sdk="$(xcrun')
    assert boundary, "Stop the fixture before the SDK and signing steps"
    # The archive script locates itself via BASH_SOURCE[0], which stdin can leave unset.
    script = tmp_path / 'store-guard.sh'
    script.write_text(prefix)
    result = subprocess.run(['bash', str(script), 'store-upload'], env=env,
                            capture_output=True, text=True, timeout=5)
    assert result.returncode == (2 if change else 0), result.stderr
    assert result.stderr == ('App Store upload requires the reviewed main commit\n' if change else '')


@pytest.mark.parametrize('file,pin', [('ios-preview.yml', 'FAMILY_APPLE_STORE_SHA'),
                                       ('next-testflight.yml', 'NEXT_APPLE_STORE_SHA')])
def test_store_workflows_require_a_separate_commit_pin(file, pin):
    workflow = (ROOT / '.github/workflows' / file).read_text()
    job = workflow.split('  distribution:\n' if file.startswith('next') else '  family-upload:\n')[1]
    condition = job.split('environment:', 1)[0]
    assert "github.event_name == 'workflow_dispatch'" in condition
    assert "github.ref == 'refs/heads/main'" in condition
    assert f'vars.{pin} == github.sha' in condition
    assert 'store-upload' in job and pin + ': ' in job
    if file == 'ios-preview.yml':
        assert 'inputs.testflight && !inputs.store_upload' in condition
        assert 'inputs.store_upload && !inputs.testflight' in condition
