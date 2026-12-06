import hashlib
import importlib.util
import json
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location(
    "native_candidate_inputs",
    Path(__file__).resolve().parents[1]
    / "ios/NextRuntimeProbe/verify-candidate-inputs.py",
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def fixture(tmp_path):
    file = tmp_path / "frontend.zip"
    file.write_bytes(b"synthetic fixed input")
    row = {
        "name": file.name,
        "size": file.stat().st_size,
        "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
        "artifact_id": 123,
    }
    plan = {"source": "a" * 40, "run": 321, "version": "0.1.42", "files": [row]}
    proof = {
        "ok": True,
        "source": plan["source"],
        "run": 321,
        "files": [
            dict(row, original_artifact_id=123, original_artifact_digest_verified=True)
        ],
    }
    (tmp_path / "proof.json").write_text(json.dumps(proof))
    return plan, proof


def test_exact_known_inputs(tmp_path):
    plan, _ = fixture(tmp_path)
    proof = module.verify(tmp_path, plan)
    assert (
        proof["ok"]
        and proof["next_source"] == plan["source"]
        and proof["new_credentials_used"] is False
    )


def test_modified_candidate_cannot_reach_build(tmp_path):
    plan, _ = fixture(tmp_path)
    (tmp_path / "frontend.zip").write_bytes(b"X" * plan["files"][0]["size"])
    with pytest.raises(ValueError, match="size differs|digest differs"):
        module.verify(tmp_path, plan)


def test_mixed_source_proof_rejected(tmp_path):
    plan, proof = fixture(tmp_path)
    proof["source"] = "b" * 40
    (tmp_path / "proof.json").write_text(json.dumps(proof))
    with pytest.raises(ValueError, match="source or status"):
        module.verify(tmp_path, plan)


def test_unverified_or_symlink_input_rejected(tmp_path):
    plan, proof = fixture(tmp_path)
    proof["files"][0]["original_artifact_digest_verified"] = False
    (tmp_path / "proof.json").write_text(json.dumps(proof))
    with pytest.raises(ValueError, match="artifact proof"):
        module.verify(tmp_path, plan)
