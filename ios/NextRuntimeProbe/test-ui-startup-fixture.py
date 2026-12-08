"""Regression checks for read-only simulator startup observation."""
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import os

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('startup_fixture',HERE/'ui-startup-fixture.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
DEVICE='01234567-1234-4234-9234-123456789abc'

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
        self.render.write_text(json.dumps([dict(recordedAt=11,evaluationFailed=False,evaluationPending=False,snapshot=dict(ready='complete',appVisible=True,visibleControls=5,splashVisible=False))]))
        self.calls=[]
    def process(self,args,**kwargs):
        self.calls.append(args)
        return SimpleNamespace(returncode=0,stdout=str(self.root/'CoreSimulator/Devices'/DEVICE/'data/Containers/Bundle/Application/test/NextRuntimeProbe.app/NextRuntimeProbe')+' -ApplePersistenceIgnoreState YES')
    def observe(self):
        return m.fresh_ready(self.binding,self.since,status=lambda origin,token:origin=='http://127.0.0.1:12345' and token=='A'*43,process=self.process)
    def test_requires_fresh_render_live_owned_process_and_authenticated_status(self):
        self.assertTrue(self.observe());self.assertEqual(len(self.calls),1)
        self.assertEqual(self.calls[0],['ps','-p','123','-o','command='])
    def test_rejects_previous_process_and_old_paint(self):
        os.utime(self.info,(9,9));self.assertFalse(self.observe());self.assertEqual(self.calls,[])
        os.utime(self.info,(11,11));rows=json.loads(self.render.read_text());rows[0]['recordedAt']=9;self.render.write_text(json.dumps(rows));self.assertFalse(self.observe())
    def test_rejects_recycled_pid_outside_the_owned_simulator(self):
        self.assertFalse(m.fresh_ready(self.binding,10,status=lambda *a:True,process=lambda *a,**k:SimpleNamespace(returncode=0,stdout='/Applications/Other.app/NextRuntimeProbe')))
    def test_incomplete_page_or_bad_authenticated_backend_never_qualifies(self):
        rows=json.loads(self.render.read_text());rows[0]['snapshot']['splashVisible']=True;self.render.write_text(json.dumps(rows));self.assertFalse(self.observe())
        rows[0]['snapshot']['splashVisible']=False;self.render.write_text(json.dumps(rows))
        self.assertFalse(m.fresh_ready(self.binding,10,status=lambda *a:False,process=self.process))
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
                    observed.assert_called_once_with(folder/'binding.json',123.25)
                self.assertEqual(value,{'ready':True,'since':123.25,'nonce':'01234567-1234-4234-9234-123456789abc'})
                self.assertNotIn(fixture['startupReadyToken'],json.dumps(value))
                report=json.loads((folder/'01234567-1234-4234-9234-123456789abc.json').read_text())
                self.assertFalse(report['physical_device_touched']);self.assertFalse(report['profiles_changed'])
            finally:
                server.shutdown();server.server_close();thread.join(timeout=3)
                self.assertFalse(thread.is_alive())

if __name__=='__main__':unittest.main()
