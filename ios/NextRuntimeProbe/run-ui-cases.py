"""Run every UI case serially and stop before a failed app poisons later cases."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import threading


def case_names(source):
    names = re.findall(r'\bfunc\s+(test\w+)\s*\(', source.read_text())
    if not names or len(set(names)) != len(names):
        raise ValueError('UI source must contain unique test cases')
    return sorted(names)


def ordered_case_names(source):
    names = case_names(source)
    # Exercise the known cancellation and unavailable-service boundaries first,
    # then the complete encrypted Files journey. Every source case still runs once.
    priority = ['testRadioEditorsPreserveProfilesWithoutConnecting',
                'testPrivateBackupControlsRequireAPasswordAndLeaveIdentityUnchanged',
                'testIdentityBackupUsesTheRunningIdentityWithoutChangingIt',
                'testPrivateServiceEditorsKeepOptionalAccountsDisabled',
                'testPrivateBackupFilesExportImportAndColdRestorePreservesIdentity',
                'testForwardingRulesCommitToggleAndSurviveReopen',
                'testNativeBotsCreateChatStopAndReopenWithSignedReplies',
                'testRepositorySharingRequiresStartAndReopensStopped',
                'testFileSyncControlsStartStopAndReopenWithoutChangingIdentity',
                'testRemoteCommandUsesNativeInterfaceAndKeepsItsResultAfterRestart',
                'testConversationDeletionKeepsContactAndAllowsFreshSignedReply',
                'testPersonalMailboxPushStaysOffWithoutAnAccount',
                'testRecipientMailboxAlertsRequireExplicitSaveAndCanBeRemoved',
                'testMessagePermissionsCheckupKeepsServicesUnconfigured',
                'testSIPDraftRemainsUnsavableWithoutRegisteredAccount',
                'testReticulumCallingStaysOffUntilEnabled']
    return [name for name in priority if name in names] + [name for name in names if name not in priority]


def passed_case(summary, tree, expected, all_names):
    if (any(type(summary.get(key)) is not int for key in
            ('totalTestCount', 'passedTests', 'failedTests', 'skippedTests'))
            or summary.get('totalTestCount') != 1 or summary.get('passedTests') != 1
            or summary.get('failedTests') != 0 or summary.get('skippedTests') != 0
            or summary.get('result') != 'Passed'):
        raise ValueError('The selected UI case did not pass exactly once')
    found = set()

    def walk(value):
        if isinstance(value, dict):
            if value.get('result') == 'Passed':
                for field in ('name', 'nodeIdentifier', 'testIdentifier', 'testIdentifierURL'):
                    label = value.get(field)
                    if isinstance(label, str):
                        found.update(name for name in all_names if re.search(
                            r'(?:^|[/ .])' + re.escape(name) + r'(?:\(|$)', label))
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)
    walk(tree)
    if found != {expected}:
        raise ValueError('The result does not prove the exact selected UI case')


def capture_failed_app(destination, prefix):
    spec = importlib.util.spec_from_file_location('simulator_sample',
            Path(__file__).with_name('capture-simulator-stacks.py'))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    module.capture(destination, prefix)


def run_cases(source, test_run, destination, prefix, *, run=subprocess.run,
              read=subprocess.check_output, capture=capture_failed_app,
              watcher_factory=threading.Timer, sample_inflight=False, prepare_case=None, toolbar_diagnostic=False):
    names = ordered_case_names(source)
    all_names = list(names)
    if toolbar_diagnostic:
        selected = 'testIdentityBackupUsesTheRunningIdentityWithoutChangingIt'
        if selected not in names:
            raise ValueError('The toolbar diagnostic requires the original identity journey')
        names = [selected]
    plan = {'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
            'cases': names, 'verified': [], 'inflight_samples_enabled': sample_inflight}
    if toolbar_diagnostic:
        plan.update(diagnostic_subset=True, public_release_qualified=False,
                    all_source_case_count=len(all_names))
    plan_path = Path(str(prefix) + '-plan.json')
    plan_path.write_text(json.dumps(plan, indent=2) + '\n')
    trees = []
    for index, name in enumerate(names):
        result = Path(str(prefix) + f'-{index:02d}-{name}.xcresult')
        # Preserve the actual failed bundle for the existing diagnostic export.
        Path(str(prefix) + '-failed-path.txt').write_text(str(result) + '\n')
        if prepare_case is not None:
            try:
                prepare_case(name, result)
            except (OSError, ValueError, subprocess.SubprocessError, RuntimeError):
                # A missing private input is a fixture failure, never a passing
                # app result. Keep all earlier cases and stop before this one.
                plan['failure'] = {'case': name, 'kind': 'private_input_preparation_failed'}
                plan_path.write_text(json.dumps(plan, indent=2) + '\n')
                return 1
        command = ['xcodebuild', 'test-without-building', '-xctestrun', str(test_run),
                   '-only-testing:NextRuntimeProbeUITests/ProbeUITests/' + name,
                   '-destination', destination, '-resultBundlePath', str(result),
                   '-parallel-testing-enabled', 'NO', '-test-timeouts-enabled', 'YES',
                   '-default-test-execution-time-allowance', '600',
                   '-maximum-test-execution-time-allowance', '900']
        def retain_sample(prefix):
            try:
                capture(destination, prefix)
            except Exception:
                pass  # Diagnostics must never replace the actual test result.
        # Sampling is an explicit diagnostic mode, not part of a normal UI
        # journey. It times out on current hosted runners and can disturb the
        # app while XCTest is injecting a tap. Always retain failed result
        # bundles, recordings and the bounded post-failure sample below.
        watcher = None
        if sample_inflight:
            watcher = watcher_factory(60, lambda: retain_sample(Path(str(result) + '-inflight')))
            watcher.daemon = True
            watcher.start()
        try:
            # XCTest's own 900-second cap does not bound a stalled xcodebuild
            # launcher or teardown. Leave that full allowance plus five minutes
            # for cleanup, then retain a failed case rather than losing the
            # runner's entire 90-minute artifact-upload window.
            completed = run(command, check=False, timeout=1200)
        except subprocess.TimeoutExpired:
            plan['failure'] = {'case': name, 'kind': 'xcodebuild_wall_timeout', 'seconds': 1200}
            plan_path.write_text(json.dumps(plan, indent=2) + '\n')
            retain_sample(result)
            return 124
        finally:
            if watcher is not None:
                watcher.cancel()
                watcher.join(timeout=25)
        if completed.returncode:
            retain_sample(result)
            return completed.returncode if completed.returncode > 0 else 1
        summary = json.loads(read(['xcrun', 'xcresulttool', 'get', 'test-results',
                                   'summary', '--path', str(result)]))
        tree = json.loads(read(['xcrun', 'xcresulttool', 'get', 'test-results',
                                'tests', '--path', str(result)]))
        Path(str(result) + '-summary.json').write_text(json.dumps(summary) + '\n')
        Path(str(result) + '-tests.json').write_text(json.dumps(tree) + '\n')
        passed_case(summary, tree, name, names)
        trees.append(tree)
        plan['verified'].append(name)
        plan_path.write_text(json.dumps(plan, indent=2) + '\n')
    assert plan['verified'] == names
    summary = dict(totalTestCount=len(names), passedTests=len(names), failedTests=0,
                   skippedTests=0, result='Passed')
    Path(str(prefix) + '-summary.json').write_text(json.dumps(summary) + '\n')
    Path(str(prefix) + '-tests.json').write_text(json.dumps({'cases': trees}) + '\n')
    Path(str(prefix) + '-failed-path.txt').unlink()
    return 0


CONTACT_IMPORT_CASE = 'testContactCodeImportReviewsExistingContactWithoutRequestingCamera'


def contact_input_preparer(binding_path, peer_path, destination):
    # Every test-without-building invocation is a separate process. Seed the
    # private contact immediately before its own case rather than depending on
    # clipboard state surviving earlier backup/restore and runner teardown.
    spec = importlib.util.spec_from_file_location('case_input_services',
            Path(__file__).with_name('simulator-input-services.py'))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    binding = json.loads(binding_path.read_text())
    peer = json.loads(peer_path.read_text())
    match = re.fullmatch(r'platform=iOS Simulator,arch=(?:arm64|x86_64),id=([A-Fa-f0-9-]{36})', destination)
    if not match or match.group(1).lower() != binding['simulator'].lower():
        raise ValueError('The contact fixture must target this exact owned simulator')
    # Validate ownership and private fixture again in configure before simctl.
    def prepare(name, result):
        if name != CONTACT_IMPORT_CASE:
            return
        report = dict(ok=False)
        try:
            module.configure(binding, peer, report, clipboard_only=True)
        finally:
            Path(str(result) + '-private-input.json').write_text(json.dumps(report, indent=2) + '\n')
    return prepare


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--xctestrun', required=True, type=Path)
    parser.add_argument('--destination', required=True)
    parser.add_argument('--prefix', required=True, type=Path)
    parser.add_argument('--toolbar-diagnostic', action='store_true',
                        help='Run only the original identity journey; never full qualification')
    parser.add_argument('--sample-inflight', action='store_true',
                        help='Explicit intrusive stack diagnosis; off during normal qualification')
    parser.add_argument('--input-binding', type=Path)
    parser.add_argument('--input-peer', type=Path)
    args = parser.parse_args()
    if (args.input_binding is None) != (args.input_peer is None):
        parser.error('Both owned simulator binding and private peer are required')
    prepare = None
    if args.input_binding is not None:
        if CONTACT_IMPORT_CASE not in case_names(args.source):
            parser.error('The complete source must include the actual contact import journey')
        prepare = contact_input_preparer(args.input_binding, args.input_peer, args.destination)
    raise SystemExit(run_cases(args.source, args.xctestrun, args.destination, args.prefix,
                               sample_inflight=args.sample_inflight, prepare_case=prepare,
                               toolbar_diagnostic=args.toolbar_diagnostic))
