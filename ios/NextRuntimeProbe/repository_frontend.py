# SPDX-License-Identifier: 0BSD
"""Describe the actual iOS repository scope in the checksum-pinned page."""

import hashlib
from pathlib import Path

CHUNK = "assets/RepositoryServerPage-D54HB9Xa.js"
SHA256 = "c44bff9780156c27fb43f4bfc5bebe46244c999520001366dbc295a63bd95dcc"
DESCRIPTION = "Share files you choose over HTTP while neXt is running. Other devices can download them after you start the server."


def stage(folder):
    path = Path(folder) / CHUNK
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("The pinned repository interface changed")
    source = raw.decode()
    before = 'description:t.$t("tools.repository_server.description")'
    if source.count(before) != 1:
        raise ValueError("The pinned repository description changed")
    import json

    source = source.replace(before, "description:" + json.dumps(DESCRIPTION))
    path.write_text(source)
    return dict(
        source_sha256=SHA256,
        staged_sha256=hashlib.sha256(source.encode()).hexdigest(),
        explicit_http_start=True,
        chosen_files_only=True,
    )


if __name__ == "__main__":
    import json
    import sys

    print(json.dumps(stage(sys.argv[1])))
