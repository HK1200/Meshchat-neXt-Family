"""Export the real one-journey diagnostic, never a complete-release proof."""
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys

HERE = Path(__file__).resolve().parent
RUNNER = runpy.run_path(str(HERE / 'run-ui-cases.py'))
CASE = 'testIdentityBackupUsesTheRunningIdentityWithoutChangingIt'


def panel_events(raw):
    events = json.loads(raw)
    if (len(raw) >= 65536 or not isinstance(events, list) or len(events) > 64
            or not all(isinstance(v, dict) and set(v) == {'event', 'recordedAt', 'mainThread'}
                       and isinstance(v['event'], str) and len(v['event']) < 80 for v in events)):
        raise ValueError('Invalid native panel state')
    return {event['event'] for event in events}


def verify(source, plan, summary, tree, raw):
    """Bind the diagnostic to the same Swift source and exact case as the runner."""
    names = RUNNER['case_names'](source)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if (CASE not in names or len(names) < 2 or plan.get('source_sha256') != digest
            or type(plan.get('all_source_case_count')) is not int
            or plan['all_source_case_count'] != len(names)):
        raise ValueError('Diagnostic source or full UI case count changed')
    if (plan.get('diagnostic_subset') is not True or plan.get('public_release_qualified') is not False
            or plan.get('cases') != [CASE] or plan.get('verified') != [CASE] or 'failure' in plan):
        raise ValueError('Expected only the original toolbar diagnostic')
    if not isinstance(tree.get('cases'), list) or len(tree['cases']) != 1:
        raise ValueError('Expected exactly one UI case result')
    RUNNER['passed_case'](summary, tree, CASE, names)
    if not {'tap-alerts', 'selected-alerts', 'sheet-alerts-appear'} <= panel_events(raw):
        raise ValueError('Missing toolbar events')
    return dict(ok=True, diagnostic_subset=True, public_release_qualified=False,
                actual_UI_cases=1, full_UI_cases_required=len(names),
                all_full_UI_cases_still_required=True, source_sha256=digest,
                event_file_sha256=hashlib.sha256(raw).hexdigest(),
                original_single_tap_and_all_identity_assertions_retained=True,
                physical_device_touched=False)


def collect(binding, root, device):
    udid = json.loads(binding.read_text())['simulator']
    if device not in ('iPhone', 'iPad') or not re.fullmatch(r'[a-fA-F0-9-]{36}', udid):
        raise ValueError('Invalid simulator binding')
    path = subprocess.check_output(['xcrun', 'simctl', 'get_app_container', udid,
                                    'org.meshchat.next.ios.runtimeprobe', 'data'],
                                   text=True, timeout=20).strip()
    state = Path(path) / 'Library/Application Support/next-native-panel-state.json'
    if ('/coresimulator/devices/' + udid.lower() + '/' not in path.lower()
            or not state.is_file() or state.is_symlink() or state.stat().st_size >= 65536):
        raise ValueError('Invalid simulator panel state file')
    raw = state.read_bytes()
    panel_events(raw)
    (root / f'{device}-native-panel-state.json').write_bytes(raw)

    def read(name):
        return json.loads((root / f'{device}-ui-{name}.json').read_text())

    proof = verify(HERE / 'Tests/ProbeUITests.swift', read('plan'), read('summary'), read('tests'), raw)
    (root / f'{device}-toolbar-diagnostic-proof.json').write_text(json.dumps(proof, indent=2) + '\n')
    print(json.dumps(proof))


if __name__ == '__main__':
    collect(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
