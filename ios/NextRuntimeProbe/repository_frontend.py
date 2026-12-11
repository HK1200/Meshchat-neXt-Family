# SPDX-License-Identifier: 0BSD
"""Describe the actual iOS repository scope in the checksum-pinned page."""

import ast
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

    tree = ast.parse(Path(__file__).with_name("repository_runtime.py").read_text())
    catalog = next(
        ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(name, ast.Name) and name.id == "BUNDLED_PACKAGES"
            for name in node.targets
        )
    )
    assert len(catalog) == 5
    for name, digest in catalog.items():
        package = Path(folder) / "repository-server-bundled" / "bundled" / name
        if package.is_symlink() or not package.is_file():
            raise ValueError("The shipped repository package changed: " + name)
        with package.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError("The shipped repository package changed: " + name)
    source = source.replace(before, "description:" + json.dumps(DESCRIPTION))
    # Keep native accessibility queries attached while the editable value changes.
    for binding, label in [
        ("httpHost", "Repository listen address"),
        ("httpPort", "Repository port"),
    ]:
        before = (
            '"onUpdate:modelValue":e[' + ("0" if binding == "httpHost" else "1") + "]"
        )
        if source.count(before) != 1:
            raise ValueError("The pinned repository input changed")
        source = source.replace(
            before, '"aria-label":' + json.dumps(label) + "," + before
        )
    path.write_text(source)
    return dict(
        source_sha256=SHA256,
        staged_sha256=hashlib.sha256(source.encode()).hexdigest(),
        shipped_packages_verified=5,
        explicit_http_start=True,
        chosen_files_only=True,
    )


if __name__ == "__main__":
    import json
    import sys

    print(json.dumps(stage(sys.argv[1])))
