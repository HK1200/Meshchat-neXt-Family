"""Regression checks for read-only simulator startup observation."""
import importlib.util
import json
import plistlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import os
import shutil
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('startup_fixture',HERE/'ui-startup-fixture.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
DEVICE='01234567-1234-4234-9234-123456789abc'


def make_executable_fixture(path):
    # A disposable owned copy needs the bytes and executable mode, not SIP flags.
    shutil.copyfile('/bin/sleep',path)
    path.chmod(0o700)


class StartupFixtureTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.container=self.root/'CoreSimulator/Devices'/DEVICE/'data/Containers/Data/Application/fixture'
        self.folder=self.container/'Library/Application Support';self.folder.mkdir(parents=True)
        self.binding=dict(inventory={'devices':{'com.apple.CoreSimulator.SimRuntime.iOS-26-5':[dict(udid=DEVICE,state='Booted',isAvailable=True,name='neXt-UI-iPad-123456789abc')]}},simulator=DEVICE,container=str(self.container))
        self.since=10.0
        self.info=self.folder/'next-runtime-info.json'
        self.info.write_text(json.dumps(dict(version=1,pid=123,origin='http://127.0.0.1:12345',capability='A'*43)))
        os.utime(self.info,(11,11))
        self.render=self.folder/'next-interface-state.json'
        self.render.write_text(json.dumps([dict(recordedAt=11,phase='rendered',generation=1,evaluationFailed=False,evaluationPending=False,snapshot=dict(ready='complete',appVisible=True,visibleControls=5,splashVisible=False,rootInert=False,rootAriaHidden=False))]))
        self.calls=[]
        lookup=patch.object(m.subprocess, 'check_output',
            side_effect=lambda *a, **kw: str(self.container) + '\n')
        self.lookup=lookup.start();self.addCleanup(lookup.stop)
    def executable(self,pid):
        self.calls.append(pid)
        return str(self.root/'CoreSimulator/Devices'/DEVICE/'data/Containers/Bundle/Application/test/NextRuntimeProbe.app/NextRuntimeProbe')
    def observe(self,diagnostic=None):
        return m.fresh_ready(self.binding,self.since,status=lambda origin,token:origin=='http://127.0.0.1:12345' and token=='A'*43,executable=self.executable,diagnostic=diagnostic)
    def test_current_owned_install_is_observed_after_Xcode_replaces_the_data_container(self):
        # The preflight folder remains bound, but XCTest has installed the app
        # into a new data container in the same disposable simulator.
        old = self.binding['container']
        current = self.container.with_name('replacement')
        self.container.rename(current)
        diagnostic={}
        with patch.object(m.subprocess, 'check_output', return_value=str(current) + '\n'):
            self.assertTrue(self.observe(diagnostic))
        self.assertTrue(diagnostic['data_container_changed_from_preflight'])
        self.assertNotIn(str(current),json.dumps(diagnostic))
        self.assertEqual(self.binding['container'], old)
        self.assertFalse(Path(old).exists())
        self.assertEqual(self.calls, [123])

    def test_registered_owned_container_does_not_call_a_stalled_simulator_service(self):
        metadata=self.container/'.com.apple.mobile_container_manager.metadata.plist'
        metadata.write_bytes(plistlib.dumps({'MCMMetadataIdentifier':m.normal.BUNDLE}))
        before={p:p.read_bytes() for p in self.container.rglob('*') if p.is_file()}
        with patch.object(m.subprocess,'check_output',side_effect=subprocess.TimeoutExpired('simctl',5)) as lookup:
            self.assertTrue(self.observe())
        lookup.assert_not_called()
        self.assertEqual(before,{p:p.read_bytes() for p in self.container.rglob('*') if p.is_file()})

    def test_replacement_registration_still_requires_every_fresh_launch_check(self):
        metadata=self.container/'.com.apple.mobile_container_manager.metadata.plist'
        metadata.write_bytes(plistlib.dumps({'MCMMetadataIdentifier':m.normal.BUNDLE}))
        current=self.container.with_name('replacement');self.container.rename(current)
        diagnostic={}
        with patch.object(m.subprocess,'check_output',side_effect=subprocess.TimeoutExpired('simctl',5)) as lookup:
            self.assertTrue(self.observe(diagnostic))
            self.assertTrue(diagnostic['data_container_changed_from_preflight'])
            info=current/'Library/Application Support/next-runtime-info.json'
            os.utime(info,(9,9))
            self.assertFalse(self.observe())
        lookup.assert_not_called()
        self.assertEqual(self.calls,[123])

    def test_wrong_malformed_oversized_or_linked_registration_cannot_qualify(self):
        metadata=self.container/'.com.apple.mobile_container_manager.metadata.plist'
        foreign=self.root/'foreign-registration.plist'
        foreign.write_bytes(plistlib.dumps({'MCMMetadataIdentifier':m.normal.BUNDLE}))
        values=[plistlib.dumps({'MCMMetadataIdentifier':'com.example.other'}),b'not a plist',b'x'*65537]
        for value in values:
            metadata.write_bytes(value)
            with self.subTest(size=len(value)),patch.object(m.subprocess,'check_output',side_effect=subprocess.TimeoutExpired('simctl',5)):
                with self.assertRaises(subprocess.TimeoutExpired):self.observe()
        metadata.unlink();metadata.symlink_to(foreign)
        with patch.object(m.subprocess,'check_output',side_effect=subprocess.TimeoutExpired('simctl',5)):
            with self.assertRaises(subprocess.TimeoutExpired):self.observe()
        self.assertEqual(self.calls,[])
        self.assertEqual(plistlib.loads(foreign.read_bytes())['MCMMetadataIdentifier'],m.normal.BUNDLE)

    def test_registration_and_service_lookup_share_one_bounded_deadline(self):
        now=[10.0]
        def clock():
            result=now[0];now[0]+=5;return result
        with patch.object(m.time,'monotonic',side_effect=clock):
            with self.assertRaises(TimeoutError):self.observe()
        self.lookup.assert_not_called();self.assertEqual(self.calls,[])

    def test_lookup_is_read_only_bounded_and_targets_only_the_owned_bundle(self):
        self.assertTrue(self.observe())
        self.lookup.assert_called_once()
        args,kwargs=self.lookup.call_args
        self.assertEqual(args,(['xcrun','simctl','get_app_container',DEVICE,m.normal.BUNDLE,'data'],))
        self.assertEqual(set(kwargs),{'text','timeout'});self.assertTrue(kwargs['text'])
        self.assertGreater(kwargs['timeout'],0);self.assertLessEqual(kwargs['timeout'],5)

    def test_new_container_cannot_escape_the_owned_simulator_or_application_folder(self):
        for folder in [str(self.root/'owner'), str(self.container.parent),
                       str(self.container/'child'), str(self.container).replace(DEVICE,'f'*36)]:
            with self.subTest(folder=folder),patch.object(m.subprocess,'check_output',return_value=folder):
                with self.assertRaises(ValueError):self.observe()
        self.assertEqual(self.calls,[])

    def test_lookup_timeout_cannot_accept_a_previous_or_unverified_runtime(self):
        before={p.name:p.read_bytes() for p in self.folder.iterdir()}
        with patch.object(m.subprocess,'check_output',side_effect=subprocess.TimeoutExpired('simctl',5)):
            with self.assertRaises(subprocess.TimeoutExpired):self.observe()
        self.assertEqual(self.calls,[])
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.folder.iterdir()})

    def test_requires_fresh_render_live_owned_process_and_authenticated_status(self):
        self.assertTrue(self.observe());self.assertEqual(len(self.calls),1)
        self.assertEqual(self.calls[0],123)
    def test_rejects_previous_process_and_old_paint(self):
        os.utime(self.info,(9,9));self.assertFalse(self.observe());self.assertEqual(self.calls,[])
        os.utime(self.info,(11,11));rows=json.loads(self.render.read_text());rows[0]['recordedAt']=9;self.render.write_text(json.dumps(rows));self.assertFalse(self.observe())
    def test_rejects_recycled_pid_outside_the_owned_simulator(self):
        self.assertFalse(m.fresh_ready(self.binding,10,status=lambda *a:True,executable=lambda pid:'/Applications/Other.app/NextRuntimeProbe'))
    def test_incomplete_page_or_bad_authenticated_backend_never_qualifies(self):
        rows=json.loads(self.render.read_text());rows[0]['snapshot']['splashVisible']=True;self.render.write_text(json.dumps(rows));self.assertFalse(self.observe())
        rows[0]['snapshot']['splashVisible']=False;self.render.write_text(json.dumps(rows))
        self.assertFalse(m.fresh_ready(self.binding,10,status=lambda *a:False,executable=self.executable))
    def test_rejects_physical_device_and_other_simulator_name_before_process_probe(self):
        self.binding['inventory']['devices']['com.apple.CoreSimulator.SimRuntime.iOS-26-5'][0]['name']='Owner iPad'
        with self.assertRaises(ValueError):self.observe()
        self.assertEqual(self.calls,[])
    def test_rejects_nonlocal_session_and_unowned_data_folder(self):
        value=json.loads(self.info.read_text());value['origin']='https://example.com';self.info.write_text(json.dumps(value));os.utime(self.info,(11,11))
        with self.assertRaises(ValueError):self.observe()
        self.binding['container']=str(self.root/'owner')
        with self.assertRaises(ValueError):self.observe()
        self.assertEqual(self.calls,[])
    def test_poll_is_bounded_and_cannot_accept_a_stale_launch(self):
        binding=self.root/'binding.json';binding.write_text(json.dumps(self.binding));now=[10.0];observed=[]
        def sleep(seconds):now[0]+=seconds
        self.assertFalse(m.wait_ready(binding,10,clock=lambda:now[0],sleep=sleep,observe=lambda *a:observed.append(a) or False,maximum=1))
        self.assertEqual(now[0],11);self.assertEqual(len(observed),4)
        for since in [float('nan'),float('inf'),-200,12,'10',True]:
            with self.subTest(since=since),self.assertRaises(ValueError):m.wait_ready(binding,since,clock=lambda:11,sleep=sleep)
    def test_one_positive_observation_finishes_without_mutation(self):
        binding=self.root/'binding.json';binding.write_text(json.dumps(self.binding));before={p:p.read_bytes() for p in self.folder.iterdir()}
        self.assertTrue(m.wait_ready(binding,10,clock=lambda:11,sleep=lambda _:self.fail('no sleep after ready'),observe=lambda *a:True))
        self.assertEqual(before,{p:p.read_bytes() for p in self.folder.iterdir()})


    def test_missing_kernel_executable_cannot_query_the_backend(self):
        self.assertFalse(m.fresh_ready(self.binding,10,
            status=lambda *a:self.fail('Do not query an unverified process'), executable=lambda pid:None))

    def test_failure_diagnostics_contain_no_path_or_runtime_capability(self):
        diagnostic={}
        foreign='/Applications/'+('A'*43)+'.app/NextRuntimeProbe'
        self.assertFalse(m.fresh_ready(self.binding,10,status=lambda *a:True,
            executable=lambda pid:foreign,diagnostic=diagnostic))
        self.assertEqual(diagnostic,dict(stage='owned-live-executable',found=True,
            expected_simulator=False,expected_bundle=False,data_container_changed_from_preflight=False))
        self.assertNotIn('A'*43,json.dumps(diagnostic));self.assertNotIn(foreign,json.dumps(diagnostic))

    def test_ready_diagnostic_keeps_every_existing_requirement(self):
        diagnostic={}
        self.assertTrue(m.fresh_ready(self.binding,10,status=lambda *a:True,
            executable=self.executable,diagnostic=diagnostic))
        self.assertEqual(diagnostic,dict(stage='ready',authenticated_status_200=True,data_container_changed_from_preflight=False))

    def test_executable_fixture_copies_bytes_without_protected_system_flags(self):
        target=self.root/'ordinary-user-fixture'
        with patch('shutil.copystat',side_effect=PermissionError('Synthetic protected host flags')):
            make_executable_fixture(target)
        self.assertEqual(target.read_bytes(),Path('/bin/sleep').read_bytes())
        self.assertEqual(target.stat().st_mode & 0o777,0o700)

    @unittest.skipUnless(sys.platform=='darwin','Actual macOS kernel-process API requires the Mac runner')
    def test_actual_mac_kernel_identity_survives_a_short_argv_zero(self):
        executable=self.root/'CoreSimulator/Devices'/DEVICE/'data/Containers/Bundle/Application/test/NextRuntimeProbe.app/NextRuntimeProbe'
        executable.parent.mkdir(parents=True)
        make_executable_fixture(executable)
        process=subprocess.Popen(['neXt-test-short-argv','20'],executable=str(executable),
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            self.assertEqual(Path(m.native_process_path(process.pid)).resolve(),executable.resolve())
            legacy=subprocess.run(['ps','-p',str(process.pid),'-o','command='],
                capture_output=True,text=True,timeout=5,check=True).stdout.strip()
            self.assertNotIn('/NextRuntimeProbe.app/NextRuntimeProbe',legacy)
            now=time.time();self.info.write_text(json.dumps(dict(version=1,pid=process.pid,
                origin='http://127.0.0.1:12345',capability='A'*43)))
            # Reuse the full current readiness fixture; this case varies only
            # the actual kernel identity and a fresh observation timestamp.
            entry = json.loads(self.render.read_text())[0]
            entry['recordedAt'] = now
            self.render.write_text(json.dumps([entry]))
            self.assertTrue(m.fresh_ready(self.binding,now-1,status=lambda *a:True))
        finally:
            process.terminate()
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)

class LoopbackTransportTests(unittest.TestCase):
    def test_numeric_loopback_listener_never_performs_hostname_resolution(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            with patch('socket.getfqdn',side_effect=AssertionError('Unexpected hostname lookup')):
                with m.make_server(Path(d)) as server:
                    self.assertEqual(server.server_address[0],'127.0.0.1')
                    self.assertEqual(server.server_name,'127.0.0.1')

    def test_real_loopback_request_is_authenticated_and_returns_no_session_secrets(self):
        import threading
        from urllib.request import build_opener, ProxyHandler, Request
        from urllib.error import HTTPError
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            folder=Path(d);server=m.make_server(folder)
            self.assertEqual(server.server_address[0],'127.0.0.1')
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                fixture=json.loads((folder/'fixture.json').read_text())
                client=build_opener(ProxyHandler({}))
                endpoint='http://127.0.0.1:'+str(fixture['startupReadyPort'])+'/ready'
                body=json.dumps({'since':123.25,'nonce':'01234567-1234-4234-9234-123456789abc'}).encode()
                request=Request(endpoint,data=body,headers={'Content-Type':'application/json'})
                with self.assertRaises(HTTPError) as forbidden:client.open(request,timeout=3)
                self.assertEqual(forbidden.exception.code,403)
                request.add_header('X-neXt-Fixture',fixture['startupReadyToken'])
                with patch.object(m,'wait_ready',return_value=True) as observed:
                    with client.open(request,timeout=3) as response:
                        self.assertEqual(response.status,200)
                        value=json.load(response)
                    self.assertEqual(observed.call_args.args,(folder/'binding.json',123.25))
                    self.assertTrue(callable(observed.call_args.kwargs['observe']))
                self.assertEqual(value,{'ready':True,'since':123.25,'nonce':'01234567-1234-4234-9234-123456789abc'})
                self.assertNotIn(fixture['startupReadyToken'],json.dumps(value))
                report=json.loads((folder/'01234567-1234-4234-9234-123456789abc.json').read_text())
                self.assertFalse(report['physical_device_touched']);self.assertFalse(report['profiles_changed'])
            finally:
                server.shutdown();server.server_close();thread.join(timeout=3)
                self.assertFalse(thread.is_alive())

if __name__=='__main__':unittest.main()
