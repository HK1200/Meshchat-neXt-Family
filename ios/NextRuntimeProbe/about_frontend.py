# SPDX-License-Identifier: 0BSD
"""Use real iOS app information instead of unsupported desktop diagnostics."""
import hashlib
from pathlib import Path

CHUNK = 'assets/AboutPage-Csvw8Blx.js'
SHA256 = 'b5faf913137535a3c9b274dd54aded8b9c1d59f5877d0f79810282a355270f2d'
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
