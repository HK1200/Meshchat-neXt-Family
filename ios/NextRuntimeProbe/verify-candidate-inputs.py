"""Validate exact CI input bytes before an iOS candidate is built."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath


def verify(folder, plan):
    folder = Path(folder)
    if not folder.is_dir():
        raise ValueError("Candidate input directory is absent")
    if (
        not (folder / "proof.json").is_file()
        or (folder / "proof.json").is_symlink()
        or (folder / "proof.json").stat().st_size > 65536
    ):
        raise ValueError("Candidate collection proof is absent or oversized")
    proof = json.loads((folder / "proof.json").read_text())
    if (
        proof.get("ok") is not True
        or proof.get("source") != plan["source"]
        or proof.get("run") != plan["run"]
    ):
        raise ValueError("Candidate collection source or status differs")
    records = proof.get("files", [])
    if not isinstance(records, list) or len(records) != len(plan["files"]):
        raise ValueError("Candidate collection inventory differs")
    actual = {row["name"]: row for row in records}
    expected = {row["name"]: row for row in plan["files"]}
    if len(actual) != len(records) or set(actual) != set(expected):
        raise ValueError("Candidate input filenames differ")
    if {p.name for p in folder.iterdir()} != set(expected) | {"proof.json"}:
        raise ValueError("Unexpected candidate input files")
    checked = []
    for name, row in expected.items():
        if len(PurePosixPath(name).parts) != 1 or "\\" in name:
            raise ValueError("Unsafe candidate filename")
        file = folder / name
        record = actual[name]
        if (
            file.is_symlink()
            or not file.is_file()
            or file.stat().st_size != row["size"]
            or not 0 < row["size"] <= 64 * 1024**2
        ):
            raise ValueError("Candidate input file or size differs")
        if (
            record.get("original_artifact_digest_verified") is not True
            or record.get("original_artifact_id") != row["artifact_id"]
            or record.get("sha256") != row["sha256"]
        ):
            raise ValueError("Candidate original artifact proof differs")
        with file.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        if digest != row["sha256"]:
            raise ValueError("Candidate input digest differs")
        checked.append(
            {"name": name, "sha256": digest, "original_artifact_id": row["artifact_id"]}
        )
    return {
        "ok": True,
        "next_source": plan["source"],
        "release_run": plan["run"],
        "version": plan["version"],
        "files": checked,
        "public_release_required": False,
        "new_credentials_used": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--proof-output", type=Path)
    args = parser.parse_args()
    plan = json.loads(Path(__file__).with_name("candidate-inputs.json").read_text())
    proof = verify(args.folder, plan)
    if args.proof_output:
        args.proof_output.write_text(json.dumps(proof, indent=2) + "\n")
    print(
        json.dumps(
            {
                "verified_candidate_inputs": True,
                "source": plan["source"],
                "version": plan["version"],
            }
        )
    )
