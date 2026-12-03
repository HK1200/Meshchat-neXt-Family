"""Verify real ignored-TERM cleanup and fail-closed ownership on Linux/macOS."""
import importlib.util
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import unittest

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('test_cleanup',HERE/'stop-test-processes.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


class CleanupTests(unittest.TestCase):
    def test_real_children_exit_or_are_forced_without_touching_unlisted_child(self):
        processes=[]
        try:
            for action in ['exit', 'ignore', 'ignore']:
                code=('import signal,time,sys; signal.signal(signal.SIGTERM, '
                      + ('lambda *_:sys.exit(0)' if action=='exit' else 'signal.SIG_IGN')
                      + '); print("ready",flush=True); time.sleep(90)')
                child=subprocess.Popen([sys.executable,'-u','-c',code],stdout=subprocess.PIPE)
                processes.append(child);self.assertEqual(child.stdout.readline(),b'ready\n')
            started=time.monotonic()
            result=m.stop([p.pid for p in processes[:2]],os.getpid(),grace=.2,force_grace=.5)
            self.assertTrue(result['ok'],result);self.assertLess(time.monotonic()-started,4)
            self.assertEqual(processes[0].wait(timeout=2),0)
            self.assertEqual(processes[1].wait(timeout=2),-signal.SIGKILL)
            self.assertIsNone(processes[2].poll())
            self.assertEqual(result['children'][processes[1].pid],'force-stopped')
        finally:
            for child in processes:
                if child.poll() is None:child.kill()
                child.wait(timeout=2);child.stdout.close()

    def test_reparented_pid_is_never_force_killed(self):
        calls=[];reads=[]
        def inspect(pids):
            reads.append(1);return {77:(42 if len(reads)==1 else 999,'S')}
        result=m.stop([77],42,grace=0,force_grace=0,inspect=inspect,send=lambda *x:calls.append(x))
        self.assertEqual(calls,[(77,signal.SIGTERM)])
        self.assertEqual(result['children'][77],'not-owned')

    def test_failed_inventory_never_signals_a_pid(self):
        calls=[]
        def bad(pids):raise OSError('synthetic ps failure')
        result=m.stop([77],42,inspect=bad,send=lambda *x:calls.append(x))
        self.assertFalse(result['ok']);self.assertFalse(calls)

    def test_invalid_parent_self_or_deadline_is_rejected(self):
        for pids,parent,extra in [([os.getpid()],42,{}),([42],42,{}),([0],42,{}),([77],1,{}),([77],42,{'grace':11})]:
            with self.subTest(pids=pids,parent=parent),self.assertRaises(ValueError):m.stop(pids,parent,**extra)
        self.assertTrue(m.stop([],os.getpid())['ok'])

    def test_cli_rejects_a_forged_parent_before_signalling(self):
        value=subprocess.run([sys.executable,str(HERE/'stop-test-processes.py'),'--parent','1'],capture_output=True,timeout=5)
        self.assertNotEqual(value.returncode,0)
        self.assertIn(b'recorded parent',value.stderr)


if __name__=='__main__':unittest.main()
