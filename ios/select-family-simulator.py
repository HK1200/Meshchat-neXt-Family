# SPDX-License-Identifier: 0BSD
"""Select an installed simulator; retain the intended App Store display class."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import uuid


def select(inventory, family, *, store=False, phone_class='large', prefer_compact_pro=False):
    if family not in ('iPhone', 'iPad') or phone_class not in ('large', 'compact'):
        raise ValueError('Choose a supported simulator family and display class')
    candidates = []
    for runtime, devices in inventory.get('devices', {}).items():
        match = re.fullmatch(r'com\.apple\.CoreSimulator\.SimRuntime\.iOS-(\d+(?:-\d+)*)', runtime)
        if match is None:
            continue
        version = tuple(map(int, match[1].split('-')))
        if version < (17,):
            continue
        for device in devices:
            name = device.get('name', '')
            if not device.get('isAvailable') or not name.startswith(family + ' '):
                continue
            if store:
                if family == 'iPad' and not name.startswith('iPad Pro 13-inch'):
                    continue
                if family == 'iPhone':
                    suffix = ' Pro Max' if phone_class == 'large' else ' Pro'
                    if re.fullmatch(r'iPhone (?:1[5-9]|2[0-9])' + suffix, name) is None:
                        continue
            identifier = device['udid']
            # simctl accepts normalized UUIDs, but Xcode destination matching
            # requires the exact identifier spelling in the SDK inventory.
            if str(uuid.UUID(identifier)) != identifier.lower():
                raise ValueError('Expected the canonical installed simulator identifier')
            # Fresh Air simulators have also failed OS migration. Prefer the
            # compact Pro used by the native suite within the newest runtime.
            preferred = prefer_compact_pro and name.endswith(' Pro')
            candidates.append((version, preferred, name, identifier, runtime))
    if not candidates:
        raise ValueError('No compatible installed simulator for the requested display class')
    _, _, name, identifier, runtime = max(candidates)
    display = ('13-inch' if family == 'iPad' else ('6.9-inch' if phone_class == 'large' else '6.3-inch')) if store else 'functional-test'
    return dict(simulator=identifier, name=name, runtime=runtime, family=family,
                store_capture=store, display_class=display, physical_device=False)


def fresh_phone(inventory, target):
    if target['family'] != 'iPhone' or target['store_capture']:
        raise ValueError('Fresh phones are for functional iPhone runs only')
    helper = Path(__file__).parent / 'NextRuntimeProbe' / 'fresh-simulator.py'
    created = subprocess.check_output(
        [sys.executable, str(helper), target['simulator'], target['family']], text=True).strip()
    existing = {row['udid'].lower() for rows in inventory['devices'].values() for row in rows}
    if str(uuid.UUID(created)) != created.lower() or created.lower() in existing:
        raise ValueError('Expected a new disposable simulator identifier')
    return dict(target, template_simulator=target['simulator'], simulator=created)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('family', choices=('iPhone', 'iPad'))
    parser.add_argument('--fresh-phone', action='store_true')
    parser.add_argument('--store', action='store_true')
    parser.add_argument('--phone-class', choices=('large', 'compact'), default='large')
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    inventory = json.load(sys.stdin)
    result = select(inventory, args.family, store=args.store, phone_class=args.phone_class,
                    prefer_compact_pro=args.fresh_phone)
    if args.fresh_phone:
        result = fresh_phone(inventory, result)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2) + '\n')
    print(result['simulator'])
