"""Bound simulator OS boot before app tests; never accept a partial boot."""
import argparse
import json
import re
from pathlib import Path
import subprocess
import time
import uuid


# Intel hosted simulators can spend more than eight minutes in first-boot OS
# migration. App-test deadlines remain separate; only terminal boot success is
# accepted and every timed-out boot still fails with its original diagnostics.
MAX_BOOT_SECONDS = 900


def boot(identifier, report, *, timeout=MAX_BOOT_SECONDS, command=None):
    identifier = str(uuid.UUID(identifier))
    report = Path(report)
    if not 0 < timeout <= MAX_BOOT_SECONDS:
        raise ValueError('Simulator boot requires a bounded positive deadline')
    arguments = command or ['xcrun', 'simctl', 'bootstatus', identifier, '-b']
    started = time.monotonic()
    print(json.dumps({'phase': 'simulator_os_boot', 'simulator': identifier,
                      'app_tests_started': False}), flush=True)
    process = subprocess.Popen(arguments, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    expired = False
    try:
        output, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        expired = True
        process.terminate()
        try:
            output, _ = process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            output, _ = process.communicate(timeout=10)
    elapsed = time.monotonic() - started
    report.parent.mkdir(parents=True, exist_ok=True)
    log = report.with_suffix('.log')
    log.write_bytes(output[-524288:])
    # simctl can exit zero after a terminal migration failure. When it
    # reports progress, require the final status to be Finished. Already
    # booted devices can return success without any progress records.
    statuses = re.findall(rb'Status=(-?\d+),\s*isTerminal=(YES|NO)\b', output)
    finished = not statuses or statuses[-1] in ((b'4294967295', b'YES'), (b'-1', b'YES'))
    result = {'phase': 'simulator_os_boot', 'simulator': identifier,
              'app_tests_started': False, 'deadline_seconds': timeout,
              'elapsed_seconds': round(elapsed, 3), 'returncode': process.returncode,
              'timed_out': expired, 'ok': not expired and process.returncode == 0 and finished,
              'log': log.name, 'output_truncated': len(output) > 524288}
    report.write_text(json.dumps(result, indent=2) + '\n')
    if not result['ok']:
        raise RuntimeError('Simulator OS boot failed before app tests; see ' + str(report))
    print(json.dumps(result), flush=True)
    return result


def remove_owned(identifier):
    identifier = str(uuid.UUID(identifier))
    results = {}
    for operation in ('shutdown', 'delete'):
        try:
            value = subprocess.run(['xcrun', 'simctl', operation, identifier],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
                                   timeout=30, check=False)
            results[operation] = value.returncode
        except subprocess.TimeoutExpired:
            results[operation] = 'timed_out'
    print(json.dumps({'owned_simulator': identifier, 'cleanup': results}), flush=True)
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('simulator')
    parser.add_argument('report', type=Path, nargs='?')
    parser.add_argument('--cleanup-owned', action='store_true')
    options = parser.parse_args()
    if options.cleanup_owned:
        remove_owned(options.simulator)
    elif options.report is None:
        parser.error('A retained boot report is required')
    else:
        boot(options.simulator, options.report)
