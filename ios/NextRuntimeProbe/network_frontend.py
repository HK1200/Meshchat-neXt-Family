# SPDX-License-Identifier: 0BSD
"""Keep local path mutations separate from the released remote read-only view."""
import hashlib
from pathlib import Path

CHUNK = 'assets/RNPathPage-C27eRPmM.js'
SHA256 = 'ba38d6f19f2fdd6dfdc538898e46408536065ae334d1c595ceb43586ef76ed7e'
ACTIONS = ('async dropPath(e){', 'async requestPath(){', 'async dropAllVia(){', 'async dropAnnounceQueues(){')
NOTICE = 'Return to the local view before changing local paths or announce queues.'


def rewrite(source):
    import json
    guard = 'if((this.remoteHash||"").trim())return void n.error(' + json.dumps(NOTICE) + ');'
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
