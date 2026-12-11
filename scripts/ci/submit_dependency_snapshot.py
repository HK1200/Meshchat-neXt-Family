"""Submit a dependency snapshot, retrying only transient API/transport failures."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


def transient_error(message):
    status = re.search(r"\(HTTP ([0-9]{3})\)", message)
    if status:
        return int(status[1]) == 429 or 500 <= int(status[1]) < 600
    return any(text in message.lower() for text in (
        "unexpected end of json input", "tls handshake timeout", "i/o timeout",
        "context deadline exceeded", "connection reset by peer", "connection timed out",
    ))


def submit(path, repository, *, run=subprocess.run, sleep=time.sleep):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Use the workflow's owner/repository name")
    path = Path(path)
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(snapshot, dict) or not snapshot.get("manifests"):
        raise ValueError("The generated dependency snapshot must contain manifests")
    command = ["gh", "api", "--method", "POST",
               "repos/" + repository + "/dependency-graph/snapshots", "--input", str(path)]
    for attempt in range(3):
        try:
            result = run(command, capture_output=True, text=True, timeout=45)
        except subprocess.TimeoutExpired:
            if attempt == 2:
                print("Dependency submission timed out after three attempts", file=sys.stderr)
                return 1
        else:
            if result.returncode == 0:
                sys.stdout.write(result.stdout)
                return 0
            if attempt == 2 or not transient_error(result.stderr):
                sys.stderr.write(result.stderr)
                return result.returncode
        # The same SHA, manifest and correlator are resubmitted. Do not regenerate
        # the snapshot between attempts or hide authentication/schema failures.
        print("Dependency service temporarily unavailable; retrying submission ("
              + str(attempt + 2) + "/3)", file=sys.stderr)
        sleep(attempt + 1)
    raise AssertionError("Unreachable dependency-submission state")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: submit_dependency_snapshot.py SNAPSHOT.json")
    raise SystemExit(submit(sys.argv[1], os.environ["GITHUB_REPOSITORY"]))
