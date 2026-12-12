# SPDX-License-Identifier: 0BSD
"""Explain the mobile RNSh contract and keep shared terminal controls usable."""
import hashlib
from pathlib import Path

CHUNK = 'assets/RNSHManagerPage-CRF-E5hW.js'
SHA256 = '26ff00376942de805e3ae9673ff16427f04d2ca2e35e932a2374f40c54da42f2'
SHARED_CHUNK = 'assets/shared-async-tRw8b6ol.js'
CONTROLS = (
    ('Rq={class:"min-w-0 flex-1 flex items-center gap-1.5"}',
     'Rq={class:"min-w-0 flex-1 flex items-center gap-1.5",style:{"flex-basis":"12rem","min-width":"min(100%,12rem)"}}'),
    ('Lq={class:"flex flex-wrap items-center gap-1 sm:gap-2 shrink-0"}',
     'Lq={class:"flex flex-wrap items-center gap-1 sm:gap-2 shrink-0",style:{"max-width":"100%"}}'),
)
BEFORE = 'return C(),F("div",L,['
NOTICE = ('Connect to remote RNSh hosts using this app’s identity and interfaces. '
          'Sessions run while neXt is active. Hosting a local shell requires desktop neXt. '
          'Saved sessions do not run commands again until you press Start.')


def rewrite(source):
    if source.count(BEFORE) != 1:
        raise ValueError('The pinned terminal page changed; review its mobile guidance')
    import json
    after = BEFORE + 'v("p",{class:"px-3 py-2 text-sm text-sem-fg-muted border-b border-sem-border",role:"note"},' + json.dumps(NOTICE) + '),'
    return source.replace(BEFORE, after)


def rewrite_controls(source):
    # Other verified adapters modify this chunk too. Validate both original
    # terminal declarations before changing either; all handlers stay intact.
    if any(source.count(before) != 1 for before, _ in CONTROLS):
        raise ValueError('The pinned terminal controls changed; review their layout')
    for before, after in CONTROLS:
        source = source.replace(before, after)
    return source


def stage(folder):
    path = Path(folder) / CHUNK
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError('The pinned terminal frontend checksum changed')
    path.write_text(rewrite(data.decode()))


def stage_controls(folder):
    # Run after the checksum-verified update adapter, so this independent layout
    # repair does not relax or change any existing native staging checksum.
    shared = Path(folder) / SHARED_CHUNK
    shared.write_text(rewrite_controls(shared.read_text()))


if __name__ == '__main__':
    import sys
    if len(sys.argv) == 3 and sys.argv[2] == '--controls':
        stage_controls(sys.argv[1])
    elif len(sys.argv) == 2:
        stage(sys.argv[1])
    else:
        raise SystemExit('Pass the frontend folder, optionally followed by --controls')
