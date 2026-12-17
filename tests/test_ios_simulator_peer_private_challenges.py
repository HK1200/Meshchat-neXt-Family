"""Native deletion challenges must get genuine signed fixture replies."""

from contextlib import ExitStack
import struct
import zlib
import json
import os
import pytest
from pathlib import Path
import subprocess
import sys
from urllib.request import urlopen

from test_next_ios_tcp_integration import api, backend, private_request, run_server, start, wait

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("capture_mode", [None, "Family", "neXt"])
def test_actual_private_fixture_echoes_all_three_native_ui_challenges(tmp_path, capture_mode):
    store_capture = capture_mode == "Family"
    next_capture = capture_mode == "neXt"
    folder = tmp_path / "peer"
    with (tmp_path / "echo.log").open("w") as log, ExitStack() as stack:
        environment = dict(os.environ)
        environment.pop("FAMILY_STORE_SCREENSHOTS", None)
        environment.pop("NEXT_STORE_SCREENSHOTS", None)
        if store_capture:
            environment["FAMILY_STORE_SCREENSHOTS"] = "1"
        if next_capture:
            environment["NEXT_STORE_SCREENSHOTS"] = "1"
        process = subprocess.Popen(
            [
                sys.executable,
                str(ROOT / "ios/simulator-peer.py"),
                str(folder),
                "local-no-drop",
                "attachment-echo",
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
            env=environment,
        )

        def stop():
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)

        stack.callback(stop)
        wait(lambda: (folder / "peer.json").is_file(), timeout=30)
        fixture = json.loads((folder / "peer.json").read_text())
        assert fixture["host"] == "127.0.0.1"
        assert fixture["message"].startswith("Hello from simulator ")
        assert ("captureMessage" in fixture) == store_capture
        if store_capture:
            assert fixture["captureMessage"] == "Made it home safely."
            assert fixture["captureReply"] == "Thanks! I will be there soon."
        assert fixture["deleteMessage"] == "Delete proof: " + fixture["message"]
        assert fixture["freshMessage"] == "Fresh after delete: " + fixture["message"]
        app = tmp_path / "app"
        app.mkdir()
        ready = app / "backend.url"
        settings = app / "peers.json"
        settings.write_text(
            json.dumps(
                dict(
                    address=fixture["address"],
                    peers=[
                        dict(
                            id="isolated",
                            host="127.0.0.1",
                            port=fixture["port"],
                            enabled=True,
                        )
                    ],
                )
            )
        )
        start(stack, run_server, app, ready, settings)
        wait(ready.is_file)
        base = backend(ready)
        token = api(base, "auth/csrf")[1]["csrf_token"]
        challenges = [(fixture[key], "Echo: " + fixture[key], True) for key in ("message", "deleteMessage", "freshMessage")]
        if store_capture:
            challenges.insert(0, (fixture["captureMessage"], fixture["captureReply"], True))
        if next_capture:
            dialogue = fixture["captureDialogue"]
            assert len(dialogue) == 9
            assert len({row["message"] for row in dialogue}) == len(dialogue)
            assert len({row["reply"] for row in dialogue}) == len(dialogue)
            assert all(row[key].strip() for row in dialogue for key in ("message", "reply"))
            ui = (ROOT / "ios/NextRuntimeProbe/Tests/ProbeUITests.swift").read_text()
            assert f"XCTAssertEqual(dialogue.count, {len(dialogue)})" in ui
            challenges += [(row["message"], row["reply"], False) for row in fixture["captureDialogue"]]
        else:
            assert "captureDialogue" not in fixture
        # Store captures run the complete Family message journey too. They
        # must retain its signed long-history proof; neXt's separate capture
        # protocol remains unchanged.
        if not next_capture:
            assert fixture["historyMessage"] == "Long conversation: " + fixture["message"]
            assert len(fixture["historyReply"].splitlines()) == 48
            challenges.append((fixture["historyMessage"], fixture["historyReply"], False))
        else:
            assert "historyMessage" not in fixture and "historyReply" not in fixture
        for text, expected_reply, expect_attachment in challenges:
            status, _ = api(
                base,
                "lxmf-messages/send",
                token=token,
                body={
                    "lxmf_message": {
                        "destination_hash": fixture["address"],
                        "content": text,
                    },
                },
            )
            assert status == 200

            def echoed():
                rows = api(base, "lxmf-messages/conversation/" + fixture["address"])[1][
                    "lxmf_messages"
                ]
                return next((row for row in rows
                    if row["content"] == expected_reply
                    and row["state"] == "received"
                    and row["source_hash"] == fixture["address"]), None)

            received = wait(echoed, timeout=65)
            fields = received.get("fields") or {}
            assert bool(fields.get("image")) == expect_attachment
            assert bool(fields.get("file_attachments")) == expect_attachment
            if expect_attachment:
                # A native image preview must receive a complete valid PNG,
                # not merely a signature that a tolerant decoder accepts.
                # Conversation pages intentionally omit binary payloads.
                # Read the authenticated download used by the real image view.
                with urlopen(private_request(base,
                    "/api/v1/lxmf-messages/attachment/" + received["hash"] + "/image"), timeout=10) as response:
                    assert response.headers["Content-Type"].startswith("image/png")
                    image = response.read()
                assert image[:8] == b"\x89PNG\r\n\x1a\n"
                offset = 8
                chunks = []
                pixels = b""
                while offset < len(image):
                    length = struct.unpack(">I", image[offset:offset + 4])[0]
                    kind = image[offset + 4:offset + 8]
                    data = image[offset + 8:offset + 8 + length]
                    checksum = struct.unpack(">I", image[offset + 8 + length:offset + 12 + length])[0]
                    assert checksum == zlib.crc32(kind + data) & 0xffffffff
                    if kind == b"IHDR":
                        assert struct.unpack(">II", data[:8]) == (1, 1)
                    if kind == b"IDAT":
                        pixels += data
                    chunks.append(kind)
                    offset += length + 12
                assert chunks == [b"IHDR", b"IDAT", b"IEND"]
                assert offset == len(image) and len(zlib.decompress(pixels)) == 3


@pytest.mark.parametrize("flag", ["FAMILY_STORE_SCREENSHOTS", "NEXT_STORE_SCREENSHOTS"])
def test_store_capture_refuses_public_peer_before_creating_a_network_fixture(tmp_path, flag):
    folder = tmp_path / "must-not-exist"
    result = subprocess.run(
        [sys.executable, str(ROOT / "ios/simulator-peer.py"), str(folder), "rmap"],
        env=dict(os.environ, **{flag: "1"}),
        capture_output=True, text=True, timeout=20,
    )
    assert result.returncode != 0
    assert "Store screenshot fixtures must stay on loopback" in result.stderr
    assert not folder.exists()
