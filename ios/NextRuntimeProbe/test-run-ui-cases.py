"""Exercise exact-case proof and early stop without a simulator or network."""
import hashlib
import importlib.util
import runpy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('ui_cases', HERE/'run-ui-cases.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
spec = importlib.util.spec_from_file_location('case_proof', HERE/'verify-test-results.py')
v = importlib.util.module_from_spec(spec); spec.loader.exec_module(v)
spec = importlib.util.spec_from_file_location('sample_capture', HERE/'capture-simulator-stacks.py')
c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)


def summary(**overrides):
    value = dict(totalTestCount=1, passedTests=1, failedTests=0, skippedTests=0, result='Passed')
    value.update(overrides); return value


def tree(name):
    return {'children': [{'result': 'Passed', 'nodeIdentifier': 'ProbeUITests/'+name+'()'}]}


class UICaseRunnerTests(unittest.TestCase):
    def test_backup_journey_runs_first_without_omitting_other_source_cases(self):
        backup = 'testPrivateBackupFilesExportImportAndColdRestorePreservesIdentity'
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root = Path(d); source = root/'ProbeUITests.swift'
            source.write_text('func testA() {} func ' + backup + '() {} func testZ() {}')
            commands = []
            def run(args, **kwargs):
                commands.append(args); return SimpleNamespace(returncode=0)
            def read(args):
                name = next(n for n in [backup, 'testA', 'testZ'] if n in args[-1])
                return json.dumps(summary() if 'summary' in args else tree(name)).encode()
            prefix = root/'ui'
            self.assertEqual(m.run_cases(source, root/'test.xctestrun', 'disposable', prefix, run=run, read=read), 0)
            plan = json.loads(Path(str(prefix)+'-plan.json').read_text())
            self.assertEqual(plan['verified'], [backup, 'testA', 'testZ'])
            self.assertEqual(plan['cases'], plan['verified'])
            self.assertEqual(len(commands), 3)
            combined = json.loads(Path(str(prefix)+'-summary.json').read_text())
            results = json.loads(Path(str(prefix)+'-tests.json').read_text())
            self.assertEqual(v.verify(combined, results, root, ui_only=True)['source_cases_verified'], 3)

    def test_toolbar_diagnostic_is_one_original_case_and_cannot_qualify_full_source(self):
        case = 'testIdentityBackupUsesTheRunningIdentityWithoutChangingIt'
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root = Path(d); source = root/'ProbeUITests.swift'
            source.write_text('func '+case+'() {} func testOther() {}')
            calls = []
            def run(args, **kwargs):
                calls.append(args); return SimpleNamespace(returncode=0)
            def read(args):
                return json.dumps(summary() if 'summary' in args else tree(case)).encode()
            prefix=root/'ui'
            self.assertEqual(m.run_cases(source,root/'test.xctestrun','owned',prefix,
                run=run,read=read,toolbar_diagnostic=True),0)
            plan=json.loads(Path(str(prefix)+'-plan.json').read_text())
            self.assertEqual(plan['cases'],[case]);self.assertEqual(plan['verified'],[case])
            self.assertTrue(plan['diagnostic_subset']);self.assertFalse(plan['public_release_qualified'])
            self.assertEqual(plan['all_source_case_count'],2);self.assertEqual(len(calls),1)
            with self.assertRaises(ValueError):
                v.verify(json.loads(Path(str(prefix)+'-summary.json').read_text()),
                         json.loads(Path(str(prefix)+'-tests.json').read_text()),root,ui_only=True)

    def test_toolbar_collector_binds_real_swift_source_and_one_case(self):
        diagnostic = runpy.run_path(str(HERE / 'collect-toolbar-diagnostic.py'))
        source = HERE / 'Tests/ProbeUITests.swift'
        names = m.case_names(source)
        case = diagnostic['CASE']
        plan = dict(diagnostic_subset=True, public_release_qualified=False,
                    cases=[case], verified=[case], all_source_case_count=len(names),
                    source_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
        events = json.dumps([dict(event=name, recordedAt=0, mainThread=True)
                             for name in ['tap-alerts', 'selected-alerts', 'sheet-alerts-appear']]).encode()
        results = {'cases': [tree(case)]}
        verify = diagnostic['verify']
        proof = verify(source, plan, summary(), results, events)
        self.assertEqual(proof['actual_UI_cases'], 1)
        self.assertEqual(proof['full_UI_cases_required'], len(names))
        self.assertTrue(proof['all_full_UI_cases_still_required'])
        self.assertFalse(proof['public_release_qualified'])
        for changes in [dict(all_source_case_count=len(names) - 1), dict(source_sha256='0'*64),
                        dict(diagnostic_subset=False), dict(public_release_qualified=True),
                        dict(cases=names), dict(verified=[]), dict(failure='failed')]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                verify(source, dict(plan, **changes), summary(), results, events)
        other = next(name for name in names if name != case)
        for counts, tests, state in [(summary(skippedTests=1), results, events),
                                     (summary(), {'cases': [tree(other)]}, events),
                                     (summary(), {'cases': [tree(case)] * 2}, events),
                                     (summary(), results, b'[]')]:
            with self.assertRaises(ValueError):
                verify(source, plan, counts, tests, state)

    def test_toolbar_diagnostic_missing_original_case_does_not_execute(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root=Path(d);source=root/'ProbeUITests.swift';source.write_text('func testOther() {}')
            def forbidden(*args,**kwargs):raise AssertionError('No test may execute')
            with self.assertRaises(ValueError):
                m.run_cases(source,root/'test.xctestrun','owned',root/'ui',
                            run=forbidden,toolbar_diagnostic=True)

    def test_known_boundaries_then_real_backup_and_every_other_case_remain_required(self):
        identity = 'testIdentityBackupUsesTheRunningIdentityWithoutChangingIt'
        service = 'testPrivateServiceEditorsKeepOptionalAccountsDisabled'
        backup = 'testPrivateBackupFilesExportImportAndColdRestorePreservesIdentity'
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root = Path(d); source = root/'ProbeUITests.swift'
            source.write_text('func testA() {} func '+backup+'() {} func '+service+'() {} func '+identity+'() {} func testZ() {}')
            calls = []
            def run(command, **options):
                calls.append(command); return SimpleNamespace(returncode=0)
            def read(command):
                name = next(n for n in [identity, service, backup, 'testA', 'testZ'] if n in command[-1])
                return json.dumps(summary() if 'summary' in command else tree(name)).encode()
            prefix = root/'ui'
            self.assertEqual(m.run_cases(source, root/'test.xctestrun', 'disposable', prefix, run=run, read=read), 0)
            plan = json.loads(Path(str(prefix)+'-plan.json').read_text())
            self.assertEqual(plan['cases'], [identity, service, backup, 'testA', 'testZ'])
            self.assertEqual(plan['verified'], plan['cases'])
            self.assertEqual(len(calls), 5)
            self.assertEqual(v.verify(json.loads(Path(str(prefix)+'-summary.json').read_text()),
                                     json.loads(Path(str(prefix)+'-tests.json').read_text()), root, ui_only=True)['source_cases_verified'], 5)

    def test_every_source_case_runs_once_and_combined_proof_remains_strict(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root=Path(d); source=root/'ProbeUITests.swift'
            source.write_text('class ProbeUITests: XCTestCase { func testB() {} func testA() {} }')
            commands=[]
            def run(args, **kwargs):
                commands.append(args); return SimpleNamespace(returncode=0)
            def read(args):
                name='testA' if 'testA' in args[-1] else 'testB'
                return json.dumps(summary() if 'summary' in args else tree(name)).encode()
            prefix=root/'ui'
            self.assertEqual(m.run_cases(source, root/'test.xctestrun', 'disposable', prefix, run=run, read=read),0)
            self.assertEqual([next(a for a in c if a.startswith('-only-testing:')) for c in commands],
                             ['-only-testing:NextRuntimeProbeUITests/ProbeUITests/testA','-only-testing:NextRuntimeProbeUITests/ProbeUITests/testB'])
            for c in commands:
                self.assertEqual(c[c.index('-xctestrun')+1], str(root/'test.xctestrun'))
                self.assertEqual(c[c.index('-destination')+1], 'disposable')
                self.assertEqual(c[c.index('-maximum-test-execution-time-allowance')+1],'900')
                self.assertEqual(c[c.index('-parallel-testing-enabled')+1],'NO')
            combined=json.loads(Path(str(prefix)+'-summary.json').read_text())
            results=json.loads(Path(str(prefix)+'-tests.json').read_text())
            self.assertEqual(v.verify(combined, results, root, ui_only=True)['source_cases_verified'],2)
            self.assertFalse(Path(str(prefix)+'-failed-path.txt').exists())

    def test_launcher_timeout_retains_failure_and_never_qualifies_later_cases(self):
        import subprocess
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root=Path(d);source=root/'ProbeUITests.swift'
            source.write_text('func testA() {} func testB() {}')
            calls=[];captures=[]
            def stalled(command, **options):
                calls.append(command)
                self.assertEqual(options['timeout'],1200)
                raise subprocess.TimeoutExpired(command,options['timeout'])
            def forbidden(*args):raise AssertionError('A timed-out case cannot produce a pass')
            prefix=root/'ui'
            self.assertEqual(m.run_cases(source,root/'test.xctestrun','disposable',prefix,
                run=stalled,read=forbidden,capture=lambda *args:captures.append(args)),124)
            self.assertEqual(len(calls),1);self.assertEqual(len(captures),1)
            plan=json.loads(Path(str(prefix)+'-plan.json').read_text())
            self.assertEqual(plan['verified'],[])
            self.assertEqual(plan['failure'],{'case':'testA','kind':'xcodebuild_wall_timeout','seconds':1200})
            self.assertIn('testA.xcresult',Path(str(prefix)+'-failed-path.txt').read_text())
            self.assertFalse(Path(str(prefix)+'-summary.json').exists())

    def test_first_failure_stops_remaining_cases_and_retains_exact_bundle(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root=Path(d); source=root/'ProbeUITests.swift'
            source.write_text('func testA() {} func testB() {}')
            calls=[]; captures=[]
            def fail(args, **kwargs):calls.append(args); return SimpleNamespace(returncode=65)
            def forbidden(args):raise AssertionError('Failed execution must not produce a passing proof')
            prefix=root/'ui'
            self.assertEqual(m.run_cases(source,root/'test.xctestrun','disposable',prefix,run=fail,read=forbidden,capture=lambda *args:captures.append(args)),65)
            self.assertEqual(len(captures), 1)
            self.assertEqual(captures[0][0], 'disposable')
            self.assertEqual(len(calls),1)
            self.assertIn('testA.xcresult',Path(str(prefix)+'-failed-path.txt').read_text())
            self.assertFalse(Path(str(prefix)+'-summary.json').exists())

    def test_inflight_sample_precedes_result_and_watcher_is_always_stopped(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root=Path(d);source=root/'ProbeUITests.swift';source.write_text('func testA() {}')
            events=[]
            class Watcher:
                def __init__(self, seconds, action):
                    self.action=action;self.daemon=False;self.seconds=seconds
                def start(self):
                    events.append(('start',self.seconds,self.daemon));self.action()
                def cancel(self):events.append(('cancel',))
                def join(self,timeout):events.append(('join',timeout))
            def run(*args,**kwargs):events.append(('test-result',));return SimpleNamespace(returncode=0)
            def capture(destination,prefix):events.append(('sample',destination,str(prefix)))
            def read(command):return json.dumps(summary() if 'summary' in command else tree('testA')).encode()
            self.assertEqual(m.run_cases(source,root/'test.xctestrun','disposable',root/'ui',
                             run=run,read=read,capture=capture,watcher_factory=Watcher,sample_inflight=True),0)
            self.assertEqual(events[0],('start',60,True))
            self.assertEqual(events[1][0],'sample');self.assertTrue(events[1][2].endswith('-inflight'))
            self.assertEqual(events[2:], [('test-result',),('cancel',),('join',25)])

    def test_sampling_error_does_not_hide_the_actual_failed_case(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root=Path(d);source=root/'ProbeUITests.swift';source.write_text('func testA() {}')
            class Watcher:
                def __init__(self, seconds, action):self.action=action
                def start(self):self.action()
                def cancel(self):pass
                def join(self,timeout):pass
            def bad_capture(*args):raise OSError('synthetic sample failure')
            self.assertEqual(m.run_cases(source,root/'test.xctestrun','disposable',root/'ui',
                run=lambda *a,**k:SimpleNamespace(returncode=65),capture=bad_capture,watcher_factory=Watcher,sample_inflight=True),65)
            self.assertFalse(Path(str(root/'ui')+'-summary.json').exists())

    def test_normal_ui_qualification_never_starts_a_sampler(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root=Path(d);source=root/'ProbeUITests.swift';source.write_text('func testA() {}')
            def forbidden(*args):raise AssertionError('Healthy UI journey must not be sampled')
            def read(command):return json.dumps(summary() if 'summary' in command else tree('testA')).encode()
            self.assertEqual(m.run_cases(source,root/'test.xctestrun','disposable',root/'ui',
                run=lambda *a,**k:SimpleNamespace(returncode=0),read=read,
                capture=forbidden,watcher_factory=forbidden),0)
            plan=json.loads((root/'ui-plan.json').read_text())
            self.assertFalse(plan['inflight_samples_enabled'])
            self.assertEqual(plan['verified'],['testA'])

    def test_reject_wrong_case_skips_failures_and_invalid_counts(self):
        for bad in [summary(skippedTests=1),summary(failedTests=1),summary(totalTestCount=2,passedTests=2),summary(totalTestCount=True),summary(result='Failed')]:
            with self.subTest(summary=bad),self.assertRaises(ValueError):m.passed_case(bad,tree('testA'),'testA',['testA','testB'])
        with self.assertRaises(ValueError):m.passed_case(summary(),tree('testB'),'testA',['testA','testB'])
        with self.assertRaises(ValueError):m.passed_case(summary(),{},'testA',['testA'])

    def test_contact_input_is_prepared_immediately_before_its_actual_case(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root = Path(d); source = root/'ProbeUITests.swift'
            contact = m.CONTACT_IMPORT_CASE
            source.write_text('func testA() {} func ' + contact + '() {} func testZ() {}')
            events = []
            def prepare(name, result): events.append(('prepare', name))
            def run(command, **kwargs):
                selected = next(x for x in command if x.startswith('-only-testing:')).rsplit('/', 1)[1]
                events.append(('run', selected)); return SimpleNamespace(returncode=0)
            def read(command):
                name = next(n for n in ['testA', contact, 'testZ'] if n in command[-1])
                return json.dumps(summary() if 'summary' in command else tree(name)).encode()
            self.assertEqual(m.run_cases(source, root/'test.xctestrun', 'disposable', root/'ui',
                run=run, read=read, prepare_case=prepare), 0)
            self.assertEqual(events, [pair for name in ['testA', contact, 'testZ']
                                     for pair in [('prepare', name), ('run', name)]])
            plan = json.loads((root/'ui-plan.json').read_text())
            self.assertEqual(plan['verified'], plan['cases'])

    def test_contact_fixture_failure_stops_before_the_case_and_never_qualifies(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root = Path(d); source = root/'ProbeUITests.swift'
            source.write_text('func ' + m.CONTACT_IMPORT_CASE + '() {} func testZ() {}')
            calls = []
            def prepare(*args): raise RuntimeError('Synthetic fixture unavailable')
            self.assertEqual(m.run_cases(source, root/'test.xctestrun', 'disposable', root/'ui',
                run=lambda *a, **k: calls.append(a), prepare_case=prepare), 1)
            self.assertEqual(calls, [])
            plan = json.loads((root/'ui-plan.json').read_text())
            self.assertEqual(plan['verified'], [])
            self.assertEqual(plan['failure'], {'case': m.CONTACT_IMPORT_CASE,
                                              'kind': 'private_input_preparation_failed'})
            self.assertFalse((root/'ui-summary.json').exists())

    def test_contact_fixture_rejects_physical_or_mismatched_destination(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root = Path(d); binding = root/'binding.json'; peer = root/'peer.json'
            binding.write_text(json.dumps({'simulator': '01234567-1234-4234-9234-123456789abc'}))
            peer.write_text('{}')
            for destination in ['platform=iOS,id=00008020-0005055136E9402E',
                                'platform=iOS Simulator,arch=arm64,id=11234567-1234-4234-9234-123456789abc']:
                with self.subTest(destination=destination), self.assertRaises(ValueError):
                    m.contact_input_preparer(binding, peer, destination)

    def test_actual_ui_inventory_and_duplicate_source_rejection(self):
        names=m.case_names(HERE/'Tests/ProbeUITests.swift')
        self.assertEqual(len(names),27)
        self.assertIn("testNativeBotsCreateChatStopAndReopenWithSignedReplies", names)
        self.assertIn("testRepositorySharingRequiresStartAndReopensStopped", names)
        self.assertIn("testFileSyncControlsStartStopAndReopenWithoutChangingIdentity", names)
        self.assertIn("testRemoteCommandUsesNativeInterfaceAndKeepsItsResultAfterRestart", names)
        self.assertIn("testOfflinePageArchivingRequiresSaveAndSurvivesRestart", names)
        self.assertIn("testPrivateBackupControlsRequireAPasswordAndLeaveIdentityUnchanged", names)
        self.assertIn("testPrivateBackupFilesExportImportAndColdRestorePreservesIdentity", names)
        self.assertIn('testIdentityBackupUsesTheRunningIdentityWithoutChangingIt',names)
        self.assertIn('testConversationSendsAndReceivesSignedLXMF',names)
        for name in ['testPersonalMailboxPushStaysOffWithoutAnAccount',
                     'testRecipientMailboxAlertsRequireExplicitSaveAndCanBeRemoved',
                     'testMessagePermissionsCheckupKeepsServicesUnconfigured',
                     'testSIPDraftRemainsUnsavableWithoutRegisteredAccount',
                     'testReticulumCallingStaysOffUntilEnabled']:
            self.assertIn(name,names)
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            source=Path(d)/'ProbeUITests.swift';source.write_text('func testA() {} func testA() {}')
            with self.assertRaises(ValueError):m.case_names(source)


class SimulatorStackCaptureTests(unittest.TestCase):
    destination = 'platform=iOS Simulator,arch=x86_64,id=CB521426-C6BD-405C-9802-32E4C3AA2E34'
    own = '8271 /Users/runner/Library/Developer/CoreSimulator/Devices/CB521426-C6BD-405C-9802-32E4C3AA2E34/data/Containers/Bundle/Application/71C83152-81BA-456F-A954-9D6BC66C9325/NextRuntimeProbe.app/NextRuntimeProbe'

    def test_rejects_physical_devices_and_nonmac_hosts_without_running_commands(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            def forbidden(*args, **kwargs):raise AssertionError('Must not inspect any process')
            for platform, destination in [('darwin','platform=iOS,id=physical'), ('linux',self.destination)]:
                result=c.capture(destination,Path(d)/'sample',run=forbidden,platform=platform)
                self.assertFalse(result['captured']); self.assertFalse(result['physical_device_touched'])

    def test_samples_only_the_exact_owned_simulator_app(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            prefix=Path(d)/'case'; commands=[]
            # Other devices, the simulator test runner, and arbitrary host apps
            # are present but cannot be selected by the diagnostic helper.
            processes='1 /Applications/Private.app/Private\n'+self.own+'\n'+self.own.replace('8271','8272',1).replace('CB521426','AB521426')+'\n'+self.own.replace('8271','8273',1).replace('NextRuntimeProbe.app/NextRuntimeProbe','NextRuntimeProbeUITests-Runner.app/NextRuntimeProbeUITests-Runner')
            def run(command, **kwargs):
                commands.append(command)
                if command[0]=='ps':return SimpleNamespace(stdout=processes,returncode=0)
                self.assertEqual(command[:3],['/usr/bin/sample','8271','3'])
                Path(command[-1]).write_text('synthetic blocked main thread')
                return SimpleNamespace(returncode=0)
            result=c.capture(self.destination,prefix,run=run,platform='darwin')
            self.assertTrue(result['captured']);self.assertEqual(result['pid'],8271)
            self.assertEqual(len(commands),2)

    def test_missing_or_ambiguous_app_is_never_sampled(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            for processes in ['', self.own+'\n'+self.own.replace('8271','8272',1)]:
                calls=[]
                def run(command,**kwargs):
                    calls.append(command);return SimpleNamespace(stdout=processes,returncode=0)
                result=c.capture(self.destination,Path(d)/'case',run=run,platform='darwin')
                self.assertFalse(result['captured']);self.assertEqual(len(calls),1)

    def test_sample_failure_remains_a_diagnostic_failure(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            calls=[]
            def run(command,**kwargs):
                calls.append(command)
                return SimpleNamespace(stdout=self.own,returncode=0 if command[0]=='ps' else 1)
            result=c.capture(self.destination,Path(d)/'case',run=run,platform='darwin')
            self.assertFalse(result['captured']);self.assertEqual(result['sample_exit'],1)


if __name__=='__main__':unittest.main()
