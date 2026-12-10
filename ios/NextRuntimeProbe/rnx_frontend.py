# SPDX-License-Identifier: 0BSD
"""Use the released RNX client controls with an explicit mobile client contract."""

import hashlib
import json
from pathlib import Path

CHUNK = "assets/RNXManagerPage-D17VnHfn.js"
SHA256 = "6b6f5994244f805e73960519ac2317dba6423c9868bd93a0260dce6e58e78b6d"
LISTENER = ',{id:"listen",label:"rnx.tab_listen",shortLabel:"rnx.tab_listen_short",icon:"access-point-network"}'
DESCRIPTION = (
    'headerDescription(){return this.isNarrowScreen?"":this.$t("rnx.description")}'
)
NOTICE = "Run commands on a remote RNX host using this app’s saved connections. Stop disconnects here; a remote command may continue."


def rewrite(source):
    if source.count(LISTENER) != 1 or source.count(DESCRIPTION) != 1:
        raise ValueError(
            "The pinned RNX client component changed; review its mobile contract"
        )
    source = source.replace(LISTENER, "", 1).replace(
        DESCRIPTION, "headerDescription(){return " + json.dumps(NOTICE) + "}", 1
    )
    # Return dismisses the keyboard without starting a command. The explicit
    # Create and start button remains the only execution action on this form.
    for key, count in [
        ("name_placeholder", 2),
        ("destination_placeholder", 1),
        ("command_placeholder", 1),
    ]:
        original = 'placeholder:e.$t("rnx.' + key + '")'
        if source.count(original) != count:
            raise ValueError("The pinned RNX keyboard controls changed")
        source = source.replace(
            original, original + ',onKeydown:e=>{e.key==="Enter"&&e.target.blur()}'
        )
    return source


def stage(folder):
    path = Path(folder) / CHUNK
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("The pinned RNX frontend checksum changed")
    changed = rewrite(data.decode()).encode()
    path.write_bytes(changed)
    return {
        "source_sha256": SHA256,
        "staged_sha256": hashlib.sha256(changed).hexdigest(),
        "remote_execute_and_interactive_client_preserved": True,
        "local_listener_offered": False,
    }


if __name__ == "__main__":
    import sys

    print(json.dumps(stage(sys.argv[1])))
