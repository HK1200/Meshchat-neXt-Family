# SPDX-License-Identifier: 0BSD
"""Standard RNX remote requests using the app's identity; never a local shell."""

import asyncio
import contextlib
import math
import re

import RNS
from meshchatnext.src.backend.path_utils import (
    path_response_window,
    link_establishment_window,
)
from terminal_runtime import Session, TerminalRuntime, address

MAX_COMMAND = 4096
MAX_STREAM = 131072


def bounded_number(value, default, minimum, maximum, *, integral=False):
    if value in (None, ""):
        return default
    if type(value) not in (int, float, str):
        raise ValueError("Invalid RNX limit")
    if isinstance(value, str) and not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value):
        raise ValueError("Invalid RNX limit")
    candidate = float(value)
    if not math.isfinite(candidate) or not minimum <= candidate <= maximum:
        raise ValueError("RNX limit is outside the supported range")
    if integral and not candidate.is_integer():
        raise ValueError("RNX byte limits must be whole numbers")
    return int(candidate) if integral else candidate


def configuration(data):
    if type(data) is not dict:
        raise ValueError("Invalid remote-command settings")
    mode = data.get("mode", "execute")
    if mode not in ("execute", "interactive"):
        raise ValueError(
            "iOS connects to remote RNX hosts. Hosting a local command listener requires desktop neXt."
        )
    for field in (
        "config_path",
        "identity_path",
        "extra_args",
        "service",
        "allowed_hashes",
    ):
        if data.get(field) not in (None, ""):
            raise ValueError(
                "RNX uses this app’s identity and interfaces; custom local services and paths are unavailable"
            )
    if data.get("no_auth") not in (None, False):
        raise ValueError("A local command listener is unavailable on iOS")
    destination = address(data.get("destination"))
    name = data.get("name") or "RNX " + destination[:10]
    if (
        not isinstance(name, str)
        or not name.strip()
        or len(name) > 120
        or any(ord(c) < 32 for c in name)
    ):
        raise ValueError("Choose a remote-session name up to 120 characters")
    command = data.get("remote_command")
    if command is None:
        command = ""
    validate_command(command, allow_empty=mode == "interactive")
    stdin = data.get("stdin")
    if stdin is not None and (
        not isinstance(stdin, str) or len(stdin.encode()) > 65536 or "\0" in stdin
    ):
        raise ValueError("RNX input is too large")
    flags = {}
    for field, default in [
        ("mirror", False),
        ("no_id", False),
        ("detailed", True),
        ("autostart", True),
    ]:
        value = data.get(field, default)
        if type(value) is not bool:
            raise ValueError("Invalid " + field)
        flags[field] = value
    return dict(
        mode=mode,
        name=name.strip(),
        destination=destination,
        remote_command=command,
        stdin=stdin,
        rows=bounded_number(data.get("rows"), 40, 1, 1000, integral=True),
        cols=bounded_number(data.get("cols"), 120, 1, 1000, integral=True),
        timeout=bounded_number(data.get("timeout"), 60, 1, 600),
        result_timeout=bounded_number(data.get("result_timeout"), 120, 1, 600),
        stdout_limit=bounded_number(
            data.get("stdout_limit"), 65536, 0, MAX_STREAM, integral=True
        ),
        stderr_limit=bounded_number(
            data.get("stderr_limit"), 65536, 0, MAX_STREAM, integral=True
        ),
        **flags,
    )


def validate_command(command, *, allow_empty=False):
    if (
        not isinstance(command, str)
        or "\0" in command
        or len(command.encode()) > MAX_COMMAND
    ):
        raise ValueError("Use a remote command up to 4096 UTF-8 bytes")
    if not command.strip() and not allow_empty:
        raise ValueError("Enter the remote command to run")


def verified_result(response, config):
    if (
        type(response) is not list
        or len(response) != 8
        or type(response[0]) is not bool
    ):
        raise ValueError("The RNX host returned an invalid result")
    executed, code, stdout, stderr, out_total, err_total, started, ended = response
    if not executed:
        raise RuntimeError("The remote host could not execute the command")
    if type(code) is not int or not -(2**31) <= code < 2**32:
        raise ValueError("The RNX host returned an invalid exit status")
    for stream, total, limit in [
        (stdout, out_total, config["stdout_limit"]),
        (stderr, err_total, config["stderr_limit"]),
    ]:
        if (
            not isinstance(stream, bytes)
            or len(stream) > limit
            or type(total) is not int
            or not len(stream) <= total < 2**63
        ):
            raise ValueError("The RNX host exceeded the requested output limit")
    for timestamp in [started, ended]:
        if timestamp is not None and (
            type(timestamp) not in (int, float)
            or not math.isfinite(timestamp)
            or timestamp < 0
        ):
            raise ValueError("The RNX host returned an invalid command time")
    return code, stdout, stderr, out_total, err_total


class RemoteSession(Session):
    def record(self):
        return {**super().record(), "mode": self.config["mode"]}

    async def request_command(self, command):
        validate_command(command)
        self.guard()
        complete = self.manager.loop.create_future()
        maximum = self.config["stdout_limit"] + self.config["stderr_limit"] + 65536

        def received(receipt):
            def deliver():
                if complete.done():
                    return
                if receipt.status == RNS.RequestReceipt.FAILED:
                    complete.set_exception(ConnectionError("The RNX request failed"))
                else:
                    complete.set_result(receipt.response)

            with contextlib.suppress(RuntimeError):
                self.manager.loop.call_soon_threadsafe(deliver)

        def progress(receipt):
            size = getattr(receipt, "response_transfer_size", 0)
            if type(size) is int and size > maximum:

                def reject():
                    if complete.done():
                        return
                    complete.set_exception(
                        ValueError("The RNX response exceeded its receiving capacity")
                    )
                    if self.link is not None:
                        with contextlib.suppress(Exception):
                            self.link.teardown()

                with contextlib.suppress(RuntimeError):
                    self.manager.loop.call_soon_threadsafe(reject)

        timeout = self.config["timeout"] + min(60, max(1, self.link.rtt * 4))
        payload = [
            command.encode(),
            self.config["timeout"],
            self.config["stdout_limit"],
            self.config["stderr_limit"],
            self.config["stdin"].encode() if self.config["stdin"] is not None else None,
        ]
        self.guard()
        receipt = self.link.request(
            "command",
            payload,
            response_callback=received,
            failed_callback=received,
            progress_callback=progress,
            timeout=timeout,
            max_response_size=maximum,
        )
        if receipt is False or receipt is None:
            raise ConnectionError("The RNX command could not be requested")
        self.last_command = command
        self.changed()
        end = self.manager.loop.time() + timeout + self.config["result_timeout"]
        try:
            while not complete.done():
                self.guard(
                    check_link=receipt.status
                    not in (RNS.RequestReceipt.FAILED, RNS.RequestReceipt.READY)
                )
                if self.manager.loop.time() >= end:
                    raise TimeoutError(
                        "The RNX result did not arrive before its time limit"
                    )
                await asyncio.sleep(0.02)
            self.guard(check_link=False)
            value = complete.result()
        finally:
            if not complete.done():
                complete.cancel()
            elif not complete.cancelled():
                complete.exception()
        code, stdout, stderr, out_total, err_total = verified_result(value, self.config)
        self.append(stdout.decode("utf-8", "replace"))
        self.append(stderr.decode("utf-8", "replace"))
        if len(stdout) < out_total or len(stderr) < err_total:
            self.append(
                "\r\nRemote output was truncated to the selected byte limits.\r\n"
            )
        self.remote_exit_code = code
        self.last_exit_code = code if self.config["mirror"] else 0
        if self.config["detailed"]:
            self.append("\r\nRemote exit status: " + str(code) + "\r\n")
        self.changed()
        return code

    async def run(self):
        try:
            self.guard()
            destination = bytes.fromhex(self.config["destination"])
            if not RNS.Transport.has_path(destination):
                self.append("Finding Reticulum path…\r\n")
                self.guard()
                RNS.Transport.request_path(destination)
                await self.until(
                    lambda: RNS.Transport.has_path(destination),
                    max(
                        self.config["timeout"],
                        path_response_window(destination, self.manager.probe.reticulum),
                    ),
                )
            self.guard()
            identity = RNS.Identity.recall(destination)
            if (
                identity is None
                or RNS.Destination.hash_from_name_and_identity("rnx.execute", identity)
                != destination
            ):
                raise ValueError("The destination is not a verified RNX host")
            remote = RNS.Destination(
                identity, RNS.Destination.OUT, RNS.Destination.SINGLE, "rnx", "execute"
            )
            self.guard()
            self.link = RNS.Link(remote)
            await self.until(
                lambda: self.link.status == RNS.Link.ACTIVE,
                max(
                    self.config["timeout"],
                    link_establishment_window(
                        self.link, destination, self.manager.probe.reticulum
                    ),
                ),
            )
            if not self.config["no_id"]:
                self.guard()
                self.link.identify(self.manager.probe.source.identity)
                await asyncio.sleep(min(1, self.link.rtt * 1.1 + 0.05))
            self.append("Connected to remote RNX host.\r\n")
            if self.config["mode"] == "execute":
                await self.request_command(self.config["remote_command"])
                self.status = "failed" if self.last_exit_code else "stopped"
                if self.last_exit_code:
                    self.last_error = "Remote command exited with status " + str(
                        self.last_exit_code
                    )
            else:
                self.append(
                    "Enter commands below. Commands run on the remote host.\r\n"
                )
                while True:
                    self.guard()
                    if b"\n" not in self.input:
                        await asyncio.sleep(0.05)
                        continue
                    line, _, remainder = self.input.partition(b"\n")
                    self.input[:] = remainder
                    command = line.rstrip(b"\r").decode("utf-8")
                    if not command.strip():
                        continue
                    await self.request_command(command)
        except asyncio.CancelledError:
            if self.status != "failed":
                self.status = "stopped"
        except Exception as error:
            self.status = "failed"
            self.last_error = str(error)[:240]
            self.append("\r\n" + self.last_error + "\r\n")
        finally:
            if self.link is not None:
                with contextlib.suppress(Exception):
                    self.link.teardown()
            self.link = None
            self.input.clear()
            self.changed()


class RemoteExecutionRuntime(TerminalRuntime):
    def __init__(self, probe, folder, blocked, publish):
        super().__init__(
            probe,
            folder,
            blocked,
            publish,
            session_type=RemoteSession,
            configure=configuration,
            namespace="rnx",
        )
