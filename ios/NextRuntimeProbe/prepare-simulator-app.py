"""Prove normal startup in an owned simulator before XCTest's launch handoff.

This never changes permissions, erases a profile or targets a physical device.
The normal launch is followed by termination; all UI journeys still run through
XCTest, including their own process launches and complete backup/restore checks.
"""

import argparse
import ctypes
import os
import sys
import json
import math
from pathlib import Path
import re
import signal
import subprocess
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
import uuid

BUNDLE = "org.meshchat.next.ios.runtimeprobe"
MAX_SECONDS = 180
LAUNCH_COMMAND_SECONDS = 90
CLEANUP_COMMAND_SECONDS = 90
READ_ONLY_COMMAND_SECONDS = 60
READ_ONLY_ATTEMPTS = 2


def native_process_path(pid):
    """Read the macOS kernel executable, independently of a process's argv."""
    if sys.platform != "darwin" or type(pid) is not int or not 0 < pid < 2**31:
        return None
    function = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True).proc_pidpath
    function.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    function.restype = ctypes.c_int
    buffer = ctypes.create_string_buffer(4096)
    length = function(pid, buffer, len(buffer))
    return os.fsdecode(buffer.value) if 0 < length < len(buffer) else None


def process_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def stop_owned_process(pid, identifier, *, executable=None, alive=process_alive,
                       send_signal=os.kill, clock=time.monotonic, sleep=time.sleep):
    """Stop a previously verified normal app, never trust a process argv.

    No process lookup or signal is attempted on non-macOS hosts by default.
    Test callbacks can replace kernel reads and signals with isolated fixtures.
    A disappeared process needs no signal; a live one must still have the exact
    owned simulator's neXt executable. Only SIGTERM is used, with five seconds
    to prove exit. Any uncertain or reused process blocks the handoff.
    """
    result = dict(ok=False, kernel_ownership_verified=False, process_exited=False,
                  maximum_seconds=5, foreign_process_signaled=False)
    identifier = str(uuid.UUID(identifier))
    if type(pid) is not int or not 0 < pid < 2**31:
        return result
    if executable is None:
        if sys.platform != "darwin":
            return result
        executable = native_process_path
    if not alive(pid):
        result.update(ok=True, process_exited=True, already_exited=True)
        return result
    path = executable(pid)
    if (not isinstance(path, str)
            or "/coresimulator/devices/" + identifier + "/" not in path.lower()
            or not path.lower().endswith("/nextruntimeprobe.app/nextruntimeprobe")):
        return result
    result["kernel_ownership_verified"] = True
    try:
        send_signal(pid, signal.SIGTERM)
    except ProcessLookupError:
        result.update(ok=True, process_exited=True)
        return result
    except OSError:
        return result
    deadline = clock() + 5
    while clock() < deadline:
        if not alive(pid):
            result.update(ok=True, process_exited=True)
            return result
        # A recycled PID must never receive another signal or qualify as the
        # previously verified app. Do not retry or escalate to SIGKILL.
        if executable(pid) != path:
            return result
        sleep(0.1)
    result["process_exited"] = not alive(pid)
    result["ok"] = result["process_exited"]
    return result


def owned(inventory, identifier):
    identifier = str(uuid.UUID(identifier))
    matches = [
        (runtime, row)
        for runtime, rows in inventory.get("devices", {}).items()
        for row in rows
        if isinstance(row, dict)
        and isinstance(row.get("udid"), str)
        and row["udid"].lower() == identifier
    ]
    if len(matches) != 1:
        raise ValueError("Choose exactly one disposable simulator")
    runtime, row = matches[0]
    if (
        not re.fullmatch(
            r"com\.apple\.CoreSimulator\.SimRuntime\.iOS-\d+(?:-\d+)*", runtime
        )
        or row.get("isAvailable") is not True
        or row.get("state") != "Booted"
        or not re.fullmatch(
            r"neXt-UI-(?:iPhone|iPad)-[a-f0-9]{12}", row.get("name", "")
        )
    ):
        raise ValueError("Only the booted neXt UI simulator is allowed")
    return identifier


def session(info, pid):
    origin = info.get("origin", "")
    parsed = urlsplit(origin)
    capability = info.get("capability", "")
    if (
        info.get("version") != 1
        or info.get("pid") != pid
        or parsed.scheme != "http"
        or parsed.hostname != "127.0.0.1"
        or parsed.username
        or parsed.password
        or parsed.path
        or parsed.query
        or parsed.fragment
        or not parsed.port
        or origin != f"http://127.0.0.1:{parsed.port}"
        or not re.fullmatch(r"[A-Za-z0-9_-]{43}", capability)
    ):
        raise ValueError("Normal startup requires a fresh private runtime session")
    return origin, capability


def painted(entries, started):
    # A DOM can paint while the native startup/modal bridge still makes it
    # inert. Do not ask XCTest for a remote AX tree until that bridge has
    # acknowledged restoration. The newest observation supersedes older ones.
    fresh = [row for row in entries if isinstance(row, dict)
             and type(row.get("recordedAt")) in (int, float)
             and math.isfinite(row["recordedAt"])
             and row["recordedAt"] >= started
             and type(row.get("generation")) is int and row["generation"] > 0]
    if not fresh:
        return False
    generation = max(row["generation"] for row in fresh)
    latest = max((row for row in fresh if row["generation"] == generation),
                 key=lambda row: row["recordedAt"])
    snapshot = latest.get("snapshot")
    return (latest.get("phase") in ("rendered", "foreground", "settled")
            and not latest.get("evaluationPending", False)
            and not latest.get("evaluationFailed", True)
            and isinstance(snapshot, dict)
            and snapshot.get("ready") == "complete"
            and snapshot.get("appVisible") is True
            and snapshot.get("visibleControls", 0) > 0
            and snapshot.get("splashVisible") is False
            and snapshot.get("rootInert") is False
            and snapshot.get("rootAriaHidden") is False)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(origin, capability):
    request = Request(origin + "/api/v1/status", headers={"X-neXt-Session": capability})
    with build_opener(ProxyHandler({}), NoRedirect()).open(
        request, timeout=2
    ) as response:
        return response.status == 200 and len(response.read(65537)) <= 65536


def prepare(
    identifier,
    report,
    *,
    timeout=MAX_SECONDS,
    run=subprocess.run,
    request_status=fetch,
    clock=time.monotonic,
    epoch=time.time,
    sleep=time.sleep,
    executable=None,
    stop_process=None,
):
    if not 0 < timeout <= MAX_SECONDS:
        raise ValueError("Normal startup needs a bounded positive deadline")
    native_kernel_proof = executable is None or executable is native_process_path
    executable = native_process_path if executable is None else executable
    # An injected readiness fixture must never authorize real host signals.
    # Tests that exercise fallback explicitly supply their own harmless stopper.
    stopper = stop_owned_process if stop_process is None and native_kernel_proof else stop_process
    owned_pid = None
    # Parse before any command; a physical iPad UDID cannot reach simctl.
    identifier = str(uuid.UUID(identifier))
    report = Path(report)
    report.parent.mkdir(parents=True, exist_ok=True)
    value = dict(
        ok=False,
        simulator=identifier,
        normal_launch_before_XCTest=True,
        permissions_changed=False,
        profiles_erased=False,
        physical_device_touched=False,
        all_XCTest_UI_journeys_still_required=True,
        interactive_UI_qualification=False,
    )
    attempted = False
    started = epoch()
    deadline = clock() + timeout

    def read_only_control(command, stage):
        # Cold CoreSimulator services can time out even after bootstatus succeeds.
        # Retry only these read-only queries, never launch/terminate or XCTest.
        # Every attempt consumes the original startup budget; nothing gains an
        # unbounded retry and successful inventory still must prove ownership.
        for attempt in range(READ_ONLY_ATTEMPTS):
            remaining = deadline - clock()
            if remaining <= 0:
                raise TimeoutError("No startup time remains for simulator inspection")
            budget = min(READ_ONLY_COMMAND_SECONDS, remaining)
            observation = dict(stage=stage, attempt=attempt + 1, deadline_seconds=budget)
            value.setdefault("read_only_control_attempts", []).append(observation)
            query_started = clock()
            try:
                result = run(
                    command, capture_output=True, text=True, timeout=budget, check=True
                )
            except subprocess.TimeoutExpired:
                observation.update(
                    outcome="timeout", elapsed_seconds=clock() - query_started
                )
                if attempt + 1 == READ_ONLY_ATTEMPTS:
                    raise
            else:
                observation.update(
                    outcome="success", elapsed_seconds=clock() - query_started
                )
                return result.stdout

    try:
        inventory = json.loads(
            read_only_control(
                ["xcrun", "simctl", "list", "devices", "available", "--json"],
                "owned-simulator-inventory",
            )
        )
        identifier = owned(inventory, identifier)
        container = Path(
            read_only_control(
                ["xcrun", "simctl", "get_app_container", identifier, BUNDLE, "data"],
                "owned-app-container",
            ).strip()
        ).resolve()
        parts = [part.lower() for part in container.parts]
        if not any(
            parts[i : i + 3] == ["coresimulator", "devices", identifier]
            for i in range(len(parts) - 2)
        ):
            raise ValueError("Only the owned simulator container may be read")
        remaining = deadline - clock()
        if remaining <= 0:
            raise TimeoutError("No startup time remains for the owned simulator launch")
        # CoreSimulator can acknowledge a cold launch slowly after OS boot.
        # Its command still shares the original 180-second startup deadline.
        attempted = True
        launch_timeout = min(LAUNCH_COMMAND_SECONDS, remaining)
        value["normal_launch_command_deadline_seconds"] = launch_timeout
        pid, acknowledgement_error = None, None
        value["normal_launch_ack_timed_out"] = False
        try:
            launched = run(
                ["xcrun", "simctl", "launch", identifier, BUNDLE],
                capture_output=True,
                text=True,
                timeout=launch_timeout,
                check=True,
            )
            match = re.fullmatch(
                re.escape(BUNDLE) + r": ([1-9][0-9]*)", launched.stdout.strip()
            )
            if not match:
                raise RuntimeError("simctl did not identify the normally launched app")
            pid = int(match[1])
        except subprocess.TimeoutExpired as error:
            # The retained iPad failure painted its page before this command
            # timed out. A missing control-service ack is not app readiness:
            # require the fresh owned kernel process, page and authenticated
            # backend below, using only the original remaining startup budget.
            acknowledgement_error = error
            value["normal_launch_ack_timed_out"] = True
        folder = container / "Library/Application Support"
        while clock() < deadline:
            info_file, render_file = (
                folder / "next-runtime-info.json",
                folder / "next-interface-state.json",
            )
            value["last_condition"] = {
                "stage": "fresh-runtime-file", "present": info_file.is_file()
            }
            if (
                info_file.is_file()
                and not info_file.is_symlink()
                and info_file.stat().st_size <= 4096
                and info_file.stat().st_mtime >= started
            ):
                info = json.loads(info_file.read_text())
                runtime_pid = info.get("pid") if isinstance(info, dict) else None
                if type(runtime_pid) is not int or not 0 < runtime_pid < 2**31:
                    raise ValueError(
                        "Fresh startup requires an actual process identifier"
                    )
                origin, capability = session(
                    info, pid if pid is not None else runtime_pid
                )
                path = executable(runtime_pid)
                path = path.lower() if isinstance(path, str) else ""
                owned_process = (
                    "/coresimulator/devices/" + identifier + "/" in path
                    and path.endswith("/nextruntimeprobe.app/nextruntimeprobe")
                )
                value["last_condition"] = {
                    "stage": "owned-live-executable", "matched": owned_process
                }
                if owned_process:
                    owned_pid = runtime_pid
                if (
                    owned_process
                    and render_file.is_file()
                    and not render_file.is_symlink()
                    and render_file.stat().st_size <= 32768
                ):
                    entries = json.loads(render_file.read_text())
                    value["last_condition"] = {"stage": "fresh-painted-page"}
                    if isinstance(entries, list) and painted(entries, started):
                        try:
                            healthy = request_status(origin, capability)
                        except OSError:
                            healthy = False
                        value["last_condition"] = {
                            "stage": "authenticated-backend",
                            "authenticated_status_200": bool(healthy),
                        }
                        if healthy:
                            value.update(
                                ok=True,
                                authenticated_backend_status_200=True,
                                freshly_painted_page_observed=True,
                                started_epoch=started,
                                fresh_runtime_file_verified=True,
                                fresh_kernel_executable_verified=True,
                                normal_launch_pid_source="simctl"
                                if pid is not None
                                else "fresh-owned-runtime-and-kernel",
                            )
                            break
            sleep(0.25)
        else:
            if acknowledgement_error is not None:
                raise acknowledgement_error
            raise TimeoutError(
                "Normal simulator startup did not reach the backend and painted page"
            )
    except BaseException as error:
        value.update(ok=False, error_kind=type(error).__name__)
        raise
    finally:
        normal_ready = value.get("ok") is True
        if attempted:
            try:
                # Stopping is independently bounded and still mandatory: a
                # timeout or nonzero result cannot qualify subsequent UI tests.
                value["normal_stop_command_deadline_seconds"] = CLEANUP_COMMAND_SECONDS
                stopped = run(
                    ["xcrun", "simctl", "terminate", identifier, BUNDLE],
                    capture_output=True,
                    text=True,
                    timeout=CLEANUP_COMMAND_SECONDS,
                    check=False,
                )
                value["normal_app_terminated_before_XCTest"] = stopped.returncode == 0
                if stopped.returncode:
                    value.update(ok=False, cleanup_failed=True)
            except (OSError, subprocess.SubprocessError) as cleanup:
                value.update(
                    ok=False,
                    cleanup_failed=True,
                    cleanup_error_kind=type(cleanup).__name__,
                )
            if value.get("cleanup_failed") and owned_pid is not None and stopper is not None:
                try:
                    stopped = stopper(owned_pid, identifier)
                except (OSError, ValueError):
                    stopped = dict(ok=False, process_exited=False)
                value["normal_stop_kernel_fallback"] = stopped
                if stopped.get("ok") is True and stopped.get("process_exited") is True:
                    value.update(ok=normal_ready, cleanup_failed=False,
                                 normal_app_terminated_before_XCTest=True,
                                 normal_stop_verified_by_kernel=True)
        report.write_text(json.dumps(value, indent=2) + "\n")
    if not value["ok"]:
        raise RuntimeError("The normal simulator app could not be stopped safely")
    print(json.dumps(value), flush=True)
    return value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("simulator")
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    prepare(args.simulator, args.report)
