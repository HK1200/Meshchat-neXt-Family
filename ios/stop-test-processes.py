"""Bound cleanup of recorded direct test children; never signal another owner."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import time


def inspect_children(pids):
    if not pids:
        return {}
    command = ['ps', '-p', ','.join(str(p) for p in sorted(pids)),
               '-o', 'pid=', '-o', 'ppid=', '-o', 'stat=']
    value = subprocess.run(command, capture_output=True, text=True, timeout=2, check=False)
    if value.returncode not in (0, 1):
        raise OSError('Unable to inspect recorded test children')
    result = {}
    for row in value.stdout.splitlines():
        pid, parent, state = row.split()
        pid, parent = int(pid), int(parent)
        if pid not in pids or pid in result:
            raise ValueError('Unexpected process inventory')
        result[pid] = (parent, state)
    return result


def stop(pids, parent, *, grace=5, force_grace=1, inspect=inspect_children,
         send=os.kill, clock=time.monotonic, pause=time.sleep):
    pids = set(pids)
    if (parent <= 1 or len(pids) > 16 or any(type(p) is not int or p <= 1 or
            p in (parent, os.getpid()) for p in pids) or not 0 <= grace <= 10 or
            not 0 <= force_grace <= 2):
        raise ValueError('Only recorded direct test children with bounded deadlines are allowed')
    results = {}
    pending = set(pids)

    def live():
        try:
            states = inspect(pending)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            for pid in pending:results[pid] = 'inspection-failed-' + type(error).__name__
            pending.clear()
            return set()
        for pid in tuple(pending):
            state = states.get(pid)
            if state is None:
                results.setdefault(pid, 'exited'); pending.remove(pid)
            elif state[0] != parent:
                results[pid] = 'not-owned'; pending.remove(pid)
            elif state[1].startswith('Z'):
                results.setdefault(pid, 'exited'); pending.remove(pid)
        return set(pending)

    def transmit(kind, label):
        # Refresh parent ownership immediately before every signal, including
        # escalation. A vanished/reparented PID must never be signalled again.
        for pid in live():
            try:
                send(pid, kind); results[pid] = label
            except ProcessLookupError:
                results[pid] = 'exited'; pending.remove(pid)
            except OSError as error:
                results[pid] = 'signal-failed-' + type(error).__name__; pending.remove(pid)

    def poll(seconds):
        deadline = clock() + seconds
        while live() and clock() < deadline:
            pause(min(.05, max(0, deadline - clock())))

    transmit(signal.SIGTERM, 'terminated')
    poll(grace)
    if pending:
        transmit(signal.SIGKILL, 'force-stopped')
        poll(force_grace)
    for pid in pending:results[pid] = 'unresponsive-after-kill'
    return {'ok': all(v in ('exited', 'not-owned', 'terminated', 'force-stopped')
                      for v in results.values()) and not pending,
            'parent': parent, 'children': results,
            'grace_seconds': grace, 'force_grace_seconds': force_grace,
            'unrecorded_processes_touched': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent', required=True, type=int)
    parser.add_argument('--report', type=Path)
    parser.add_argument('pids', nargs='*')
    args = parser.parse_args()
    if args.parent != os.getppid():
        parser.error('Cleanup must be launched by the recorded parent shell')
    report = stop([int(p) for p in args.pids if p], args.parent)
    if args.report:args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report), flush=True)
    raise SystemExit(0 if report['ok'] else 1)
