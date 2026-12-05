import hashlib
import importlib.util
import zipfile
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location(
    "candidate_inputs",
    Path(__file__).resolve().parents[1]
    / "ios/NextRuntimeProbe/collect-candidate-inputs.py",
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def fixture(tmp_path, extra=None):
    payload = b"private synthetic input"
    record = {
        "name": "backend.whl",
        "member": "safe/backend.whl",
        "size": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
    }
    archive = tmp_path / "artifact.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr(record["member"], payload)
        if extra:
            z.writestr(extra, b"invalid")
    destination = tmp_path / "output"
    destination.mkdir()
    return archive, record, destination


def test_exact_member_and_checksum(tmp_path):
    archive, record, destination = fixture(tmp_path)
    assert module.extract_member(archive, record, destination) == record["sha256"]
    assert (destination / record["name"]).read_bytes() == b"private synthetic input"


def test_modified_input_rejected_without_output(tmp_path):
    archive, record, destination = fixture(tmp_path)
    record["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="checksum"):
        module.extract_member(archive, record, destination)
    assert not list(destination.iterdir())


def test_path_traversal_rejected(tmp_path):
    archive, record, destination = fixture(tmp_path, "../escape")
    with pytest.raises(ValueError, match="Unsafe"):
        module.extract_member(archive, record, destination)
    assert not list(destination.iterdir())


def test_wrong_source_repository_rejected_without_network(tmp_path):
    with pytest.raises(ValueError, match="Only the public neXt"):
        module.collect({"repository": "elsewhere/project"}, tmp_path)


def test_repository_token_is_required_without_requesting_new_credentials(
    tmp_path, monkeypatch
):
    monkeypatch.delenv("GH_TOKEN", raising=False)
    with pytest.raises(module.Unavailable, match="repository-scoped"):
        module.collect({"repository": module.REPOSITORY}, tmp_path)


def test_size_mismatch_rejected_before_extracting(tmp_path):
    archive, record, destination = fixture(tmp_path)
    record["size"] += 1
    with pytest.raises(ValueError, match="wrong size"):
        module.extract_member(archive, record, destination)
    assert not list(destination.iterdir())
