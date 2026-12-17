# SPDX-License-Identifier: 0BSD
"""Build the released neXt Store project on an ephemeral GitHub macOS runner."""
import argparse
import base64
import contextlib
import datetime
import json
import os
from pathlib import Path
import plistlib
import re
import runpy
import secrets
import shlex
import ssl
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
CHECKS = runpy.run_path(str(HERE / 'verify-appstore-archive.py'))
BUNDLE = CHECKS['BUNDLE']
UPLOAD_MODES = ('upload', 'store-upload')


def require(condition, reason):
    if not condition:
        raise SystemExit(reason)


def command(*args, capture=False, cwd=None):
    # Never include command arguments (such as keychain passwords) in a traceback.
    result = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE if capture else None)
    require(result.returncode == 0, f'{args[0]} failed, exit {result.returncode}')
    return result.stdout


def validate_profile(profile, team):
    require(re.fullmatch('[A-Z0-9]{10}', team) and profile['TeamIdentifier'] == [team],
            'Unexpected Apple team')
    ent = profile['Entitlements']
    require(ent['application-identifier'] == f'{team}.{BUNDLE}'
            and ent['com.apple.developer.team-identifier'] == team
            and profile['ApplicationIdentifierPrefix'] == [team], 'Wrong App ID or team prefix')
    require(ent.get('aps-environment') == 'production', 'Production APNs required')
    require('iOS' in profile['Platform'] and ent.get('get-task-allow') is False
            and ent.get('beta-reports-active') is True and 'ProvisionedDevices' not in profile
            and not profile.get('ProvisionsAllDevices'), 'Expected an iOS App Store profile')
    require(profile['ExpirationDate'] > datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None),
            'Expired profile')
    require(re.fullmatch(r'[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}', profile['UUID']),
            'Invalid provisioning profile UUID')


def select_identity(listing, certificates, profile):
    # Only use the macOS identity selector for Xcode. Compare complete certificates.
    identities = re.findall(r'\b([A-F0-9]{40})\s+"Apple Distribution:', listing)
    require(len(identities) == 1, 'Expected exactly one Apple Distribution identity')
    blocks = re.findall(r'-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----', certificates, re.S)
    require(len(blocks) == 1, 'Expected exactly one Apple Distribution certificate')
    leaf = ssl.PEM_cert_to_DER_cert(blocks[0])
    require(leaf in profile['DeveloperCertificates'],
            'The selected profile does not include this distribution certificate')
    return identities[0], leaf


def write_private(path, encoded):
    with path.open('xb') as out:
        out.write(base64.b64decode(''.join(encoded.split()), validate=True))


@contextlib.contextmanager
def signing_material(directory, config):
    team = config['NEXT_APPLE_TEAM_ID']
    profile_file = directory / 'next.mobileprovision'
    write_private(profile_file, config['NEXT_APPLE_PROFILE_BASE64'])
    profile = plistlib.loads(command('security', 'cms', '-D', '-i', profile_file, capture=True))
    validate_profile(profile, team)
    certificate = directory / 'distribution.p12'
    write_private(certificate, config['APPLE_CERTIFICATE_BASE64'])
    keychain = directory / 'temporary.keychain-db'
    old = shlex.split(command('security', 'list-keychains', '-d', 'user', capture=True).decode())
    require(old, 'Cannot save keychain search list')
    password = secrets.token_hex(32)
    profiles = Path.home() / 'Library/Developer/Xcode/UserData/Provisioning Profiles'
    profiles.mkdir(parents=True, exist_ok=True)
    installed = profiles / (profile['UUID'] + '.mobileprovision')
    with contextlib.ExitStack() as cleanup:
        with installed.open('xb') as out:
            cleanup.callback(installed.unlink, missing_ok=True)
            out.write(profile_file.read_bytes())
        command('security', 'create-keychain', '-p', password, keychain)
        cleanup.callback(command, 'security', 'delete-keychain', keychain)
        cleanup.callback(command, 'security', 'list-keychains', '-d', 'user', '-s', *old)
        command('security', 'set-keychain-settings', '-lut', '3600', keychain)
        command('security', 'unlock-keychain', '-p', password, keychain)
        command('security', 'import', certificate, '-k', keychain, '-P',
                config['APPLE_CERTIFICATE_PASSWORD'], '-T', '/usr/bin/codesign')
        certificate.unlink()
        command('security', 'set-key-partition-list', '-S', 'apple-tool:,apple:,codesign:',
                '-s', '-k', password, keychain, capture=True)
        command('security', 'list-keychains', '-d', 'user', '-s', keychain, *old)
        listing = command('security', 'find-identity', '-v', '-p', 'codesigning', keychain, capture=True)
        certificates = command('security', 'find-certificate', '-a', '-p', '-c',
                               'Apple Distribution:', keychain, capture=True)
        identity, leaf = select_identity(listing.decode(), certificates.decode(), profile)
        yield profile, identity, profile_file, leaf


def archive_project(project, archive, build, signing):
    command('xcodebuild', 'archive', '-project', 'NextRuntimeProbe.xcodeproj',
            '-scheme', 'NextRuntimeProbe', '-configuration', 'Release',
            '-destination', 'generic/platform=iOS', '-derivedDataPath', 'DerivedData',
            '-archivePath', archive, 'SKIP_INSTALL=NO', f'PRODUCT_BUNDLE_IDENTIFIER={BUNDLE}',
            f'CURRENT_PROJECT_VERSION={build}', 'NEXT_APNS_ENVIRONMENT=production',
            'CODE_SIGN_ENTITLEMENTS=AppPush.entitlements', *signing, cwd=project)


def signed_entitlements(app):
    # TN3125: codesign otherwise describes DER entitlements as human-readable text.
    raw = command('codesign', '-d', '--entitlements', '-', '--xml', app, capture=True)
    return plistlib.loads(raw)


def verify_signature(app, profile_file, team, leaf, directory):
    command('codesign', '--verify', '--deep', '--strict', app)
    require((app / 'embedded.mobileprovision').read_bytes() == profile_file.read_bytes(),
            'Unexpected embedded profile')
    command('codesign', '-d', '--extract-certificates', app, cwd=directory)
    require((directory / 'codesign0').read_bytes() == leaf, 'Incorrect signing certificate')
    ent = signed_entitlements(app)
    require(ent.get('application-identifier') == f'{team}.{BUNDLE}'
            and ent.get('com.apple.developer.team-identifier') == team
            and ent.get('aps-environment') == 'production'
            and not ent.get('get-task-allow'), 'Incorrect signed app entitlements')


def export_options(mode, team, identity, uuid):
    require(mode in ('sign', *UPLOAD_MODES), 'Invalid export mode')
    return dict(method='app-store-connect', destination='upload' if mode in UPLOAD_MODES else 'export',
                signingStyle='manual', teamID=team, signingCertificate=identity,
                provisioningProfiles={BUNDLE: uuid}, manageAppVersionAndBuildNumber=False,
                testFlightInternalTestingOnly=mode != 'store-upload')


def export_archive(mode, archive, directory, config, identity, uuid):
    options = export_options(mode, config['NEXT_APPLE_TEAM_ID'], identity, uuid)
    plist = directory / 'ExportOptions.plist'
    plist.write_bytes(plistlib.dumps(options))
    auth = []
    if mode in UPLOAD_MODES:
        key_id = config['APPLE_CONNECT_KEY_ID']
        require(re.fullmatch('[A-Z0-9]{10}', key_id), 'Invalid App Store Connect key ID')
        key = directory / f'AuthKey_{key_id}.p8'
        write_private(key, config['APPLE_CONNECT_KEY_BASE64'])
        auth = ['-allowProvisioningUpdates', '-authenticationKeyPath', key,
                '-authenticationKeyID', key_id, '-authenticationKeyIssuerID', config['APPLE_CONNECT_ISSUER_ID']]
    command('xcodebuild', '-exportArchive', '-archivePath', archive,
            '-exportPath', directory / 'export', '-exportOptionsPlist', plist, *auth)
    if mode == 'sign':
        require(len(list((directory / 'export').glob('*.ipa'))) == 1, 'Missing exported IPA')


def settings(mode):
    require(mode in ('check', 'sign', *UPLOAD_MODES), 'Unsupported mode')
    enabled = os.environ.pop('NEXT_APPLE_DISTRIBUTION_ENABLED', '')
    # Do not pass signing values to the compiler or Xcode build scripts.
    config = {k: os.environ.pop(k) for k in list(os.environ)
              if k.startswith(('NEXT_APPLE_', 'APPLE_CERTIFICATE_', 'APPLE_CONNECT_'))}
    if mode == 'check':
        return {}
    require(os.getenv('GITHUB_EVENT_NAME') == 'workflow_dispatch'
            and os.getenv('GITHUB_REF') == 'refs/heads/main'
            and os.getenv('GITHUB_REPOSITORY') == 'HK1200/Meshchat-neXt-Family'
            and enabled == 'true',
            'Signing requires an enabled, manual main branch run')
    if mode == 'store-upload':
        commit = os.getenv('GITHUB_SHA', '')
        require(re.fullmatch('[a-f0-9]{40}', commit) and config.get('NEXT_APPLE_STORE_SHA') == commit,
                'App Store upload requires the reviewed main commit')
    keys = ['NEXT_APPLE_TEAM_ID', 'NEXT_APPLE_PROFILE_BASE64',
            'APPLE_CERTIFICATE_BASE64', 'APPLE_CERTIFICATE_PASSWORD']
    if mode in UPLOAD_MODES:
        keys += ['APPLE_CONNECT_KEY_ID', 'APPLE_CONNECT_ISSUER_ID', 'APPLE_CONNECT_KEY_BASE64']
    for k in keys:
        require(config.get(k), f'Missing {k}')
    return {k: config[k] for k in keys}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['check', 'sign', *UPLOAD_MODES])
    parser.add_argument('project', type=Path)
    args = parser.parse_args()
    require(__debug__, 'Archive verification requires Python assertions')
    config = settings(args.mode)
    build = os.environ['GITHUB_RUN_NUMBER'] + '.' + os.environ['GITHUB_RUN_ATTEMPT']
    require(re.fullmatch(r'[1-9][0-9]{0,3}\.[1-9][0-9]?', build), 'Invalid Apple build number')
    require((args.project / 'NextRuntimeProbe.xcodeproj').is_dir(), 'Missing prepared project')
    os.umask(0o077)
    with tempfile.TemporaryDirectory(dir=os.environ['RUNNER_TEMP']) as tmp, contextlib.ExitStack() as stack:
        directory = Path(tmp)
        archive = directory / 'Next.xcarchive'
        app = archive / 'Products/Applications/NextRuntimeProbe.app'
        signing = ['CODE_SIGNING_ALLOWED=NO']
        if args.mode != 'check':
            profile, identity, profile_file, leaf = stack.enter_context(signing_material(directory, config))
            team, uuid = config['NEXT_APPLE_TEAM_ID'], profile['UUID']
            signing = ['CODE_SIGN_STYLE=Manual', f'DEVELOPMENT_TEAM={team}',
                       f'CODE_SIGN_IDENTITY={identity}', f'PROVISIONING_PROFILE_SPECIFIER={uuid}']
        archive_project(args.project, archive, build, signing)
        if args.mode == 'check':
            proof = CHECKS['verify'](archive)
        else:
            verify_signature(app, profile_file, team, leaf, directory)
            proof = CHECKS['verify_contents'](archive)
        require(proof['build'] == build, 'Archive build number mismatch')
        command('python3', HERE.parent / 'install-framework-privacy.py', '--check-only', app, capture=True)
        print(json.dumps({k: proof[k] for k in ('bundle_identifier', 'build', 'version', 'sdk', 'executable_sha256')}), flush=True)
        if args.mode != 'check':
            export_archive(args.mode, archive, directory, config, identity, uuid)
        print(f'neXt {args.mode} completed')


if __name__ == '__main__':
    main()
