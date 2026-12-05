"""A retired room-link callback must not change Family's live session."""
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest
import RNS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app/src/main/python'))
from meshchatnext.src.backend.rrc import manager as module
from family_rooms import FamilyHub as RRCHub


class FakeManager:
    def __init__(self):
        self.identity = RNS.Identity()
        self.history_per_room_cap = 0
    def _notify_change(self, hub=None): pass
    def _notify_messages(self, hub, message): pass
    def active_room_for(self, hub): return None
    def save(self): pass


def live_path(monkeypatch, identity):
    interface = SimpleNamespace(online=True, detached=False)
    monkeypatch.setattr(module, "slowest_online_bitrate", lambda: None)
    monkeypatch.setattr(RNS.Transport, "has_path", lambda _: True)
    monkeypatch.setattr(RNS.Transport, "next_hop_interface", lambda _: interface)
    monkeypatch.setattr(RNS.Transport, "interfaces", [interface])
    monkeypatch.setattr(RNS.Identity, "recall", lambda _: identity)
    return interface


@pytest.mark.parametrize(
    "packet_owner",
    ["replacement", "retired_epoch", "closed", "manual_disconnect", "current"],
)
def test_only_current_link_packet_can_complete_welcome(monkeypatch, packet_owner):
    """An old authenticated callback cannot welcome the replacement session."""
    from meshchatnext.src.backend.rrc import protocol as proto

    remote = RNS.Identity()
    hub = RRCHub(
        FakeManager(), RNS.Destination.hash_from_name_and_identity("rrc.hub", remote)
    )
    hub.manager.find_local_server = lambda _: None
    welcomed = []
    hub.manager._on_welcome = lambda current: welcomed.append(current)
    hub.auto_reconnect = False
    hub.auto_list = False
    hub._connect_epoch = 1
    live_path(monkeypatch, remote)
    real = RNS.Link
    links = []

    class PacketLink:
        PENDING, ACTIVE, CLOSED = real.PENDING, real.ACTIVE, real.CLOSED

        def __init__(self, destination, established_callback, closed_callback):
            self.status = self.ACTIVE
            self.closed_callback = closed_callback
            links.append(self)

        def set_packet_callback(self, callback):
            self.packet_callback = callback

        def teardown(self):
            self.status = self.CLOSED
            self.closed_callback(self)

    monkeypatch.setattr(RNS, "Link", PacketLink)
    hub._connect_worker(hub._connect_epoch)
    original = links[0]
    assert hub.link is original
    hub.status = RRCHub.STATUS_CONNECTING
    hub.welcomed = False
    if packet_owner == "replacement":
        hub.link = SimpleNamespace(status=real.ACTIVE)
    elif packet_owner == "retired_epoch":
        hub._connect_epoch += 1  # New connect() has not published its link yet.
    elif packet_owner == "closed":
        original.status = real.CLOSED
    elif packet_owner == "manual_disconnect":
        hub._manual_disconnect = True
    original.packet_callback(
        proto.encode(proto.make_envelope(proto.T_WELCOME, src=remote.hash)),
        SimpleNamespace(link=original),
    )
    if packet_owner == "current":
        assert hub.welcomed
        assert hub.status == RRCHub.STATUS_CONNECTED
        assert welcomed == [hub]
    else:
        assert not hub.welcomed, "An obsolete packet completed a new handshake"
        assert hub.status == RRCHub.STATUS_CONNECTING
        assert not welcomed
