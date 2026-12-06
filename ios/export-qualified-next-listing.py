"""Export an actual retained screenshot from each exact qualified simulator result.

This reads immutable synthetic test results. It does not rebuild an app, run a
simulator, connect to a device, sign, enroll, or submit an Apple listing.
"""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import struct
import subprocess
import tempfile
import zipfile

REPO = "HK1200/Meshchat-neXt-Family"
SOURCE = "816e51366a33ddb1fe85fbfb9de5a800e6ecbf82"
RUN = 47579040133
CASE = "testContactCodeImportReviewsExistingContactWithoutRequestingCamera"
ORIGINALS = {
    "iPhone": (
        15959512708,
        254546837,
        "0bb1b316e4d3f69eca4c4705fc0bb11e2a58cafa2ed562b36e10653f3238b568",
    ),
    "iPad": (
        15959502718,
        832905266,
        "01fbdb7877ec6cedf99e904dae7e50aac032ec90c25f15a77f48ec3b036551ba",
    ),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def api(path):
    return json.loads(
        subprocess.check_output(["gh", "api", "repos/" + REPO + "/" + path], timeout=60)
    )


def checked_member(name):
    path = PurePosixPath(name)
    require(
        bool(name)
        and not path.is_absolute()
        and ".." not in path.parts
        and "\\" not in name
        and "\0" not in name,
        "Unsafe result member",
    )
    return path


def extract_case(archive, destination, device):
    _, size, digest = ORIGINALS[device]
    require(archive.stat().st_size == size, "Original artifact size changed")
    with archive.open("rb") as stream:
        require(
            hashlib.file_digest(stream, "sha256").hexdigest() == digest,
            "Original artifact digest changed",
        )
    with zipfile.ZipFile(archive) as source:
        infos = source.infolist()
        require(
            len({x.filename for x in infos}) == len(infos), "Duplicate artifact member"
        )
        ending = "-" + CASE + ".xcresult/"
        prefixes = {
            x.filename.split(ending, 1)[0] + ending
            for x in infos
            if ending in x.filename
        }
        require(len(prefixes) == 1, "Require exactly one qualified screenshot case")
        prefix = prefixes.pop()
        checked_member(prefix)
        summary = json.loads(source.read(prefix.rstrip("/") + "-summary.json"))
        require(
            summary.get("result") == "Passed"
            and summary.get("totalTestCount") == 1
            and summary.get("passedTests") == 1
            and summary.get("failedTests") == 0
            and summary.get("skippedTests") == 0,
            "The actual screenshot case must have passed exactly once",
        )
        selected = [x for x in infos if x.filename.startswith(prefix)]
        require(
            selected and sum(x.file_size for x in selected) < 200 * 1024**2,
            "Unexpected result size",
        )
        for item in selected:
            checked_member(item.filename)
            require(
                not stat.S_ISLNK(item.external_attr >> 16), "Result links are forbidden"
            )
            require(item.file_size <= 128 * 1024**2, "Unexpected result member size")
        target = destination / (device + ".xcresult")
        target.mkdir(mode=0o700)
        for item in selected:
            relative = item.filename[len(prefix) :]
            if not relative:
                continue
            relative = checked_member(relative)
            local = target / relative
            if item.is_dir():
                local.mkdir(parents=True, exist_ok=True, mode=0o700)
            else:
                local.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                with source.open(item) as incoming, local.open("xb") as outgoing:
                    shutil.copyfileobj(incoming, outgoing, 65536)
                local.chmod(0o600)
        return target


def actual_header(exported):
    manifest = json.loads((exported / "manifest.json").read_text())
    candidates = []

    def walk(value):
        if isinstance(value, dict):
            name = value.get("suggestedHumanReadableName", "")
            if isinstance(name, str) and re.match(
                r"^Compact native header(?:[._ -]|$)", name
            ):
                filename = value.get("exportedFileName")
                require(isinstance(filename, str), "Missing exported screenshot name")
                candidates.append(exported / checked_member(filename))
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(manifest)
    require(len(candidates) == 1, "Require the one actual retained header attachment")
    image = candidates[0]
    require(image.is_file() and not image.is_symlink(), "Missing actual screenshot")
    raw = image.read_bytes()
    require(
        raw.startswith(b"\x89PNG\r\n\x1a\n") and raw[12:16] == b"IHDR",
        "The retained attachment is not PNG",
    )
    width, height = struct.unpack(">II", raw[16:24])
    require(
        700 <= width <= 4096 and 1000 <= height <= 4096,
        "Unexpected full-display screenshot dimensions",
    )
    return image, width, height


def export(device, output, local_archive=None):
    artifact_id, size, digest = ORIGINALS[device]
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    with tempfile.TemporaryDirectory(
        prefix="qualified-next-", dir=output.parent
    ) as scratch:
        scratch = Path(scratch)
        if local_archive is None:
            run = api("actions/runs/" + str(RUN))
            require(
                run["head_sha"] == SOURCE
                and run["status"] == "completed"
                and run["conclusion"] == "success",
                "Qualified run changed",
            )
            artifact = api("actions/artifacts/" + str(artifact_id))
            require(
                artifact["id"] == artifact_id
                and artifact["size_in_bytes"] == size
                and artifact["digest"] == "sha256:" + digest
                and not artifact["expired"]
                and artifact["workflow_run"]["id"] == RUN
                and artifact["workflow_run"]["head_sha"] == SOURCE,
                "Original artifact provenance changed",
            )
            archive = scratch / "original.zip"
            with archive.open("xb") as stream:
                subprocess.run(
                    [
                        "gh",
                        "api",
                        "repos/"
                        + REPO
                        + "/actions/artifacts/"
                        + str(artifact_id)
                        + "/zip",
                    ],
                    stdout=stream,
                    check=True,
                    timeout=600,
                )
        else:
            archive = local_archive.resolve()
        bundle = extract_case(archive, scratch, device)
        exported = scratch / "attachments"
        subprocess.run(
            [
                "xcrun",
                "xcresulttool",
                "export",
                "attachments",
                "--path",
                str(bundle),
                "--output-path",
                str(exported),
            ],
            check=True,
            timeout=180,
        )
        image, width, height = actual_header(exported)
        target = output / ("next-" + device + "-actual-native-header.png")
        shutil.copy2(image, target)
        proof = dict(
            source=SOURCE,
            run=RUN,
            artifact_id=artifact_id,
            original_artifact_sha256=digest,
            original_artifact_size=size,
            original_passed_case=CASE,
            actual_retained_attachment="Compact native header",
            device=device,
            build="600.1",
            version="0.1.44",
            width=width,
            height=height,
            image_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
            actual_full_display_capture=True,
            image_edited=False,
            clean_visual_review_pending=True,
            app_rebuilt=False,
            physical_device_used=False,
            Apple_enrollment=False,
        )
        (output / "capture-proof.json").write_text(json.dumps(proof, indent=2) + "\n")
        print(json.dumps(proof), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=sorted(ORIGINALS), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--local-archive", type=Path)
    args = parser.parse_args()
    export(args.device, args.output, args.local_archive)
