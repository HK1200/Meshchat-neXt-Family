# SPDX-License-Identifier: 0BSD
"""Keep local path mutations separate from the released remote read-only view."""
import hashlib
from pathlib import Path

CHUNK = 'assets/RNPathPage-gHO2KVVP.js'
SHA256 = '474f5e6dbe8f06b5585c0a2c4f67fd504c5b87797d8ddd882ac3f56bf912d1a9'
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
