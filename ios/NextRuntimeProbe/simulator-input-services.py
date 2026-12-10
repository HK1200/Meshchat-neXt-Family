"""Seed public test inputs in one owned simulator, never a device."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('owned_normal_start', HERE/'prepare-simulator-app.py')
normal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(normal)
MAX_SECONDS = 60


def configure(binding, peer, report, *, run=subprocess.run,
              clock=time.monotonic, sleep=time.sleep, clipboard_only=False):
    identifier = normal.owned(binding['inventory'], binding['simulator'])
    parts = [part.lower() for part in Path(binding['container']).parts]
    if not any(parts[i:i+3] == ['coresimulator', 'devices', identifier]
               for i in range(len(parts)-2)):
        raise ValueError('Only the owned simulator container is permitted')
    if (peer.get('host') != '127.0.0.1' or peer.get('stampCost') != 8
            or peer.get('requiresValidStamps') is not True
            or peer.get('includesReplyTickets') is not True
            or not isinstance(peer.get('address'), str)
            or not re.fullmatch('[a-f0-9]{32}', peer['address'])):
        raise ValueError('Only the private signed-message fixture is permitted')
    expected = 'lxmf://' + peer['address']
    started = clock()
    deadline = started + MAX_SECONDS
    report.update(ok=False, maximum_seconds=MAX_SECONDS,
                  physical_device_touched=False, host_clipboard_touched=False,
                  app_profiles_changed=False, permissions_changed=False, commands=[])

    def command(phase, arguments, *, data=None, maximum_command_seconds=15):
        for attempt in range(1, 17):
            remaining = deadline-clock()
            if remaining <= 0:
                raise TimeoutError('Simulator input setup exhausted its bounded deadline')
            record = dict(phase=phase, attempt=attempt, ok=False)
            report['commands'].append(record)
            report['phase'] = phase
            try:
                result = run(['xcrun', 'simctl', *arguments], input=data,
                             capture_output=True, text=True,
                             timeout=min(maximum_command_seconds, remaining), check=False)
                record['returncode'] = result.returncode
                if result.returncode == 0:
                    record['ok'] = True
                    return result.stdout
                # Retry only CoreSimulator's transient timeout, not permissions,
                # foreign input, unavailable devices or a failed app assertion.
                error = result.stderr.lower()
                transient = ('nsposixerrordomain' in error and 'code=60' in error
                             and 'timed out' in error)
            except subprocess.TimeoutExpired:
                record['command_deadline_expired'] = True
                transient = True
            record['transient_timeout'] = transient
            if not transient or attempt == 16:
                raise RuntimeError('Simulator input command failed: ' + phase)
            remaining = deadline-clock()
            if remaining > 0:
                # A completed simctl command may return POSIX60 immediately
                # while its pasteboard service is still becoming available.
                # Keep the original total60-second deadline, rather than
                # abandoning it after three fast errors in about ten seconds.
                sleep(min(2 ** min(attempt - 1, 3), remaining))
        raise AssertionError('No simulator input result')

    command('write_owned_simulator_clipboard', ['pbcopy', identifier], data=expected)
    # CoreSimulator's separate pbpaste service can hang even after pbcopy
    # succeeds. Verify these bytes through the unchanged real Paste-button UI
    # case, which requires its displayed address to equal the private fixture.
    # Seeding success here is not an import or application qualification.
    report['exact_public_contact_read_back'] = False
    report['contact_verification'] = 'required_native_Paste_button_UI_case'
    # A cold location service can outlive a short individual command. Let its
    # single acknowledgement use the remaining ORIGINAL setup budget rather
    # than repeatedly killing it after 15 seconds. Zero exit status and the
    # unchanged signed-location UI receipt are still required; no extra time.
    if not clipboard_only:
        command('set_synthetic_simulator_location',
                ['location', identifier, 'set', '48.7500000,-122.4800000'],
                maximum_command_seconds=MAX_SECONDS)
    report.update(ok=True, clipboard_only=clipboard_only, phase='owned_simulator_inputs_seeded',
                  elapsed_seconds=round(clock()-started, 3))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binding', type=Path)
    parser.add_argument('peer', type=Path)
    parser.add_argument('report', type=Path)
    args = parser.parse_args()
    if sys.platform != 'darwin':
        parser.error('This command is only for an owned macOS simulator')
    def read_record(path, maximum):
        if not path.is_file() or not 0 < path.stat().st_size <= maximum:
            return None
        return json.loads(path.read_text())
    binding = read_record(args.binding, 65536)
    peer = read_record(args.peer, 4096)
    if not isinstance(binding, dict) or not isinstance(peer, dict):
        parser.error('Bounded simulator and private peer records are required')
    report = dict(ok=False)
    try:
        configure(binding, peer, report)
    finally:
        args.report.write_text(json.dumps(report, indent=2)+'\n')
        print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
