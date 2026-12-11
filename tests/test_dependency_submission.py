"""Dependency submission retries transient failures and retains real CI failures."""
import json
from pathlib import Path
import runpy
import subprocess
from types import SimpleNamespace

import pytest

submit = runpy.run_path(str(
    Path(__file__).resolve().parents[1] / "scripts/ci/submit_dependency_snapshot.py"
))["submit"]


@pytest.fixture
def snapshot(tmp_path):
    path = tmp_path / "snapshot.json"
    path.write_text(json.dumps({
        "sha": "a" * 40,
        "manifests": {"app/build.gradle": {"resolved": {}}},
    }))
    return path


@pytest.mark.parametrize("error", [
    "unexpected end of JSON input", "Bad Gateway (HTTP 502)",
])
def test_retry_uses_the_identical_snapshot_after_transient_api_failure(snapshot, error):
    calls, pauses = [], []
    original = snapshot.read_bytes()

    def run(command, **options):
        calls.append((command, options))
        if len(calls) == 1:
            return SimpleNamespace(returncode=1, stdout="", stderr=error)
        return SimpleNamespace(returncode=0, stdout='{"result":"SUCCESS"}', stderr="")

    assert submit(snapshot, "owner/project", run=run, sleep=pauses.append) == 0
    assert len(calls) == 2 and calls[0] == calls[1] and pauses == [1]
    assert snapshot.read_bytes() == original
    assert calls[0][0] == [
        "gh", "api", "--method", "POST",
        "repos/owner/project/dependency-graph/snapshots", "--input", str(snapshot),
    ]


@pytest.mark.parametrize("error", [
    "Bad credentials (HTTP 401)", "Invalid snapshot (HTTP 422)",
    "unexpected end of JSON input (HTTP 401)",
])
def test_authentication_and_schema_failures_are_not_retried(snapshot, error):
    calls, pauses = [], []

    def run(*args, **options):
        calls.append(args)
        return SimpleNamespace(returncode=7, stdout="", stderr=error)

    assert submit(snapshot, "owner/project", run=run, sleep=pauses.append) == 7
    assert len(calls) == 1 and not pauses


def test_persistent_transient_failure_stays_failed_after_three_attempts(snapshot):
    calls, pauses = [], []

    def run(*args, **options):
        calls.append(args)
        return SimpleNamespace(returncode=1, stdout="", stderr="unexpected end of JSON input")

    assert submit(snapshot, "owner/project", run=run, sleep=pauses.append) == 1
    assert len(calls) == 3 and pauses == [1, 2]


def test_transport_timeout_is_bounded_and_recovers(snapshot):
    calls, pauses = [], []

    def run(command, **options):
        calls.append(command)
        if len(calls) == 1:
            raise subprocess.TimeoutExpired(command, options["timeout"])
        return SimpleNamespace(returncode=0, stdout="accepted", stderr="")

    assert submit(snapshot, "owner/project", run=run, sleep=pauses.append) == 0
    assert len(calls) == 2 and pauses == [1]


def test_invalid_generated_json_never_reaches_github(snapshot):
    snapshot.write_text("{")

    def forbidden(*args, **kwargs):
        raise AssertionError("Do not upload invalid generated JSON")

    with pytest.raises(json.JSONDecodeError):
        submit(snapshot, "owner/project", run=forbidden)
