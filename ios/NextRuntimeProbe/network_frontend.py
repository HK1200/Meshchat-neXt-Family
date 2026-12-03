# SPDX-License-Identifier: 0BSD
"""Keep local path mutations separate from the released remote read-only view."""
import hashlib
from pathlib import Path

CHUNK = 'assets/RNPathPage-CxxMkYbq.js'
SHA256 = '294bce81c0a9b1b08314d863dc07b1518e0ed5bd4f7d61fde26ac42655bf70cb'
ACTIONS = ('async dropPath(e){', 'async requestPath(){', 'async dropAllVia(){', 'async dropAnnounceQueues(){')
NOTICE = 'Return to the local view before changing local paths or announce queues.'


def rewrite(source):
    import json
    guard = 'if((this.remoteHash||"").trim())return void r.error(' + json.dumps(NOTICE) + ');'
    for marker in ACTIONS:
        if source.count(marker) != 1:
            raise ValueError('The pinned path actions changed; review their local/remote boundary')
        source = source.replace(marker, marker + guard)
    return source


def stage(folder):
    path = Path(folder) / CHUNK
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError('The pinned network-tool frontend checksum changed')
    path.write_text(rewrite(data.decode()))


if __name__ == '__main__':
    import sys
    stage(sys.argv[1])
