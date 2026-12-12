"""Owned normal-start preparation must fail closed before XCTest qualification."""

from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import runpy
import subprocess
import threading
from urllib.error import HTTPError

import pytest

MODULE = runpy.run_path(
    str(
        Path(__file__).resolve().parents[1]
        / "ios/NextRuntimeProbe/prepare-simulator-app.py"
    )
)
IDENTIFIER = "1c372ab4-52b2-42db-b5bd-1f53e8709a12"
BUNDLE = MODULE["BUNDLE"]


class PrivateSimulator:
    def __init__(self, folder, *, painted=True, pid=27100, stop=0):
        self.container = (
            folder
            / "CoreSimulator/Devices"
            / IDENTIFIER
            / "data/Containers/Data/Application/fixture"
        )
        self.calls = []
        self.elapsed = 0
        self.rendered, self.pid, self.stop = painted, pid, stop
        self.row = dict(
            udid=IDENTIFIER,
            name="neXt-UI-iPad-123456789abc",
            state="Booted",
            isAvailable=True,
        )
        self.requests = []

    def run(self, command, **kwargs):
        self.calls.append(command)
        assert command[:2] == ["xcrun", "simctl"]
        operation = command[2]
        if operation == "list":
            return subprocess.CompletedProcess(
                command,
                0,
                json.dumps(
                    {
                        "devices": {
                            "com.apple.CoreSimulator.SimRuntime.iOS-26-5": [self.row]
                        }
                    }
                ),
            )
        assert command[3] == IDENTIFIER and command[4] == BUNDLE
        if operation == "get_app_container":
            return subprocess.CompletedProcess(command, 0, str(self.container))
        if operation == "launch":
            support = self.container / "Library/Application Support"
            support.mkdir(parents=True)
            (support / "next-runtime-info.json").write_text(
                json.dumps(
                    dict(
                        version=1,
                        pid=self.pid,
                        origin="http://127.0.0.1:27199",
                        capability="a" * 43,
                    )
                )
            )
            (support / "next-interface-state.json").write_text(
                json.dumps(
                    [
                        dict(
                            recordedAt=1001, phase="rendered", generation=1,
                            evaluationPending=False,
                            evaluationFailed=False,
                            snapshot=dict(
                                ready="complete",
                                appVisible=self.rendered,
                                visibleControls=5,
                                splashVisible=False, rootInert=False,
                                rootAriaHidden=False,
                            ),
                        )
                    ]
                )
            )
            return subprocess.CompletedProcess(command, 0, BUNDLE + ": 27100\n")
        assert operation == "terminate"
        return subprocess.CompletedProcess(command, self.stop, "")

    def sleep(self, seconds):
        self.elapsed += seconds

    def request(self, origin, capability):
        self.requests.append((origin, capability))
        return True

    def prepare(self, report):
        return MODULE["prepare"](
            IDENTIFIER,
            report,
            timeout=0.5,
            run=self.run,
            request_status=self.request,
            clock=lambda: self.elapsed,
            epoch=lambda: 1000,
            sleep=self.sleep,
            executable=lambda pid: kernel_path(self),
        )


def test_real_device_identifier_never_reaches_a_command(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    with pytest.raises(ValueError):
        MODULE["prepare"](
            "00008020-0005055136E9402E", tmp_path / "proof.json", run=fixture.run
        )
    assert fixture.calls == []


@pytest.mark.parametrize(
    "change",
    [dict(name="iPad template"), dict(state="Shutdown"), dict(isAvailable=False)],
)
def test_preserved_or_unready_simulator_is_never_launched(tmp_path, change):
    fixture = PrivateSimulator(tmp_path)
    fixture.row.update(change)
    with pytest.raises(ValueError):
        fixture.prepare(tmp_path / "proof.json")
    assert [command[2] for command in fixture.calls] == ["list"]


def test_fresh_backend_and_painted_page_stop_normally_before_unchanged_tests(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    report = tmp_path / "proof.json"
    result = fixture.prepare(report)
    assert result["ok"] and result["authenticated_backend_status_200"]
    assert (
        result["freshly_painted_page_observed"]
        and result["normal_app_terminated_before_XCTest"]
    )
    assert (
        result["all_XCTest_UI_journeys_still_required"]
        and not result["interactive_UI_qualification"]
    )
    assert not result["physical_device_touched"] and not result["permissions_changed"]
    assert [command[2] for command in fixture.calls] == [
        "list",
        "get_app_container",
        "launch",
        "terminate",
    ]
    assert fixture.requests == [("http://127.0.0.1:27199", "a" * 43)]
    assert "a" * 43 not in report.read_text()
    assert (
        fixture.container / "Library/Application Support/next-runtime-info.json"
    ).exists()


def test_unpainted_startup_fails_and_still_stops_only_the_owned_app(tmp_path):
    fixture = PrivateSimulator(tmp_path, painted=False)
    report = tmp_path / "proof.json"
    with pytest.raises(TimeoutError):
        fixture.prepare(report)
    result = json.loads(report.read_text())
    assert not result["ok"] and result["error_kind"] == "TimeoutError"
    assert result["normal_app_terminated_before_XCTest"] and fixture.requests == []
    assert fixture.calls[-1] == ["xcrun", "simctl", "terminate", IDENTIFIER, BUNDLE]


def test_stale_process_cannot_authorize_backend_access(tmp_path):
    fixture = PrivateSimulator(tmp_path, pid=27101)
    report = tmp_path / "proof.json"
    with pytest.raises(ValueError):
        fixture.prepare(report)
    assert fixture.requests == [] and not json.loads(report.read_text())["ok"]
    assert fixture.calls[-1][2] == "terminate"


def test_failed_termination_cannot_qualify_startup(tmp_path):
    fixture = PrivateSimulator(tmp_path, stop=1)
    report = tmp_path / "proof.json"
    with pytest.raises(RuntimeError):
        fixture.prepare(report)
    result = json.loads(report.read_text())
    assert not result["ok"] and result["cleanup_failed"]
    assert result["normal_app_terminated_before_XCTest"] is False


def test_cleanup_command_error_keeps_a_failed_proof(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    report = tmp_path / "proof.json"
    original_run = fixture.run

    def run(command, **options):
        if command[2] == "terminate":
            raise OSError("Synthetic simulator management failure")
        return original_run(command, **options)

    fixture.run = run
    with pytest.raises(RuntimeError):
        fixture.prepare(report)
    result = json.loads(report.read_text())
    assert not result["ok"] and result["cleanup_failed"]
    assert result["cleanup_error_kind"] == "OSError"
    assert result["all_XCTest_UI_journeys_still_required"]


@pytest.mark.parametrize(
    "origin",
    [
        "https://127.0.0.1:27199",
        "http://localhost:27199",
        "http://127.0.0.1:27199/path",
        "http://127.0.0.1:27199@elsewhere.invalid",
    ],
)
def test_session_rejects_nonliteral_private_authority(origin):
    with pytest.raises(ValueError):
        MODULE["session"](
            dict(version=1, pid=27100, origin=origin, capability="a" * 43), 27100
        )


def test_actual_http_redirect_never_forwards_the_private_capability():
    seen = []

    class Destination(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.headers.get("X-neXt-Session"))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    with ExitStack() as stack:
        destination = ThreadingHTTPServer(("127.0.0.1", 0), Destination)
        thread = threading.Thread(target=destination.serve_forever, daemon=True)
        thread.start()
        stack.callback(thread.join, 2)
        stack.callback(destination.server_close)
        stack.callback(destination.shutdown)

        class Redirect(Destination):
            def do_GET(self):
                self.send_response(302)
                self.send_header(
                    "Location", f"http://127.0.0.1:{destination.server_port}/foreign"
                )
                self.end_headers()

        source = ThreadingHTTPServer(("127.0.0.1", 0), Redirect)
        other = threading.Thread(target=source.serve_forever, daemon=True)
        other.start()
        stack.callback(other.join, 2)
        stack.callback(source.server_close)
        stack.callback(source.shutdown)
        with pytest.raises(HTTPError) as error:
            MODULE["fetch"](
                f"http://127.0.0.1:{source.server_port}", "private-test-capability"
            )
        assert error.value.code == 302
        assert seen == []


def slow_control(fixture, *, launch=0, stop=0):
    def run(command, **kwargs):
        delay = (
            launch
            if command[2] == "launch"
            else stop
            if command[2] == "terminate"
            else 0
        )
        budget = kwargs.get("timeout", 0)
        if delay > budget:
            fixture.elapsed += budget
            fixture.calls.append(command)
            raise subprocess.TimeoutExpired(command, budget)
        fixture.elapsed += delay
        return fixture.run(command, **kwargs)

    return run


def prepare_slow(fixture, report, *, launch=0, stop=0, timeout=180):
    return MODULE["prepare"](
        IDENTIFIER,
        report,
        timeout=timeout,
        run=slow_control(fixture, launch=launch, stop=stop),
        request_status=fixture.request,
        clock=lambda: fixture.elapsed,
        epoch=lambda: 1000,
        sleep=fixture.sleep,
        executable=lambda pid: kernel_path(fixture),
    )


def test_cold_launch_can_return_its_pid_inside_the_original_startup_budget(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    result = prepare_slow(fixture, tmp_path / "proof.json", launch=50)
    assert result["ok"] and result["authenticated_backend_status_200"]
    assert result["normal_app_terminated_before_XCTest"]
    assert result["all_XCTest_UI_journeys_still_required"]
    assert [c[2] for c in fixture.calls].count("launch") == 1
    assert MODULE["MAX_SECONDS"] == 180


def test_slow_stop_must_finish_before_any_ui_qualification(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    result = prepare_slow(fixture, tmp_path / "proof.json", stop=35)
    assert result["ok"] and result["normal_app_terminated_before_XCTest"]
    assert result["all_XCTest_UI_journeys_still_required"]
    assert not result["interactive_UI_qualification"]


def test_launch_command_cannot_exceed_the_remaining_startup_deadline(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    report = tmp_path / "proof.json"
    with pytest.raises(subprocess.TimeoutExpired):
        prepare_slow(fixture, report, launch=50, timeout=20)
    result = json.loads(report.read_text())
    assert not result["ok"] and result["error_kind"] == "TimeoutExpired"
    assert result["normal_app_terminated_before_XCTest"]
    assert fixture.elapsed == 20 and fixture.requests == []


def test_expired_stop_deadline_still_blocks_ui_qualification(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    report = tmp_path / "proof.json"
    with pytest.raises(RuntimeError, match="could not be stopped safely"):
        prepare_slow(fixture, report, stop=100)
    result = json.loads(report.read_text())
    assert not result["ok"] and result["cleanup_failed"]
    assert result["cleanup_error_kind"] == "TimeoutExpired"
    assert not result.get("normal_app_terminated_before_XCTest", False)
    assert fixture.elapsed == 90


def delayed_launch_ack(fixture, *, stale=False):
    """The real failed iPad rendered while simctl was still waiting for its ack."""

    def run(command, **options):
        if command[2] == "launch":
            fixture.run(command, **options)
            if stale:
                import os

                os.utime(
                    fixture.container
                    / "Library/Application Support/next-runtime-info.json",
                    (999, 999),
                )
            fixture.elapsed += options["timeout"]
            raise subprocess.TimeoutExpired(command, options["timeout"])
        return fixture.run(command, **options)

    return run


def kernel_path(fixture):
    return str(
        fixture.container.parents[2]
        / "Bundle/Application/fixture/NextRuntimeProbe.app/NextRuntimeProbe"
    )


def test_fresh_rendered_live_app_is_verified_when_only_the_launch_ack_times_out(
    tmp_path, monkeypatch
):
    fixture = PrivateSimulator(tmp_path)
    monkeypatch.setitem(
        MODULE["prepare"].__globals__,
        "native_process_path",
        lambda pid: kernel_path(fixture),
    )
    report = tmp_path / "proof.json"
    result = MODULE["prepare"](
        IDENTIFIER,
        report,
        run=delayed_launch_ack(fixture),
        request_status=fixture.request,
        clock=lambda: fixture.elapsed,
        epoch=lambda: 1000,
        sleep=fixture.sleep,
    )
    assert result["ok"] and result["normal_launch_ack_timed_out"]
    assert (
        result["fresh_kernel_executable_verified"]
        and result["fresh_runtime_file_verified"]
    )
    assert result["normal_launch_pid_source"] == "fresh-owned-runtime-and-kernel"
    assert (
        result["authenticated_backend_status_200"]
        and result["freshly_painted_page_observed"]
    )
    assert result["normal_app_terminated_before_XCTest"]
    assert (
        result["all_XCTest_UI_journeys_still_required"]
        and not result["interactive_UI_qualification"]
    )
    assert MODULE["MAX_SECONDS"] == 180 and MODULE["LAUNCH_COMMAND_SECONDS"] == 90
    assert [c[2] for c in fixture.calls].count("launch") == 1
    assert fixture.elapsed == 90 and fixture.requests == [
        ("http://127.0.0.1:27199", "a" * 43)
    ]
    assert "a" * 43 not in report.read_text()


@pytest.mark.parametrize(
    "broken", ["stale", "wrong-process", "no-process", "unpainted", "backend"]
)
def test_launch_timeout_cannot_pass_without_independent_fresh_app_evidence(
    tmp_path, monkeypatch, broken
):
    fixture = PrivateSimulator(tmp_path, painted=broken != "unpainted")
    executable = (
        (lambda pid: None)
        if broken == "no-process"
        else (
            (lambda pid: "/unrelated/NextRuntimeProbe.app/NextRuntimeProbe")
            if broken == "wrong-process"
            else lambda pid: kernel_path(fixture)
        )
    )
    monkeypatch.setitem(
        MODULE["prepare"].__globals__, "native_process_path", executable
    )
    request = (
        (lambda origin, capability: False) if broken == "backend" else fixture.request
    )
    report = tmp_path / "proof.json"
    with pytest.raises(subprocess.TimeoutExpired):
        MODULE["prepare"](
            IDENTIFIER,
            report,
            run=delayed_launch_ack(fixture, stale=broken == "stale"),
            request_status=request,
            clock=lambda: fixture.elapsed,
            epoch=lambda: 1000,
            sleep=fixture.sleep,
        )
    result = json.loads(report.read_text())
    assert not result["ok"] and result["normal_app_terminated_before_XCTest"]
    assert result["all_XCTest_UI_journeys_still_required"]
    assert fixture.elapsed == 180
    if broken in ["stale", "wrong-process", "no-process", "unpainted"]:
        assert fixture.requests == []

    expected = {"stale": "fresh-runtime-file", "wrong-process": "owned-live-executable",
                "no-process": "owned-live-executable", "unpainted": "fresh-painted-page",
                "backend": "authenticated-backend"}
    assert result.get("last_condition", {}).get("stage") == expected[broken]
    assert "a" * 43 not in report.read_text()
    assert "http://127.0.0.1:27199" not in report.read_text()


def slow_read_queries(fixture, *, inventory=(), container=(), launch=0):
    delays = {"list": iter(inventory), "get_app_container": iter(container)}

    def run(command, **options):
        operation = command[2]
        delay = next(delays[operation], 0) if operation in delays else launch if operation == "launch" else 0
        budget = options["timeout"]
        fixture.elapsed += min(delay, budget)
        if delay > budget:
            fixture.calls.append(command)
            raise subprocess.TimeoutExpired(command, budget)
        return fixture.run(command, **options)

    return run


def prepare_with_queries(fixture, report, *, timeout=180, **delays):
    return MODULE["prepare"](
        IDENTIFIER, report, timeout=timeout,
        run=slow_read_queries(fixture, **delays),
        request_status=fixture.request, clock=lambda: fixture.elapsed,
        epoch=lambda: 1000, sleep=fixture.sleep,
        executable=lambda pid: kernel_path(fixture),
    )


def test_transient_inventory_timeout_still_requires_the_fresh_owned_app(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    report = tmp_path / "proof.json"
    result = prepare_with_queries(fixture, report, inventory=[61, 0])
    assert result["ok"] and fixture.elapsed == 60
    assert [c[2] for c in fixture.calls] == ["list", "list", "get_app_container", "launch", "terminate"]
    assert [r["outcome"] for r in result["read_only_control_attempts"]] == ["timeout", "success", "success"]
    assert result["fresh_kernel_executable_verified"] and result["freshly_painted_page_observed"]
    assert result["authenticated_backend_status_200"] and result["normal_app_terminated_before_XCTest"]
    assert result["all_XCTest_UI_journeys_still_required"] and not result["interactive_UI_qualification"]
    assert MODULE["MAX_SECONDS"] == 180
    assert "a" * 43 not in report.read_text()


def test_slow_container_inspection_uses_the_same_original_startup_budget(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    result = prepare_with_queries(fixture, tmp_path / "proof.json", container=[35])
    assert result["ok"] and fixture.elapsed == 35
    assert result["normal_launch_command_deadline_seconds"] == 90
    assert [c[2] for c in fixture.calls] == ["list", "get_app_container", "launch", "terminate"]
    assert result["read_only_control_attempts"][-1]["elapsed_seconds"] == 35


def test_repeated_inventory_timeouts_keep_a_failed_report_without_launching(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    report = tmp_path / "proof.json"
    with pytest.raises(subprocess.TimeoutExpired):
        prepare_with_queries(fixture, report, inventory=[61, 61])
    result = json.loads(report.read_text())
    assert not result["ok"] and result["error_kind"] == "TimeoutExpired"
    assert fixture.elapsed == 120 and [c[2] for c in fixture.calls] == ["list", "list"]
    assert [r["outcome"] for r in result["read_only_control_attempts"]] == ["timeout", "timeout"]
    assert result["all_XCTest_UI_journeys_still_required"] and fixture.requests == []
    assert not result.get("normal_app_terminated_before_XCTest", False)


def test_retry_never_trusts_foreign_or_unready_inventory(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    fixture.row["name"] = "owner preserved simulator"
    report = tmp_path / "proof.json"
    with pytest.raises(ValueError):
        prepare_with_queries(fixture, report, inventory=[61, 0])
    result = json.loads(report.read_text())
    assert not result["ok"] and result["error_kind"] == "ValueError"
    assert [c[2] for c in fixture.calls] == ["list", "list"] and fixture.requests == []
    assert result["all_XCTest_UI_journeys_still_required"]


def test_query_time_is_subtracted_from_the_single_launch_budget(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    report = tmp_path / "proof.json"
    with pytest.raises(subprocess.TimeoutExpired):
        prepare_with_queries(fixture, report, timeout=100, inventory=[61, 25], launch=20)
    result = json.loads(report.read_text())
    assert not result["ok"] and result["normal_launch_command_deadline_seconds"] == 15
    assert fixture.elapsed == 100 and fixture.requests == []
    assert [c[2] for c in fixture.calls].count("launch") == 1
    assert result["normal_app_terminated_before_XCTest"]


def test_non_timeout_inventory_error_is_reported_without_retry(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    report = tmp_path / "proof.json"

    def rejected(command, **options):
        fixture.calls.append(command)
        raise subprocess.CalledProcessError(1, command)

    with pytest.raises(subprocess.CalledProcessError):
        MODULE["prepare"](IDENTIFIER, report, run=rejected)
    result = json.loads(report.read_text())
    assert not result["ok"] and result["error_kind"] == "CalledProcessError"
    assert [c[2] for c in fixture.calls] == ["list"]
    assert result["all_XCTest_UI_journeys_still_required"]


def test_invalid_inventory_data_never_launches_or_retries(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    report = tmp_path / "proof.json"

    def invalid(command, **options):
        fixture.calls.append(command)
        return subprocess.CompletedProcess(command, 0, "not JSON")

    with pytest.raises(json.JSONDecodeError):
        MODULE["prepare"](IDENTIFIER, report, run=invalid)
    assert not json.loads(report.read_text())["ok"]
    assert [c[2] for c in fixture.calls] == ["list"]


def test_expired_inspection_budget_cannot_start_a_second_query(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    report = tmp_path / "proof.json"

    def stalled(command, **options):
        fixture.calls.append(command)
        fixture.elapsed += 181
        raise subprocess.TimeoutExpired(command, options["timeout"])

    with pytest.raises(TimeoutError):
        MODULE["prepare"](
            IDENTIFIER, report, run=stalled, clock=lambda: fixture.elapsed,
        )
    result = json.loads(report.read_text())
    assert not result["ok"] and result["error_kind"] == "TimeoutError"
    assert [c[2] for c in fixture.calls] == ["list"] and fixture.requests == []
    assert len(result["read_only_control_attempts"]) == 1
    assert result["all_XCTest_UI_journeys_still_required"]


def test_owned_kernel_exit_can_verify_a_missing_simulator_stop_ack(tmp_path):
    fixture = PrivateSimulator(tmp_path, stop=1)
    calls = []
    report = tmp_path / "proof.json"
    result = MODULE["prepare"](
        IDENTIFIER, report, timeout=0.5, run=fixture.run, request_status=fixture.request,
        clock=lambda: fixture.elapsed, epoch=lambda: 1000, sleep=fixture.sleep,
        executable=lambda pid: kernel_path(fixture),
        stop_process=lambda pid, identifier: calls.append((pid, identifier)) or
            dict(ok=True, process_exited=True, kernel_ownership_verified=True))
    assert result["ok"] and result["normal_stop_verified_by_kernel"]
    assert result["all_XCTest_UI_journeys_still_required"]
    assert calls == [(27100, IDENTIFIER)]


def test_verified_cleanup_cannot_promote_an_unpainted_startup(tmp_path):
    fixture = PrivateSimulator(tmp_path, painted=False, stop=1)
    report = tmp_path / "proof.json"
    with pytest.raises(TimeoutError):
        MODULE["prepare"](
            IDENTIFIER, report, timeout=0.5, run=fixture.run, request_status=fixture.request,
            clock=lambda: fixture.elapsed, epoch=lambda: 1000, sleep=fixture.sleep,
            executable=lambda pid: kernel_path(fixture),
            stop_process=lambda *_: dict(ok=True, process_exited=True))
    result = json.loads(report.read_text())
    assert not result["ok"] and result["normal_app_terminated_before_XCTest"]
    assert fixture.requests == []


def test_kernel_stop_is_owned_bounded_and_does_not_escalate(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    now = [0.0]
    signals = []
    alive = [True]
    def send(pid, sig):
        signals.append((pid, sig))
        alive[0] = False
    result = MODULE["stop_owned_process"](
        27100, IDENTIFIER, executable=lambda _: kernel_path(fixture),
        alive=lambda _: alive[0], send_signal=send,
        clock=lambda: now[0], sleep=lambda seconds: now.__setitem__(0, now[0] + seconds))
    import signal
    assert result["ok"] and result["process_exited"] and result["kernel_ownership_verified"]
    assert signals == [(27100, signal.SIGTERM)]


@pytest.mark.parametrize("path", [None, "/bin/sleep", "/tmp/NextRuntimeProbe.app/NextRuntimeProbe",
    "/CoreSimulator/Devices/ffffffff-ffff-4fff-bfff-ffffffffffff/data/NextRuntimeProbe.app/NextRuntimeProbe"])
def test_kernel_stop_never_signals_a_foreign_or_unknown_process(path):
    signals = []
    result = MODULE["stop_owned_process"](
        27100, IDENTIFIER, executable=lambda _: path, alive=lambda _: True,
        send_signal=lambda *args: signals.append(args))
    assert not result["ok"] and signals == []


def test_already_exited_kernel_process_needs_no_signal():
    signals = []
    result = MODULE["stop_owned_process"](
        27100, IDENTIFIER, executable=lambda _: None, alive=lambda _: False,
        send_signal=lambda *args: signals.append(args))
    assert result["ok"] and result["already_exited"] and signals == []


def test_lingering_owned_process_does_not_gain_an_unbounded_or_force_kill(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    now = [0.0]
    signals = []
    result = MODULE["stop_owned_process"](
        27100, IDENTIFIER, executable=lambda _: kernel_path(fixture), alive=lambda _: True,
        send_signal=lambda *args: signals.append(args), clock=lambda: now[0],
        sleep=lambda seconds: now.__setitem__(0, now[0] + seconds))
    import signal
    assert not result["ok"] and not result["process_exited"]
    assert 5 <= now[0] < 5.11 and signals == [(27100, signal.SIGTERM)]


def test_recycled_process_blocks_handoff_without_a_second_signal(tmp_path):
    fixture = PrivateSimulator(tmp_path)
    paths = iter([kernel_path(fixture), "/bin/sleep"])
    signals = []
    result = MODULE["stop_owned_process"](
        27100, IDENTIFIER, executable=lambda _: next(paths), alive=lambda _: True,
        send_signal=lambda *args: signals.append(args))
    assert not result["ok"] and len(signals) == 1


def test_painted_document_is_not_ready_while_native_startup_still_conceals_it():
    # Replay the structural state retained from failed run 48896876155:
    # rendered DOM, but the native startup suppression is still in place.
    entry = dict(phase="rendered", generation=1, recordedAt=11.0,
                 evaluationPending=False, evaluationFailed=False,
                 snapshot=dict(ready="complete", appVisible=True,
                               visibleControls=39, splashVisible=False,
                               rootInert=True, rootAriaHidden=True))
    assert not MODULE["painted"]([entry], 10.0)
    entry["snapshot"].update(rootInert=False, rootAriaHidden=False)
    assert MODULE["painted"]([entry], 10.0)


def test_new_loading_observation_invalidates_an_older_ready_snapshot():
    ready = dict(phase="rendered", generation=1, recordedAt=11.0,
                 evaluationPending=False, evaluationFailed=False,
                 snapshot=dict(ready="complete", appVisible=True,
                               visibleControls=39, splashVisible=False,
                               rootInert=False, rootAriaHidden=False))
    pending = dict(phase="loaded", generation=2, recordedAt=12.0,
                   evaluationPending=True, evaluationFailed=False)
    assert not MODULE["painted"]([ready, pending], 10.0)
    assert not MODULE["painted"]([pending, ready], 10.0)
    delayed_old_callback = {**ready, "recordedAt": 13.0}
    assert not MODULE["painted"]([pending, delayed_old_callback], 10.0)
