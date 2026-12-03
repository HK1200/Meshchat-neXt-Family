"""Capture only the failed disposable simulator app; never inspect a device."""
import json
from pathlib import Path
import re
import subprocess
import sys


def capture(destination, prefix, *, run=subprocess.run, platform=sys.platform):
    report = {'captured': False, 'physical_device_touched': False}
    output = Path(str(prefix) + '-startup-sample.txt')
    try:
        match = re.fullmatch(r'platform=iOS Simulator,arch=(?:arm64|x86_64),id=([0-9A-Fa-f-]{36})', destination)
        if platform != 'darwin' or not match:
            report['reason'] = 'not-an-owned-simulator-destination'
            return report
        device = match.group(1)
        # Simulator processes have the exact disposable UDID in their installed
        # executable path. Do not save or sample the host's other process data.
        processes = run(['ps', '-axo', 'pid=,command='], capture_output=True,
                        text=True, timeout=10, check=True).stdout
        pattern = re.compile(r'^\s*(\d+)\s+[^\n]*/CoreSimulator/Devices/' + re.escape(device) +
            r'/data/Containers/Bundle/Application/[0-9A-Fa-f-]+/NextRuntimeProbe\.app/NextRuntimeProbe(?:\s|$)')
        matches = [m for line in processes.splitlines() if (m := pattern.match(line))]
        if len(matches) != 1:
            report['reason'] = 'exact-simulator-app-not-running'
            return report
        process = matches[0].group(1)
        result = run(['/usr/bin/sample', process, '3', '-file', str(output)],
                     capture_output=True, text=True, timeout=20, check=False)
        report.update(captured=result.returncode == 0 and output.is_file(),
                      simulator=device, pid=int(process), sample_exit=result.returncode)
    except (OSError, subprocess.SubprocessError) as error:
        report['reason'] = type(error).__name__
    finally:
        Path(str(prefix) + '-startup-sample.json').write_text(json.dumps(report) + '\n')
    return report
