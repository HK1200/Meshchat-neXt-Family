"""Disposable LXMF echo peer for local and public simulator smoke tests."""
import json
import os
from pathlib import Path
import secrets
import socket
import time
import sys
import threading

import LXMF
import RNS


def main(folder, public, drop_test=False, attachment_echo=False, location_echo=False, nomad_browser=False, require_stamps=False):
    if require_stamps and public:
        raise ValueError("Stamp and reply-ticket fixtures must stay on loopback")
    store_capture = os.environ.get("FAMILY_STORE_SCREENSHOTS") == "1"
    next_capture = os.environ.get("NEXT_STORE_SCREENSHOTS") == "1"
    if (store_capture or next_capture) and public:
        raise ValueError("Store screenshot fixtures must stay on loopback")
    capture_message = "Made it home safely." if store_capture else None
    capture_reply = "Thanks! I will be there soon." if store_capture else None
    capture_dialogue = [
        {"message": "Made it to the lake.", "reply": "How was the trail?"},
        {"message": "A bit muddy by the bridge.", "reply": "Did you take the ridge path?"},
        {"message": "Yes, the view was worth it.", "reply": "Take me next time!"},
        {"message": "How about next weekend?", "reply": "Saturday works for me."},
        {"message": "Want to catch the sunrise?", "reply": "Only if you bring coffee."},
        {"message": "Deal. Meet at the trailhead?", "reply": "Which entrance?"},
        {"message": "The one by the old mill.", "reply": "Got it. What time?"},
        {"message": "Six should give us plenty of time.", "reply": "Perfect. I can bring breakfast."},
        {"message": "Those blueberry muffins again?", "reply": "Already on the list!"},
    ] if next_capture else []
    next_replies = {row["message"]: row["reply"] for row in capture_dialogue}
    if public and nomad_browser:
        raise ValueError("Nomad browser fixtures must stay on loopback")
    if public and location_echo:
        raise ValueError("Synthetic location fixtures must stay on loopback")
    if public and attachment_echo:
        raise ValueError("Attachment fixtures must stay on loopback")
    folder.mkdir()
    config = "[reticulum]\nshare_instance = No\n"
    if public:
        host = "rmap.world"
        for port in (4343, 4242):
            try:
                with socket.create_connection((host, port), timeout=5):
                    break
            except OSError as error:
                print(f"{host}:{port} unavailable: {error}", flush=True)
        else:
            raise RuntimeError(f"Neither published RMAP TCP port is reachable on {host}")
        config += (
            "enable_transport = No\n[interfaces]\n[[Public Test Peer]]\n"
            f"type = TCPClientInterface\nenabled = Yes\ntarget_host = {host}\ntarget_port = {port}\n"
        )
    else:
        host = "127.0.0.1"
        with socket.socket() as listener:
            listener.bind((host, 0))
            port = listener.getsockname()[1]
        config += (
            "enable_transport = Yes\n[interfaces]\n[[Simulator Test]]\n"
            f"type = TCPServerInterface\nenabled = Yes\nlisten_ip = {host}\nlisten_port = {port}\n"
        )
    (folder / "config").write_text(config)
    RNS.Reticulum(configdir=str(folder), loglevel=1)
    if public:
        deadline = time.monotonic() + 25
        while not any(interface.online for interface in RNS.Transport.interfaces):
            if time.monotonic() >= deadline:
                raise RuntimeError(f"Could not connect the echo peer to {host}:{port}")
            time.sleep(0.2)
    identity = RNS.Identity()
    router = LXMF.LXMRouter(identity=identity, storagepath=str(folder / "lxmf"), autopeer=False, enforce_stamps=require_stamps)
    peer_name = "Mom" if store_capture else "Simulator echo peer"
    if next_capture:
        peer_name = "Casey"
    destination = router.register_delivery_identity(identity, display_name=peer_name, stamp_cost=8 if require_stamps else 0)

    challenge = "Hello from simulator " + secrets.token_hex(4)
    reconnect_message = "Hello after reconnect " + secrets.token_hex(4) if drop_test else None
    # Explicit private-only challenges for independent native history deletion.
    delete_message = "Delete proof: " + challenge if not public else None
    fresh_message = "Fresh after delete: " + challenge if not public else None
    location_receipt = "Location receipt: " + challenge if location_echo else None
    # Store screenshots run the ordinary Family message journey as well as
    # the clean listing journey. Keep its private signed long-history reply;
    # neXt's separate capture protocol and public peers remain unchanged.
    history_message = "Long conversation: " + challenge if not public and not next_capture else None
    history_reply = "\n".join(f"Private history row {i:02d}: {challenge}" for i in range(1, 49)) if history_message else None

    def drop_client(_):
        from RNS.Interfaces.TCPInterface import TCPServerInterface

        for listener in RNS.Transport.interfaces:
            if isinstance(listener, TCPServerInterface):
                for client in tuple(listener.spawned_interfaces):
                    if client.socket is not None:
                        try:
                            client.socket.shutdown(socket.SHUT_RDWR)
                        except OSError:
                            pass

    def diagnostic(event, message):
        if not public:
            kind = {challenge: "initial", reconnect_message: "reconnect",
                    delete_message: "delete", fresh_message: "fresh"}.get(message.content_as_string(), "unknown")
            if location_echo and message.content_as_string() == "":
                kind = "synthetic_location"
            print(json.dumps({"event": event, "fixture": kind}), flush=True)

    def reply(message, location=False):
        deadline = time.monotonic() + 45
        next_request = 0
        while time.monotonic() < deadline:
            if RNS.Transport.has_path(message.source_hash) and RNS.Identity.recall(message.source_hash):
                verified = message if message.signature_validated else LXMF.LXMessage.unpack_from_bytes(message.packed)
                if verified.signature_validated:
                    reply_to = verified.source
                    text = verified.content_as_string()
                    if location:
                        from simulator_location_fixture import valid_synthetic_location
                        if not valid_synthetic_location(verified):
                            diagnostic("synthetic_location_rejected", message)
                            return
                        diagnostic("signed_synthetic_location_verified", message)
                    fields = None
                    if attachment_echo and not location and text not in next_replies and text != history_message:
                        import base64
                        fields = {LXMF.FIELD_FILE_ATTACHMENTS: [["next-test.txt", b"Private signed attachment test"]],
                                  LXMF.FIELD_IMAGE: ["png", base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII=")]}
                    response = LXMF.LXMessage(
                        reply_to, destination, location_receipt if location else history_reply if text == history_message else capture_reply if store_capture and text == capture_message else next_replies.get(text, "Echo: " + text), fields=fields, desired_method=LXMF.LXMessage.DIRECT, include_ticket=require_stamps
                    )
                    def delivered(_):
                        diagnostic("echo_delivered", message)
                        if reconnect_message and text == challenge:
                            drop_client(_)
                    response.register_delivery_callback(delivered)
                    response.register_failed_callback(lambda _: diagnostic("echo_failed", message))
                    router.handle_outbound(response)
                    diagnostic("echo_queued", message)
                return
            now = time.monotonic()
            if now >= next_request:
                RNS.Transport.request_path(message.source_hash)
                next_request = now + 10
            time.sleep(0.2)
        print("No return path to the simulator test client", flush=True)

    def echo(message):
        location = (location_echo and message.content_as_string() == "" and
                    isinstance(message.fields, dict) and LXMF.FIELD_TELEMETRY in message.fields)
        if not location and message.content_as_string() not in (challenge, reconnect_message, delete_message, fresh_message, capture_message, history_message) and message.content_as_string() not in next_replies:
            return
        if message.signature_validated or message.unverified_reason == LXMF.LXMessage.SOURCE_UNKNOWN:
            diagnostic("message_received", message)
            threading.Thread(target=reply, args=(message, location), daemon=True).start()

    nomad = None
    if nomad_browser:
        nomad = RNS.Destination(identity, RNS.Destination.IN, RNS.Destination.SINGLE, 'nomadnetwork', 'node')
        nomad_page = 'neXt iOS Nomad fixture page\n\n`[Download Nomad sample`:/file/nomad-test.txt]\n'
        nomad_bytes = b'Private native Nomad file export test'
        def page(path, data, request_id, link_id, remote_identity, requested_at):
            return nomad_page.encode()
        def file(path, data, request_id, link_id, remote_identity, requested_at):
            return ['nomad-test.txt', nomad_bytes]
        nomad.register_request_handler('/page/index.mu', response_generator=page, allow=RNS.Destination.ALLOW_ALL)
        nomad.register_request_handler('/file/nomad-test.txt', response_generator=file, allow=RNS.Destination.ALLOW_ALL)
        nomad.announce(app_data=b'Simulator Nomad node')

    rnx = None
    if nomad_browser:
        # Private UI fixture only: return one synthetic standard RNX result.
        # It never interprets or executes the command as a local shell/program.
        rnx = RNS.Destination(identity, RNS.Destination.IN, RNS.Destination.SINGLE, 'rnx', 'execute')
        rnx_command = 'echo private-native-rnx-' + secrets.token_hex(8)
        rnx_reply = 'Verified native RNX reply ' + secrets.token_hex(8)
        def remote_command(path, data, request_id, link_id, remote_identity, requested_at):
            if remote_identity is None or type(data) is not list or len(data) != 5:
                return None
            if data[0] != rnx_command.encode() or type(data[1]) not in (int, float):
                return None
            if not 1 <= data[1] <= 600 or any(type(value) is not int or not 0 <= value <= 131072 for value in data[2:4]):
                return None
            if data[4] not in (None, b''):
                return None
            output = (rnx_reply + '\n').encode()[:data[2]]
            return [True, 0, output, b'', len((rnx_reply + '\n').encode()), 0, time.time(), time.time()]
        rnx.register_request_handler('command', response_generator=remote_command, allow=RNS.Destination.ALLOW_ALL)
        rnx.announce(app_data=b'Private simulator RNX fixture')

    router.register_delivery_callback(echo)
    destination.announce()
    pending = folder / "peer.tmp"
    payload = {
        "host": host, "port": port, "address": destination.hash.hex(),
        "message": challenge, "reconnectMessage": reconnect_message,
        "deleteMessage": delete_message, "freshMessage": fresh_message,
    }
    if history_message:
        payload.update(historyMessage=history_message, historyReply=history_reply)
    if require_stamps:
        payload.update(stampCost=8, requiresValidStamps=True, includesReplyTickets=True)
    if store_capture:
        payload.update(captureMessage=capture_message, captureReply=capture_reply)
    if next_capture:
        payload["captureDialogue"] = capture_dialogue
    if location_echo:
        payload["locationReceipt"] = location_receipt
    if nomad_browser:
        payload['nomadAddress'] = nomad.hash.hex()
        payload['nomadPage'] = 'neXt iOS Nomad fixture page'
        payload.update(rnxAddress=rnx.hash.hex(), rnxCommand=rnx_command, rnxReply=rnx_reply)
    pending.write_text(json.dumps(payload))
    pending.replace(folder / "peer.json")
    threading.Event().wait()


if __name__ == "__main__":
    public = len(sys.argv) > 2 and sys.argv[2] == "rmap"
    main(Path(sys.argv[1]), public, drop_test=not public and sys.argv[2:3] != ["local-no-drop"], attachment_echo=sys.argv[3:4] == ["attachment-echo"], location_echo=sys.argv[4:5] == ["location-echo"], nomad_browser=sys.argv[5:6] == ["nomad-browser"], require_stamps=sys.argv[6:7] == ["require-stamps"])
