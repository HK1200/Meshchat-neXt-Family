"""Bounded simulator-input regressions. No simulator, clipboard or GPS is touched."""
import copy
import importlib.util
from pathlib import Path
import subprocess
import unittest

spec = importlib.util.spec_from_file_location('input_services', Path(__file__).with_name('simulator-input-services.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
DEVICE='01234567-1234-4234-9234-123456789abc'
ADDRESS='a'*32


class InputServicesTests(unittest.TestCase):
    def setUp(self):
        self.binding=dict(inventory={'devices':{'com.apple.CoreSimulator.SimRuntime.iOS-26-5':[
            dict(udid=DEVICE,state='Booted',isAvailable=True,name='neXt-UI-iPhone-123456789abc')]}},
            simulator=DEVICE,container='/owned/CoreSimulator/Devices/'+DEVICE+'/data/Containers/Data/Application/test')
        self.peer=dict(host='127.0.0.1',address=ADDRESS,stampCost=8,requiresValidStamps=True,includesReplyTickets=True)
        self.events=[]
        self.now=0
        self.report={}

    def run_command(self,args,**kwargs):
        self.events.append((args,kwargs))
        return subprocess.CompletedProcess(args,0,'','')

    def configure(self,run=None):
        return m.configure(self.binding,self.peer,self.report,run=run or self.run_command,
                           clock=lambda:self.now,sleep=self.advance)

    def advance(self,seconds):
        self.now+=seconds

    def test_exact_owned_contact_is_seeded_for_real_UI_import_before_fixed_synthetic_GPS(self):
        self.assertTrue(self.configure()['ok'])
        self.assertEqual([a[2] for a,_ in self.events],['pbcopy','location'])
        self.assertTrue(all(a[3]==DEVICE for a,_ in self.events))
        self.assertEqual(self.events[0][1]['input'],'lxmf://'+ADDRESS)
        self.assertEqual(self.events[-1][0][4:],['set','48.7500000,-122.4800000'])
        self.assertNotIn(ADDRESS,str(self.report))
        self.assertFalse(self.report['exact_public_contact_read_back'])
        self.assertEqual(self.report['contact_verification'],'required_native_Paste_button_UI_case')
        self.assertEqual([kw['timeout'] for _,kw in self.events],[15,m.MAX_SECONDS])

    def test_contact_only_refresh_never_changes_location_or_claims_an_import(self):
        result = m.configure(self.binding, self.peer, self.report, run=self.run_command,
                             clock=lambda: self.now, sleep=self.advance, clipboard_only=True)
        self.assertTrue(result['ok'])
        self.assertTrue(result['clipboard_only'])
        self.assertEqual([a[2] for a, _ in self.events], ['pbcopy'])
        self.assertEqual(self.events[0][0][3], DEVICE)
        self.assertEqual(self.events[0][1]['input'], 'lxmf://' + ADDRESS)
        self.assertFalse(result['exact_public_contact_read_back'])
        self.assertFalse(result['physical_device_touched'])
        self.assertFalse(result['host_clipboard_touched'])
        self.assertEqual(result['contact_verification'], 'required_native_Paste_button_UI_case')

    def test_transient_CoreSimulator_timeout_retries_only_the_owned_copy(self):
        def command(args,**kwargs):
            if not self.events:
                self.events.append((args,kwargs))
                return subprocess.CompletedProcess(args,255,'','domain=NSPOSIXErrorDomain, code=60: Operation timed out')
            return self.run_command(args,**kwargs)
        self.assertTrue(self.configure(command)['ok'])
        self.assertEqual([a[2] for a,_ in self.events],['pbcopy','pbcopy','location'])
        self.assertTrue(self.report['commands'][0]['transient_timeout'])

    def test_more_than_three_fast_POSIX60_errors_can_recover_inside_the_original_budget(self):
        def command(args,**kwargs):
            if len(self.events)<4:
                self.events.append((args,kwargs))
                return subprocess.CompletedProcess(args,60,'','domain=NSPOSIXErrorDomain, code=60: Operation timed out')
            return self.run_command(args,**kwargs)
        self.assertTrue(self.configure(command)['ok'])
        self.assertEqual([a[2] for a,_ in self.events],['pbcopy']*5+['location'])
        self.assertLess(self.now,m.MAX_SECONDS)
        self.assertEqual(self.report['maximum_seconds'],60)
        self.assertFalse(self.report['exact_public_contact_read_back'])
        self.assertEqual(self.report['contact_verification'],'required_native_Paste_button_UI_case')
        self.assertTrue(all(a[3]==DEVICE for a,_ in self.events))

    def test_persistent_fast_timeouts_stop_at_the_original_deadline_without_setting_location(self):
        def command(args,**kwargs):
            self.events.append((args,kwargs))
            return subprocess.CompletedProcess(args,60,'','domain=NSPOSIXErrorDomain, code=60: Operation timed out')
        with self.assertRaises((TimeoutError,RuntimeError)): self.configure(command)
        self.assertEqual(self.now,m.MAX_SECONDS)
        self.assertTrue(all(a[2]=='pbcopy' for a,_ in self.events))
        self.assertFalse(self.report['ok'])
        self.assertNotIn('contact_verification',self.report)

    def test_failed_clipboard_write_stops_without_location_or_claiming_an_import(self):
        def command(args,**kwargs):
            self.events.append((args,kwargs))
            return subprocess.CompletedProcess(args,1,'','Unavailable simulator')
        with self.assertRaises(RuntimeError):self.configure(command)
        self.assertEqual(len(self.events),1)
        self.assertFalse(self.report['ok'])
        self.assertNotIn('contact_verification',self.report)

    def test_permission_error_is_not_retried_or_misreported_as_app_failure(self):
        def command(args,**kwargs):
            self.events.append((args,kwargs))
            return subprocess.CompletedProcess(args,1,'','Permission denied')
        with self.assertRaises(RuntimeError):self.configure(command)
        self.assertEqual(len(self.events),1)
        self.assertEqual(self.report['phase'],'write_owned_simulator_clipboard')
        self.assertFalse(self.report['commands'][0]['transient_timeout'])

    def test_command_timeouts_preserve_the_one_total_deadline(self):
        def command(args,**kwargs):
            self.events.append((args,kwargs));self.advance(kwargs['timeout'])
            raise subprocess.TimeoutExpired(args,kwargs['timeout'])
        with self.assertRaises((TimeoutError,RuntimeError)):self.configure(command)
        self.assertLessEqual(self.now,m.MAX_SECONDS)
        self.assertTrue(all(x['command_deadline_expired'] for x in self.report['commands']))

    def test_later_phases_cannot_restart_the_total_deadline(self):
        def command(args,**kwargs):
            value=self.run_command(args,**kwargs)
            self.advance(kwargs['timeout'])
            if args[2]=='location':raise subprocess.TimeoutExpired(args,kwargs['timeout'])
            return value
        with self.assertRaises((TimeoutError,RuntimeError)):self.configure(command)
        self.assertLessEqual(self.now,m.MAX_SECONDS)
        self.assertEqual([args[2] for args,_ in self.events],['pbcopy','location'])
        self.assertEqual(self.now,m.MAX_SECONDS)
        self.assertFalse(self.report['ok'])

    def test_slow_location_ack_uses_remaining_original_budget_without_false_success(self):
        def command(args,**kwargs):
            self.events.append((args,kwargs))
            delay=32 if args[2]=='location' else 2
            self.advance(min(delay,kwargs['timeout']))
            if kwargs['timeout']<delay:raise subprocess.TimeoutExpired(args,kwargs['timeout'])
            return subprocess.CompletedProcess(args,0,'','')
        self.assertTrue(self.configure(command)['ok'])
        self.assertEqual([args[2] for args,_ in self.events],['pbcopy','location'])
        self.assertEqual(self.events[-1][1]['timeout'],m.MAX_SECONDS-2)
        self.assertEqual(self.now,34)
        self.assertEqual(self.report['maximum_seconds'],60)
        self.assertFalse(self.report['exact_public_contact_read_back'])


    def test_foreign_or_physical_identifier_cannot_reach_any_command(self):
        for change in ('physical','other_container','unowned_name','shutdown'):
            with self.subTest(change=change):
                b=copy.deepcopy(self.binding)
                if change=='physical':b['simulator']='00008020-0005055136E9402E'
                elif change=='other_container':b['container']='/real/device/data'
                elif change=='unowned_name':next(iter(b['inventory']['devices'].values()))[0]['name']='Owner iPhone'
                else:next(iter(b['inventory']['devices'].values()))[0]['state']='Shutdown'
                with self.assertRaises(ValueError):m.configure(b,self.peer,{},run=self.run_command)
                self.assertEqual(self.events,[])

    def test_public_network_or_unvalidated_message_fixture_never_reaches_simctl(self):
        for values in [dict(host='example.com'),dict(address='not-a-contact'),dict(requiresValidStamps=False),dict(includesReplyTickets=False)]:
            with self.subTest(values=values):
                peer={**self.peer,**values}
                with self.assertRaises(ValueError):m.configure(self.binding,peer,{},run=self.run_command)
                self.assertEqual(self.events,[])


if __name__=='__main__':
    unittest.main()
