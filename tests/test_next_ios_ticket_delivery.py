"""Replies must satisfy an ordinary neXt receiver's stamp and reply-ticket rules."""
from contextlib import ExitStack
import json
from pathlib import Path
import socket
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'ios/NextRuntimeProbe'), str(ROOT / 'app/src/main/python')]
from test_next_ios_tcp_integration import api, backend, run_server, start, wait


def ticket_receiver(folder, port, pipe):
    import LXMF
    import RNS
    folder.mkdir()
    (folder / 'config').write_text('[reticulum]\nshare_instance = No\nenable_transport = Yes\n[interfaces]\n[[Private stamp peer]]\ntype = TCPServerInterface\nenabled = Yes\nlisten_ip = 127.0.0.1\nlisten_port = ' + str(port) + '\n')
    RNS.Reticulum(configdir=str(folder), loglevel=1)
    listeners = list(RNS.Transport.interfaces)
    assert len(listeners) == 1 and listeners[0].bind_ip == '127.0.0.1'
    listeners[0].ingress_control = False
    identity = RNS.Identity()
    router = LXMF.LXMRouter(identity=identity, storagepath=str(folder / 'lxmf'), autopeer=False, enforce_stamps=True)
    source = router.register_delivery_identity(identity, display_name='Private stamped receiver', stamp_cost=8)
    def received(message):
        assert message.signature_validated and message.stamp_valid
        with (folder / 'received.jsonl').open('a') as stream:
            stream.write(json.dumps({'hash': message.hash.hex(), 'content': message.content_as_string(), 'valid_stamp': message.stamp_valid}) + '\n')
    router.register_delivery_callback(received)
    pipe.send(source.hash.hex())
    while True:
        command = pipe.recv()
        if command == 'announce':
            source.announce()
        else:
            address = bytes.fromhex(command['send_to'])
            remote = RNS.Identity.recall(address)
            assert remote is not None
            target = RNS.Destination(remote, RNS.Destination.OUT, RNS.Destination.SINGLE, 'lxmf', 'delivery')
            message = LXMF.LXMessage(target, source, 'Private reply-ticket offer', desired_method=LXMF.LXMessage.DIRECT, include_ticket=True)
            router.handle_outbound(message)


def test_signed_reply_with_ticket_is_saved_by_standard_stamp_enforcing_receiver(tmp_path):
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0)); port = listener.getsockname()[1]
    app = tmp_path / 'app'; app.mkdir()
    settings = app / 'peers.json'; settings.write_text(json.dumps({'host': '127.0.0.1', 'port': port}))
    receiver = tmp_path / 'receiver'; ready = app / 'backend.url'
    with ExitStack() as lifetime:
        _, pipe = start(lifetime, ticket_receiver, receiver, port)
        assert pipe.poll(15); address = pipe.recv()
        start(lifetime, run_server, app, ready, settings)
        wait(ready.exists); base = backend(ready); token = api(base, 'auth/csrf')[1]['csrf_token']
        pipe.send('announce')
        wait(lambda: api(base, 'announces?destination_hash=' + address)[1]['announces'])
        own = ready.with_suffix('.address').read_text()
        pipe.send({'send_to': own})
        wait(lambda: api(base, 'lxmf-messages/conversation/' + address)[1]['lxmf_messages'])
        code, result = api(base, 'lxmf-messages/send', body={'lxmf_message': {'destination_hash': address, 'content': 'Reply with a valid ticket', 'fields': {}}}, token=token)
        assert code == 200; key = result['lxmf_message']['hash']
        def rows():
            return api(base, 'lxmf-messages/conversation/' + address)[1]['lxmf_messages']
        wait(lambda: any(row['hash'] == key and row['state'] == 'delivered' for row in rows()))
        path = receiver / 'received.jsonl'
        assert path.exists(), 'A transport receipt did not mean the stamp-enforcing receiver accepted the message'
        accepted = [json.loads(line) for line in path.read_text().splitlines()]
        assert accepted == [{'hash': key, 'content': 'Reply with a valid ticket', 'valid_stamp': True}]


def test_current_reply_ticket_preserves_signed_file_photo_and_reply_after_cold_recreation():
    import runpy
    from types import SimpleNamespace
    import LXMF
    import RNS
    import durable_outbox
    from messaging_probe import MessagingProbe
    sample = runpy.run_path(str(ROOT / 'ios/test-next-durable-outbox.py'))['sample']
    fields = {LXMF.FIELD_FILE_ATTACHMENTS: [['private.bin', b'exact bytes\x00']],
              LXMF.FIELD_IMAGE: ['png', b'private photo bytes'],
              LXMF.FIELD_REPLY_TO: b'r' * 32}
    original, builder, row, policy = sample('Private quoted reply', fields)
    RNS.Identity.remember(None, original.source_hash, original.source.identity.get_public_key())
    packed = original.packed
    original_fields = RNS.vendor.umsgpack.unpackb(packed[96:])[:4]
    ticket = b't' * LXMF.LXMessage.TICKET_LENGTH
    captured = []
    probe = object.__new__(MessagingProbe)
    probe.router = SimpleNamespace(get_outbound_ticket=lambda address: ticket,
                                   handle_outbound=lambda message: captured.append(message.packed))
    for message in (original, durable_outbox.recreate(packed, row['hash'], row['destination_hash'], builder, policy)):
        probe.send(message)
        received = LXMF.LXMessage.unpack_from_bytes(captured[-1])
        assert received.hash == original.hash and received.signature_validated
        assert received.timestamp == original.timestamp and received.fields == fields
        assert received.validate_stamp(8, tickets=[ticket])
        assert RNS.vendor.umsgpack.unpackb(captured[-1][96:])[:4] == original_fields
        assert message.signature == original.signature


def test_without_a_reply_ticket_stamp_generation_stays_owned_by_standard_router():
    import runpy
    from types import SimpleNamespace
    from messaging_probe import MessagingProbe
    sample = runpy.run_path(str(ROOT / 'ios/test-next-durable-outbox.py'))['sample']
    message, _, _, _ = sample()
    packed = message.packed; queued = []
    probe = object.__new__(MessagingProbe)
    probe.router = SimpleNamespace(get_outbound_ticket=lambda address: None,
                                   handle_outbound=queued.append)
    probe.send(message)
    assert queued == [message] and message.packed == packed and message.defer_stamp
