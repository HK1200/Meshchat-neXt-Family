# SPDX-License-Identifier: 0BSD
"""Use real iOS app information instead of unsupported desktop diagnostics."""
import hashlib
from pathlib import Path

CHUNK = 'assets/AboutPage-C94dedX4.js'
SHA256 = '1dbd0bb72c13282708a040e3ce33fad90ac265887231f5d28089278848caa48f'
EXPORT = 'export{En as default};'


def stage(frontend):
    target = Path(frontend) / CHUNK
    data = target.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256 or data.count(EXPORT.encode()) != 1:
        raise ValueError('The pinned About page changed; review the native information view')
    notes = Path(__file__).with_name('next-release-notes.md').read_bytes()
    import json
    provenance = json.loads(Path(__file__).with_name('next-release-notes-provenance.json').read_text())
    if hashlib.sha256(notes).hexdigest() != provenance['sha256']:
        raise ValueError('The pinned release notes changed')
    (Path(frontend) / 'next-release-notes.md').write_bytes(notes)
    view = Path(__file__).with_name('about-native-view.js').read_text()
    target.write_text(data.decode().replace(EXPORT, view + '\n' + EXPORT))


if __name__ == '__main__':
    import sys
    stage(sys.argv[1])
