"""Content-free inventory of a disposable simulator's encrypted backup staging."""

import json
import os
from pathlib import Path
import re
import stat
import sys


def inventory(cache):
    entries = []
    for folder in sorted(cache.iterdir(), key=lambda p: p.name):
        if not re.fullmatch(r"next-profile-[0-9A-Fa-f-]{36}", folder.name):
            continue
        mode = folder.lstat().st_mode
        if not stat.S_ISDIR(mode) or stat.S_ISLNK(mode):
            continue
        if len(entries) == 16:
            raise ValueError("Unexpected staging count in the disposable profile")
        archive = folder / "Meshchat-neXt-private.nxtbackup"
        row = {"archive_exists": archive.exists(), "regular_file": False}
        if archive.exists():
            details = archive.lstat()
            row["regular_file"] = stat.S_ISREG(details.st_mode)
            if row["regular_file"]:
                row.update(bytes=details.st_size, readable=os.access(archive, os.R_OK))
        entries.append(row)
    return dict(
        staging_count=len(entries),
        archives=entries,
        private_contents_copied=False,
        paths_filenames_passwords_or_keys_recorded=False,
    )


if __name__ == "__main__":
    app_data, output = map(Path, sys.argv[1:])
    cache = app_data / "Library/Caches"
    if not app_data.is_absolute() or not cache.is_dir() or cache.is_symlink():
        raise ValueError("Require the owned simulator's app cache")
    output.write_text(json.dumps(inventory(cache), indent=2) + "\n")
