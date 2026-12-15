"""Simulator OS failures must not turn into an hour of missing app results."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).resolve().parents[1] / 'ios/NextRuntimeProbe/boot-simulator.py'
spec = importlib.util.spec_from_file_location('ios_boot_preflight', SOURCE)
boot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boot)
ID = '12345678-1234-1234-1234-123456789abc'


def fake(monkeypatch, *, output=b'OS boot complete', code=0):
    calls = []
    process = SimpleNamespace(returncode=code, communicate=lambda **kwargs: (output, None))
    def launch(arguments, **options):
        calls.append((arguments, options))
        return process
    monkeypatch.setattr(boot.subprocess, 'Popen', launch)
    return calls


def test_actual_boot_command_requires_terminal_success_and_retains_report(monkeypatch, tmp_path):
    calls = fake(monkeypatch)
    report = tmp_path / 'native-boot.json'
    result = boot.boot(ID.upper(), report)
    assert calls[0][0] == ['xcrun', 'simctl', 'bootstatus', ID, '-b']
    assert result['ok'] and result['app_tests_started'] is False
    assert json.loads(report.read_text()) == result
    assert report.with_suffix('.log').read_bytes() == b'OS boot complete'


def test_failed_os_boot_is_not_reported_as_a_pass_or_retried(monkeypatch, tmp_path):
    calls = fake(monkeypatch, output=b'OS failed before tests', code=70)
    report = tmp_path / 'failed-boot.json'
    with pytest.raises(RuntimeError, match='before app tests'):
        boot.boot(ID, report)
    result = json.loads(report.read_text())
    assert result['returncode'] == 70 and not result['ok'] and not result['timed_out']
    assert len(calls) == 1


def test_a_real_stalled_child_is_terminated_within_the_deadline(tmp_path):
    report = tmp_path / 'stalled-boot.json'
    started = time.monotonic()
    with pytest.raises(RuntimeError, match='before app tests'):
        boot.boot(ID, report, timeout=1, command=[sys.executable, '-u', '-c',
                  'import time; print("Waiting on System App", flush=True); time.sleep(60)'])
    assert time.monotonic() - started < 5
    result = json.loads(report.read_text())
    assert result['timed_out'] and result['returncode'] is not None and not result['ok']
    assert 'Waiting on System App' in report.with_suffix('.log').read_text()


def test_a_child_ignoring_termination_is_killed_without_an_unbounded_wait(monkeypatch, tmp_path):
    calls = []
    process = SimpleNamespace(returncode=None)
    def communicate(*, timeout):
        calls.append(('wait', timeout))
        if process.returncode is None:
            raise subprocess.TimeoutExpired('owned-test-child', timeout)
        return b'Partial boot', None
    process.communicate = communicate
    process.terminate = lambda: calls.append(('terminate',))
    def kill():
        calls.append(('kill',)); process.returncode = -9
    process.kill = kill
    monkeypatch.setattr(boot.subprocess, 'Popen', lambda *a, **k: process)
    with pytest.raises(RuntimeError):
        boot.boot(ID, tmp_path/'force-kill.json', timeout=.01)
    assert calls == [('wait', .01), ('terminate',), ('wait', 10), ('kill',), ('wait', 10)]


def test_retained_boot_output_is_bounded(monkeypatch, tmp_path):
    fake(monkeypatch, output=b'x' * 600000)
    report = tmp_path/'bounded-boot.json'
    result = boot.boot(ID, report)
    assert result['output_truncated'] and report.with_suffix('.log').stat().st_size == 524288


@pytest.mark.parametrize('value', ['00008020-0005055136E9402E', 'booted', '../other', 'all'])
def test_physical_or_unvalidated_identifiers_never_reach_a_command(monkeypatch, tmp_path, value):
    monkeypatch.setattr(boot.subprocess, 'Popen', lambda *a, **k: pytest.fail('Invalid target booted'))
    monkeypatch.setattr(boot.subprocess, 'run', lambda *a, **k: pytest.fail('Invalid target removed'))
    with pytest.raises(ValueError):boot.boot(value, tmp_path/'invalid.json')
    with pytest.raises(ValueError):boot.remove_owned(value)


def test_cleanup_is_scoped_to_the_owned_uuid_with_bounded_commands(monkeypatch):
    calls = []
    def run(command, **options):
        calls.append((command, options))
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(boot.subprocess, 'run', run)
    assert boot.remove_owned(ID) == {'shutdown': 0, 'delete': 0}
    assert [c[0] for c in calls] == [['xcrun', 'simctl', 'shutdown', ID], ['xcrun', 'simctl', 'delete', ID]]
    assert all(c[1]['timeout'] == 30 and c[1]['check'] is False for c in calls)


def test_cleanup_timeout_does_not_start_a_global_reset(monkeypatch):
    calls = []
    def run(command, **options):
        calls.append(command)
        raise subprocess.TimeoutExpired(command, options['timeout'])
    monkeypatch.setattr(boot.subprocess, 'run', run)
    assert boot.remove_owned(ID) == {'shutdown': 'timed_out', 'delete': 'timed_out'}
    assert len(calls) == 2 and all(c[-1] == ID for c in calls)


@pytest.mark.parametrize('timeout', [0, -1, 901, float('inf'), float('nan')])
def test_invalid_boot_deadlines_never_launch_a_child(monkeypatch, tmp_path, timeout):
    monkeypatch.setattr(boot.subprocess, 'Popen', lambda *a, **k: pytest.fail('Unbounded boot started'))
    with pytest.raises(ValueError, match='bounded positive deadline'):
        boot.boot(ID, tmp_path/'invalid-deadline.json', timeout=timeout)


@pytest.mark.parametrize('output', [
    b'Status=3, isTerminal=YES, Elapsed=04:10.\n\tData Migration Failed\n',
    b'Status=2, isTerminal=NO, Elapsed=04:08.\n\tWaiting on Data Migration\n',
    b'Status=3, isTerminal=YES, Elapsed=04:10.\n',
])
def test_zero_exit_does_not_override_unsuccessful_simulator_status(monkeypatch, tmp_path, output):
    fake(monkeypatch, output=output)
    report = tmp_path / 'unsuccessful.json'
    with pytest.raises(RuntimeError, match='before app tests'):
        boot.boot(ID, report)
    result = json.loads(report.read_text())
    assert result['returncode'] == 0 and not result['ok'] and not result['timed_out']
    assert report.with_suffix('.log').read_bytes() == output


def test_completed_migration_accepts_only_final_status(monkeypatch, tmp_path):
    fake(monkeypatch, output=(
        b'Status=2, isTerminal=NO, Elapsed=02:45.\n\tWaiting on Data Migration\n'
        b'Status=4294967295, isTerminal=YES, Elapsed=06:33.\n\tFinished\n'
    ))
    assert boot.boot(ID, tmp_path / 'completed.json')['ok']
