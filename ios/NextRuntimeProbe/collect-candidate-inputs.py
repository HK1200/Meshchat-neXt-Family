"""Collect only pinned public project CI inputs; never publish or run their code."""

import argparse
import hashlib
import json
import os
import stat
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

REPOSITORY = "HK1200/Meshchat-neXt"


class Unavailable(RuntimeError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def extract_member(archive, record, destination):
    with zipfile.ZipFile(archive) as bundle:
        entries = bundle.infolist()
        if len(entries) > 20000 or sum(x.file_size for x in entries) > 6 * 1024**3:
            raise ValueError("Candidate artifact is oversized")
        for item in entries:
            path = PurePosixPath(item.filename)
            if (
                path.is_absolute()
                or ".." in path.parts
                or "\\" in item.filename
                or stat.S_ISLNK(item.external_attr >> 16)
            ):
                raise ValueError("Unsafe candidate artifact member")
        matches = [x for x in entries if x.filename == record["member"]]
        if (
            len(matches) != 1
            or matches[0].file_size != record["size"]
            or not 0 < record["size"] <= 64 * 1024**2
        ):
            raise ValueError("Pinned candidate member missing or wrong size")
        if Path(record["name"]).name != record["name"]:
            raise ValueError("Unsafe output filename")
        path = destination / record["name"]
        if path.exists():
            raise ValueError("Never overwrite an earlier candidate")
        pending = path.with_suffix(path.suffix + ".part")
        try:
            with bundle.open(matches[0]) as source, pending.open("xb") as output:
                count = 0
                while chunk := source.read(1024 * 1024):
                    count += len(chunk)
                    if count > record["size"]:
                        raise ValueError("Pinned member size exceeded")
                    output.write(chunk)
            with pending.open("rb") as source:
                digest = hashlib.file_digest(source, "sha256").hexdigest()
            if digest != record["sha256"]:
                raise ValueError("Pinned candidate checksum differs")
            pending.replace(path)
        finally:
            if pending.exists():
                pending.unlink()
        return digest


def collect(plan, destination):
    if plan["repository"] != REPOSITORY:
        raise ValueError("Only the public neXt project is supported")
    token = os.environ.get("GH_TOKEN")
    if not token:
        raise Unavailable("A repository-scoped Actions token is required")
    opener = urllib.request.build_opener(NoRedirect())

    def request(path):
        url = "https://api.github.com/repos/" + REPOSITORY + "/" + path
        return opener.open(
            urllib.request.Request(
                url,
                headers={
                    "Authorization": "Bearer " + token,
                    "Accept": "application/vnd.github+json",
                    "User-Agent": "Family-iOS-candidate-check",
                },
            ),
            timeout=60,
        )

    report = []
    scratch = destination.parent / "candidate-downloads"
    scratch.mkdir(exist_ok=True)
    for row in plan["files"]:
        try:
            with request("actions/artifacts/" + str(row["artifact_id"])) as response:
                meta = json.load(response)
            if (
                meta["workflow_run"]["head_sha"] != plan["source"]
                or meta["workflow_run"]["id"] != plan["run"]
                or meta["expired"]
                or meta["name"] != row["artifact_name"]
                or meta["digest"] != "sha256:" + row["artifact_sha256"]
                or meta["size_in_bytes"] != row["artifact_size"]
            ):
                raise ValueError("Candidate artifact metadata changed")
            try:
                response = request(
                    "actions/artifacts/" + str(row["artifact_id"]) + "/zip"
                )
            except urllib.error.HTTPError as error:
                if error.code in (401, 403, 404):
                    raise Unavailable(
                        "This Actions token cannot read the public neXt artifact"
                    ) from None
                if error.code != 302:
                    raise
                redirect = error.headers.get("Location", "")
                parsed = urllib.parse.urlsplit(redirect)
                if (
                    parsed.scheme != "https"
                    or not parsed.hostname
                    or parsed.username
                    or parsed.password
                    or parsed.port not in (None, 443)
                    or not any(
                        parsed.hostname.endswith(s)
                        for s in (
                            ".blob.core.windows.net",
                            ".actions.githubusercontent.com",
                            ".githubusercontent.com",
                        )
                    )
                ):
                    raise ValueError("Untrusted artifact redirect")
                # Never forward GitHub credentials to the signed storage URL.
                response = opener.open(urllib.request.Request(redirect), timeout=180)
            with tempfile.TemporaryDirectory(
                prefix="pinned-", dir=scratch
            ) as temporary:
                archive = Path(temporary) / "original.zip"
                count = 0
                hasher = hashlib.sha256()
                with response, archive.open("xb") as output:
                    while chunk := response.read(1024 * 1024):
                        count += len(chunk)
                        if count > row["artifact_size"] or count > 2 * 1024**3:
                            raise ValueError("Artifact size limit exceeded")
                        hasher.update(chunk)
                        output.write(chunk)
                if (
                    count != row["artifact_size"]
                    or hasher.hexdigest() != row["artifact_sha256"]
                ):
                    raise ValueError("Original artifact digest differs")
                digest = extract_member(archive, row, destination)
            report.append(
                {
                    "name": row["name"],
                    "sha256": digest,
                    "original_artifact_id": row["artifact_id"],
                    "original_artifact_digest_verified": True,
                }
            )
        except urllib.error.HTTPError as error:
            if error.code in (401, 403, 404):
                raise Unavailable(
                    "This Actions token cannot read the public neXt artifact"
                ) from None
            raise
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    plan = json.loads(Path(__file__).with_name("candidate-inputs.json").read_text())
    proof = {
        "ok": False,
        "source": plan["source"],
        "run": plan["run"],
        "published": False,
    }
    code = 1
    try:
        proof["files"] = collect(plan, args.output)
        proof["ok"] = True
        code = 0
    except Unavailable as error:
        proof["unavailable"] = str(error)
        code = 2
    except Exception as error:
        proof["error"] = (
            str(error)
            if isinstance(error, ValueError)
            else type(error).__name__ + ": candidate verification failed"
        )
    (args.output / "proof.json").write_text(json.dumps(proof, indent=2) + "\n")
    print(
        json.dumps(
            {
                "collected": proof["ok"],
                "access_unavailable": "unavailable" in proof,
                "source": plan["source"],
            }
        )
    )
    raise SystemExit(code)
