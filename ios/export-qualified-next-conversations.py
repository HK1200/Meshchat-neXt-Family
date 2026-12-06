"""Export genuine named full-display captures from an immutable passed UI case."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location(
    "guarded_capture", HERE / "export-qualified-next-listing.py"
)
guards = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guards)
CASE = "testConversationSendsAndReceivesSignedLXMF"
LABELS = {
    "Signed private conversation light": "signed-chat-light",
    "Signed private conversation dark after restart": "signed-chat-dark",
    "Verified own contact QR": "contact-qr",
}


def actual_captures(exported):
    manifest = json.loads((exported / "manifest.json").read_text())
    candidates = {name: [] for name in LABELS}

    def walk(value):
        if isinstance(value, dict):
            suggested = value.get("suggestedHumanReadableName", "")
            for name in LABELS:
                if isinstance(suggested, str) and re.match(
                    r"^" + re.escape(name) + r"(?:[._ -]|$)", suggested
                ):
                    filename = value.get("exportedFileName")
                    guards.require(
                        isinstance(filename, str), "Missing original exported filename"
                    )
                    candidates[name].append(exported / guards.checked_member(filename))
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(manifest)
    result = []
    for name, found in candidates.items():
        guards.require(
            len(found) == 1, "Require exactly one original capture for " + name
        )
        image = found[0]
        guards.require(
            image.is_file() and not image.is_symlink(), "Missing original capture"
        )
        raw = image.read_bytes()
        guards.require(
            raw.startswith(b"\x89PNG\r\n\x1a\n") and raw[12:16] == b"IHDR",
            "Original capture is not PNG",
        )
        width, height = struct.unpack(">II", raw[16:24])
        guards.require(
            700 <= width <= 4096 and 1000 <= height <= 4096,
            "Unexpected full-display capture dimensions",
        )
        result.append((name, image, width, height))
    return result


def check_job(run, job, qualification):
    guards.require(
        run["head_sha"] == job["head_sha"] == qualification["source"]
        and run["id"] == job["run_id"] == qualification["run"]
        and run["status"] == "completed"
        and job["id"] == qualification["job"]
        and job["name"] == qualification["family"] + " neXt native and Messages"
        and job["status"] == "completed"
        and job["conclusion"] == "success",
        "The exact selected device job did not pass",
    )


def export(device, output):
    qualification = json.loads(
        (HERE / "qualified-next-conversation-results.json").read_text()
    )[device]
    source = qualification["source"]
    run_id = qualification["run"]
    artifact_id, size, digest = qualification["original"]
    guards.require(
        re.fullmatch(r"[0-9a-f]{40}", source) is not None, "Require an immutable source"
    )
    guards.require(
        re.fullmatch(r"[0-9a-f]{64}", digest) is not None,
        "Require an immutable artifact digest",
    )
    run = guards.api("actions/runs/" + str(run_id))
    # Screenshot qualification belongs to the exact successful device job.
    # Preserve the overall run's real result; a failed sibling is never passed.
    job = guards.api("actions/jobs/" + str(qualification["job"]))
    check_job(run, job, qualification)
    artifact = guards.api("actions/artifacts/" + str(artifact_id))
    guards.require(
        artifact["id"] == artifact_id
        and artifact["size_in_bytes"] == size
        and artifact["digest"] == "sha256:" + digest
        and not artifact["expired"]
        and artifact["workflow_run"]["id"] == run_id
        and artifact["workflow_run"]["head_sha"] == source,
        "Original qualification artifact changed",
    )
    # Reuse all existing archive-size, digest, traversal, symlink, duplicate and
    # exact passed-case guards. This module instance is local to this exporter;
    # the original header exporter and its original pins remain unchanged.
    guards.ORIGINALS = {device: (artifact_id, size, digest)}
    guards.CASE = CASE
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    with tempfile.TemporaryDirectory(
        prefix="qualified-conversation-", dir=output.parent
    ) as scratch:
        scratch = Path(scratch)
        archive = scratch / "original.zip"
        with archive.open("xb") as stream:
            subprocess.run(
                [
                    "gh",
                    "api",
                    "repos/"
                    + guards.REPO
                    + "/actions/artifacts/"
                    + str(artifact_id)
                    + "/zip",
                ],
                stdout=stream,
                check=True,
                timeout=600,
            )
        bundle = guards.extract_case(archive, scratch, device)
        # These records are inside the already size/hash-verified original.
        import zipfile

        with zipfile.ZipFile(archive) as result:

            def record(suffix):
                names = [
                    name
                    for name in result.namelist()
                    if name.endswith("/" + qualification["family"] + suffix)
                ]
                guards.require(len(names) == 1, "Require one original device result")
                guards.require(
                    result.getinfo(names[0]).file_size < 4 * 1024**2,
                    "Unexpected result record size",
                )
                return json.loads(result.read(names[0]))

            summary = record("-summary.json")
            count = qualification["native_cases"] + qualification["ui_cases"]
            guards.require(
                summary.get("result") == "Passed"
                and summary.get("totalTestCount") == count
                and summary.get("passedTests") == count
                and summary.get("failedTests") == 0
                and summary.get("skippedTests") == 0,
                "The selected device's complete suite did not pass",
            )
            phases = record("-phase-proof.json")["separate_phases_verified"]
            for phase in ["native", "ui"]:
                expected = qualification[phase + "_cases"]
                guards.require(
                    phases[phase]["source_cases_verified"] == expected
                    and phases[phase]["passed_test_count"] == expected,
                    "The selected device lacks its complete " + phase + " checks",
                )
            plan = record("-ui-plan.json")
            guards.require(
                len(plan["cases"]) == qualification["ui_cases"]
                and plan["cases"] == plan["verified"],
                "Missing original UI journey",
            )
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
        captures = []
        for label, image, width, height in actual_captures(exported):
            target = output / ("next-" + device + "-" + LABELS[label] + ".png")
            shutil.copy2(image, target)
            captures.append(
                dict(
                    label=label,
                    file=target.name,
                    width=width,
                    height=height,
                    sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                )
            )
        proof = dict(
            source=source,
            original_run=run_id,
            original_run_conclusion=run["conclusion"],
            original_passed_device_job=qualification["job"],
            scope="exact passed device job and original UI case only",
            release_qualified=False,
            original_artifact_id=artifact_id,
            original_artifact_size=size,
            original_artifact_sha256=digest,
            original_passed_case=CASE,
            device=device,
            version="0.1.44",
            captures=captures,
            images_edited=False,
            clean_visual_review_pending=True,
            app_rebuilt=False,
            physical_device_used=False,
            Apple_enrollment=False,
        )
        (output / "capture-proof.json").write_text(json.dumps(proof, indent=2) + "\n")
        print(json.dumps(proof), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--device", choices=["iPhone", "iPhoneLarge", "iPad"], required=True
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    export(args.device, args.output)
