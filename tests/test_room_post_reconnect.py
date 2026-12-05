"""Retry only explicitly unsent room posts and bind them to the approved endpoint."""
import json
from pathlib import Path
import sys
import threading
from types import SimpleNamespace

import pytest
import RNS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app/src/main/python'))
import family_backend as backend
from family_rooms import FamilyHub, FamilyRooms


@pytest.fixture
def approved_room(monkeypatch):
    identity = RNS.Identity()
    record = {'id': 1, 'name': 'Private fixture', 'service': 'reticulum',
              'key': '11' * 16, 'channel': 'general', 'readOnly': False}
    owner = FamilyRooms.__new__(FamilyRooms)
    owner.state = {'rooms': [record]}
    owner.lock = threading.RLock()
    owner._operation_lock = threading.RLock()
    owner._online = True
    owner.identity = identity
    manager = SimpleNamespace(identity=identity, history_per_room_cap=0,
                              get_nickname=lambda: 'Private fixture',
                              _notify_change=lambda *a: None, _notify_messages=lambda *a: None,
                              active_room_for=lambda *a: None, save=lambda: None)
    hub = FamilyHub(manager, bytes.fromhex(record['key']))
    hub._had_session = True
    hub.auto_reconnect = True
    hub._manual_disconnect = False
    hub.status = hub.STATUS_CONNECTED
    hub.welcomed = True
    hub.rooms.add('general')
    hub.members['general'] = {identity.hash}
    hub.link = None
    owner.manager = SimpleNamespace(find_hub_by_hex=lambda h: hub if h == record['key'] else None)
    calls = []
    original = owner.post
    def post(*args):
        calls.append(args)
        return original(*args)
    monkeypatch.setattr(owner, 'post', post)
    monkeypatch.setattr(backend, '_rooms_enabled', True)
    monkeypatch.setattr(backend, '_rooms', owner)
    monkeypatch.setattr(backend, '_state', owner.state)
    return owner, hub, calls


def post(expected=None, room_id=1, text='private retry test'):
    payload = {'roomId': room_id, 'text': text}
    if expected is not None: payload['expectedRoom'] = expected
    return json.loads(backend.request(json.dumps({'action': 'room_post', 'payload': payload})))


def test_explicitly_unsent_approved_post_has_retry_marker(approved_room):
    owner, hub, calls = approved_room
    reply = post({'service': 'reticulum', 'key': '11' * 16, 'channel': 'general'})
    assert reply['ok'] is False
    assert reply.get('retryable') == 'reticulum-room-reconnect'
    assert len(calls) == 1 and not hub._pending_delivery
    assert not hub.get_messages('general')


def test_rebinding_room_cancels_before_post(approved_room):
    _owner, hub, calls = approved_room
    reply = post({'service': 'reticulum', 'key': '22' * 16, 'channel': 'general'})
    assert reply['ok'] is False and 'retryable' not in reply
    assert not calls and not hub._pending_delivery


def test_guardian_read_only_cancels_retry(approved_room):
    owner, hub, _calls = approved_room
    owner.state['rooms'][0]['readOnly'] = True
    reply = post()
    assert reply['ok'] is False and 'retryable' not in reply
    assert not hub._pending_delivery


def test_disabled_edition_cannot_start_retry(approved_room, monkeypatch):
    _owner, _hub, calls = approved_room
    monkeypatch.setattr(backend, '_rooms_enabled', False)
    reply = post()
    assert reply['ok'] is False and 'retryable' not in reply and not calls


def test_removed_room_cancels_before_post(approved_room):
    owner, _hub, calls = approved_room
    owner.state['rooms'].clear()
    reply = post({'service': 'reticulum', 'key': '11' * 16, 'channel': 'general'})
    assert reply['ok'] is False and 'retryable' not in reply and not calls


def test_manual_disconnect_is_not_retried(approved_room):
    _owner, hub, _calls = approved_room
    hub._manual_disconnect = True
    reply = post()
    assert reply['ok'] is False and 'retryable' not in reply


def test_uncertain_failure_is_not_retried(approved_room, monkeypatch):
    _owner, hub, _calls = approved_room
    def uncertain(*args): raise RuntimeError('not connected')
    monkeypatch.setattr(hub, 'send_message', uncertain)
    reply = post()
    assert reply['ok'] is False and 'retryable' not in reply


def test_room_commands_cannot_be_replayed(approved_room):
    _owner, hub, _calls = approved_room
    reply = post(text='/mode general +r')
    assert reply['ok'] is False and 'retryable' not in reply
    assert not hub._pending_delivery
