"""First live Reticulum TCP/LXMF test backend; standalone app identity and state."""
import base64,binascii,hashlib,hmac,json,os,re,secrets,threading,time,uuid,signal
_original_signal=signal.signal
def _android_signal(sig,handler):
    try:return _original_signal(sig,handler)
    except ValueError as e:
        if "main thread of the main interpreter" in str(e):return None
        raise
signal.signal=_android_signal
from pathlib import Path

DEFAULT_DEVICE_NAME='neXt Family'
ANNOUNCE_INTERVAL=60*60
TCP_ONLY_ACTIONS=frozenset({
    'setup','status','radio_batteries','unlock','lock','password','contacts','peer',
    'ios_network_context','call_routes','device_name','preferences','contact_card','qr_parse','discover_client','conversation_read','send',
    'mailbox_config','mailbox_sync','mailbox_route_get','mailbox_route_set','call_alert_route_get','call_alert_route_set','tcp_network_changed',
    'location_policy','location_start','location_stop','location_sample','location_suspend','ios_location_background',
    'room_save','room_remove','room_open','room_close','room_post','room_retry','room_discover','room_name','rnode','ios_bluetooth','meshcore_config','meshcore_contacts','meshcore_advert',
    'voice_config','voice_call','voice_answer','voice_hangup','voice_mute','voice_resolve','voice_presence','voice_keep_awake',
    'map_import_prepare','map_import','map_select','map_remove','map_tile',
    'incoming_delivery_limit','attachment_read',
})
_tcp_only=False
_ios_voice=False
_ios_voice_foreground=False
_ios_voice_presence_epoch=-1
_lock=threading.RLock()
_root=None
_state=None
_rns=None
_router=None
_rooms=None
_rooms_enabled=True
_room_error=''
_destination=None
_peer=None
_backup_peers=()
_radio=None
_locations=None
_maps=None
_meshcore=None
_voice=None
_voice_deferred=False
_network_context="unknown"
_ios_network_context_epoch=-1
_tcp_network_context=""
_room_names=None
_location_outbound={}
_error='Starting Reticulum'
_connecting=False
_connect_pending=None
_auth_failures=[]
_sessions={}
_outbound={}
_pending_inbound=set()
_announces={}
_client_lookup={}
_announce_lock=threading.RLock()
_announced_sessions={}
_announce_failures={}
_last_announce_primary={}
_path_request_lock=threading.Lock()
_path_request_last={}
_mailbox_lock=threading.Lock()
_mailbox_tcp_session=None

def _save():
    p=_root/'state.json';tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(_state),encoding='utf-8');os.chmod(tmp,0o600);tmp.replace(p)

def initialize(folder,*,tcp_only=False,ios_voice=False, store_build=False):
    global _rooms_enabled
    global _root,_state,_locations,_maps,_meshcore,_room_names,_tcp_only,_ios_voice
    with _lock:
        if _root:return
        _rooms_enabled = not store_build
        _tcp_only=tcp_only
        _ios_voice=ios_voice
        _root=Path(folder);_root.mkdir(parents=True,exist_ok=True)
        p=_root/'state.json'
        existing=p.exists()
        _state=json.loads(p.read_text(encoding='utf-8')) if existing else {'contacts':[],'messages':[],'peer':{'host':'rmap.world','port':4343,'enabled':False}}
        migrate_tcp = 'tcpPeers' not in _state
        if migrate_tcp:
            _set_tcp_peers(_legacy_tcp_peers(_state['peer']))
        _state.setdefault('setup_complete',existing)
        _state.setdefault('device_name',DEFAULT_DEVICE_NAME)
        _state.setdefault('preferences',{'announceEnabled':False,'searchEnabled':False,'roomAnnounceEnabled':False})
        if 'password_salt' not in _state:
            _state['password_salt']=secrets.token_hex(16)
            _state['password_hash']='' if not existing else _password(secrets.token_urlsafe(32))
            _save()
        elif migrate_tcp:
            _save()
    from family_room_names import RoomNames
    _room_names=RoomNames(_state,_lock,_save)
    if not _tcp_only or _ios_voice:
        from family_meshcore import FamilyMeshCore
        _meshcore=FamilyMeshCore(_state,_lock,_save,rooms_enabled=_rooms_enabled)
    from family_maps import MapStore
    if _tcp_only:_state.setdefault('active_map','apple')
    _maps=MapStore(_root,_state,_lock,_save)
    from family_location import FamilyLocation
    _locations=FamilyLocation(_state,_lock,_save,_cancel_location)
    if _meshcore:_meshcore.locations=_locations
    threading.Thread(target=_location_loop,daemon=True).start()
    if _state['setup_complete']:threading.Thread(target=_start,daemon=True).start()

def _cancel_location():
    for peer,message in list(_location_outbound.items()):
        if _router and message is not None and message.state not in [8,253,254,255]:_router.cancel_outbound(message.message_id)
    _location_outbound.clear()

def record_location(raw):
    if _locations:
        return _locations.record(json.loads(raw))
    from family_location import MOVING_SAMPLE_MS
    return MOVING_SAMPLE_MS

def location_error(error):
    if _locations:_locations.error=str(error)[:200]

def _location_loop():
    while True:
        try:
            if _locations:_locations.tick({'reticulum':_online(),'meshcore':bool(_meshcore and _meshcore.connected)},lambda peer,fix,generation:threading.Thread(target=_send_location,args=(peer,fix,generation),daemon=True).start())
        except Exception as exc:
            if _locations:_locations.error='Location update failed: '+str(exc)[:150]
        time.sleep(10)

def _send_location(peer,fix,generation):
    if peer.startswith('meshcore:'):
        if _meshcore:_meshcore.send_location(peer,fix,generation)
        return
    import RNS,LXMF
    from meshchatnext.src.backend.telemetry_utils import Telemeter
    try:
        address=bytes.fromhex(peer)
        if not _locations.can_send(peer,generation):return
        identity=_await_identity(address,lambda:_locations.can_send(peer,generation))
        if identity is None:return
        with _lock:
            if not _locations.can_send(peer,generation) or fix['last_update']<time.time()-120:return
            existing=_location_outbound.get(peer)
            if existing is not None and existing.state not in [8,253,254,255]:return
            destination=RNS.Destination(identity,RNS.Destination.OUT,RNS.Destination.SINGLE,'lxmf','delivery')
            message=LXMF.LXMessage(destination,_destination,'',fields={LXMF.FIELD_TELEMETRY:Telemeter.pack(location=fix)},desired_method=_delivery_method(address))
            _location_outbound[peer]=message;_router.handle_outbound(message)
    except Exception as exc:
        if _locations:_locations.error=str(exc)[:200]

def install_map(path,name,token):
    try:
        with _lock:_authorized({'token':token})
        return _install_map(path,name)
    except Exception as exc:return json.dumps({'ok':False,'error':str(exc)[:200]})

def install_catalog_map(path):
    return _install_map(path,'PNW and southern BC')

def _install_map(path,name):
    try:return json.dumps({'ok':True,'pack':_maps.install(path,name)})
    except Exception as exc:return json.dumps({'ok':False,'error':str(exc)[:200]})

def map_tile(key,z,x,y):return _maps.tile(key,z,x,y) if _maps else None

def map_source(z,x,y):return _maps.source(z,x,y) if _maps else ''

def _ios_voice_incoming(identity_hash):
    if _ios_voice_foreground:return True
    try:
        import RNS
        from _family_native_calls import consume
        address=RNS.Destination.hash_from_name_and_identity('lxst.telephony',identity_hash).hex()
        return consume(address) is True
    except Exception:
        # No native window exists in Android, ordinary host tests or a personal
        # preview that has never accepted an authenticated call wake.
        return False

def _password(value):
    return hashlib.pbkdf2_hmac('sha256',value.encode(),bytes.fromhex(_state['password_salt']),200000).hex()

def _authorized(payload):
    if not _state.get('setup_complete'):raise ValueError('Finish guardian setup first.')
    token=payload.get('token','');now=time.time()
    if token not in _sessions or _sessions[token]<now:raise ValueError('Unlock guardian settings again.')

def _start():
    global _rns,_router,_destination,_error,_rooms,_room_error,_radio,_voice
    try:
        import RNS,LXMF
        folder=_root/'reticulum';folder.mkdir(exist_ok=True)
        (folder/'config').write_text('[reticulum]\nshare_instance = No\nenable_transport = No\n[interfaces]\n')
        _rns=RNS.Reticulum(configdir=str(folder),loglevel=2)
        identity_path=_root/'identity'
        identity=RNS.Identity.from_file(str(identity_path)) if identity_path.exists() else RNS.Identity()
        if not identity_path.exists():identity.to_file(str(identity_path));os.chmod(identity_path,0o600)
        _router=LXMF.LXMRouter(identity=identity,storagepath=str(_root/'lxmf'),autopeer=False,enforce_stamps=False,delivery_limit=_incoming_limit()/1000)
        from lxmf_reconnect import install_reconnect_recovery
        install_reconnect_recovery(_router)
        with _announce_lock,_lock:
            _destination=_router.register_delivery_identity(identity,display_name=_state['device_name'],stamp_cost=0)
        _router.register_delivery_callback(_receive, require_propagation_delivery=_tcp_only)
        if _meshcore:_meshcore.identity=identity
        from family_call_alerts import FamilyCallHints
        call_hints=FamilyCallHints(identity,_state,_lock)
        if not _tcp_only:
            from family_voice import FamilyVoice
            _voice=FamilyVoice(identity,_state,_lock,_save,route_context=_voice_route_context,autostart=not _voice_deferred,hints=call_hints)
        elif _ios_voice:
            from family_voice import FamilyVoice
            _voice=FamilyVoice(identity,_state,_lock,_save,gate=lambda acquire:not acquire or _ios_voice_foreground,incoming_gate=_ios_voice_incoming,route_context=_voice_route_context,hints=call_hints)
        try:
            from family_rooms import FamilyRooms
            if _rooms_enabled:
                _rooms=FamilyRooms(_root,identity,_state,_lock,_save)
        except Exception as exc:
            _room_error=str(exc)
            import traceback;traceback.print_exc()
        class Clients:
            aspect_filter='lxmf.delivery'
            receive_path_responses=True
            def received_announce(self,destination_hash,announced_identity,app_data,announce_packet_hash=None):
                _remember_client(destination_hash,app_data)
        RNS.Transport.register_announce_handler(Clients())
        with _lock:
            for m in _state['messages']:
                if not m.get('incoming') and not m['status'].startswith(('Delivered','Failed','Not sent','Not confirmed')):
                    m['status']='Interrupted · delivery not confirmed'
            _save()
        from family_radios import Radio
        _radio=Radio(_rns,on_ready=_announce_available_routes,on_retire=lambda interface:_rooms.retire_interface(interface) if _rooms else None,network_only=_tcp_only)
        _radio.configure(_state.get('rnode'))
        for contact in _state['contacts']:
            if contact.get('identityPublicKey'):RNS.Identity.remember(None,bytes.fromhex(contact['addresses']['lxmf']),bytes.fromhex(contact['identityPublicKey']))
        _error=''
        _connect()
    except Exception as e:
        _error=str(e)
        import traceback;traceback.print_exc()

def _tcp_interfaces():
    return tuple(interface for interface in (_peer, *_backup_peers) if interface is not None)

def _online_tcp():
    return next((interface for interface in _tcp_interfaces() if interface.online), None)

DEFAULT_TCP_PEERS = (
    ('rmap.world', 4343),
    ('rmap.world', 4242),
    ('reticulum.washmesh.net', 7242),
    ('rns.chimesh.org', 4242),
)


def _tcp_key(host, port):
    return host.lower().rstrip('.'), port


def _legacy_tcp_peers(peer):
    primary = (peer['host'], peer['port'])
    uses_default = _tcp_key(*primary) in DEFAULT_TCP_PEERS[:2]
    endpoints = list(DEFAULT_TCP_PEERS) if uses_default else [primary]
    backup = (peer.get('backupHost'), peer.get('backupPort'))
    if backup[0] and _tcp_key(*backup) not in {_tcp_key(*endpoint) for endpoint in endpoints}:
        endpoints.append(backup)
    saved = {_tcp_key(*endpoint) for endpoint in endpoints}
    rows = [(host, port, bool(peer['enabled'])) for host, port in endpoints]
    if not uses_default:
        rows.extend((host, port, False) for host, port in DEFAULT_TCP_PEERS if (host, port) not in saved)
    return [
        {'id': str(index), 'host': host, 'port': port, 'enabled': enabled}
        for index, (host, port, enabled) in enumerate(rows)
    ]


def _configured_tcp_peers():
    if 'tcpPeers' in _state:
        return _state['tcpPeers']
    return _legacy_tcp_peers(_state['peer'])


def _set_tcp_peers(peers):
    _state['tcpPeers'] = peers
    # The Android boot receiver reads this summary directly from state.json.
    _state['peer'] = {'host': peers[0]['host'], 'port': peers[0]['port'],
                      'enabled': any(peer['enabled'] for peer in peers)}


def _tcp_connection_status(peers):
    running = {_tcp_key(interface.target_ip, interface.target_port): interface
               for interface in _tcp_interfaces()}
    rows = []
    for peer in peers:
        interface = running.get(_tcp_key(peer['host'], peer['port']))
        rows.append(dict(peer, online=bool(peer['enabled'] and interface and interface.online)))
    return rows


def _connect(*, reconnect=False):
    global _peer,_backup_peers,_error,_connecting,_connect_pending
    with _lock:
        if _connecting:
            _connect_pending=bool(_connect_pending or reconnect)
            return
        _connecting=True
    try:
        if not _rns:return
        import RNS
        from family_tcp import FamilyTCPInterface
        with _lock:
            endpoints = [(peer['host'], peer['port']) for peer in _configured_tcp_peers() if peer['enabled']]
        requested = {_tcp_key(host, port) for host, port in endpoints}
        retained = {}
        for previous in _tcp_interfaces():
            endpoint = _tcp_key(previous.target_ip, previous.target_port)
            if not reconnect and endpoint in requested and not previous.detached:
                retained[endpoint] = previous
                continue
            if _rooms:_rooms.retire_interface(previous)
            if _router:
                for cache in (_router.direct_links,_router.backchannel_links):
                    for address,link in cache.copy().items():
                        if (link.attached_interface is previous or
                            (link.status==RNS.Link.PENDING and RNS.Transport.next_hop_interface(address) is previous)):
                            link.teardown()
                            # Do not hand a new send a closed link and its retry delay.
                            if cache.get(address) is link:
                                cache.pop(address, None)
            previous.detach()
            if previous in RNS.Transport.interfaces:RNS.Transport.interfaces.remove(previous)
        existing = [retained.get(_tcp_key(host, port)) for host, port in endpoints]
        _peer = existing[0] if existing else None
        _backup_peers = tuple(interface for interface in existing[1:] if interface is not None)
        _announce_available_routes()
        errors = {}

        def open_peer(index, host, port):
            global _peer, _backup_peers
            interface = None
            registered = False
            try:
                # Each peer gets its own attempt: a stalled primary must not use
                # the whole iOS background window before a healthy backup starts.
                interface = FamilyTCPInterface(RNS.Transport, {
                    'name': 'Family TCP' if index == 0 else f'Family TCP backup {index}',
                    'target_host': host, 'target_port': port, 'connect_timeout': 8,
                })
                with _lock:
                    wanted = {_tcp_key(peer['host'], peer['port'])
                              for peer in _configured_tcp_peers() if peer['enabled']}
                    if _tcp_key(host, port) not in wanted or _connect_pending is True:
                        interface.detach()
                        return
                    _rns._add_interface(interface)
                    existing[index] = interface
                    _peer = existing[0]
                    _backup_peers = tuple(item for item in existing[1:] if item is not None)
                    registered = True
                # Announcing acquires its own lock before _lock; keep that order.
                _announce_available_routes()
            except Exception as error:
                with _lock:
                    errors[index] = str(error)
                if interface is not None and not registered:
                    interface.detach()
                    if interface in RNS.Transport.interfaces:
                        RNS.Transport.interfaces.remove(interface)

        attempts = []
        for index, (host, port) in enumerate(endpoints):
            if existing[index] is None:
                attempt = threading.Thread(target=open_peer, args=(index, host, port), daemon=True)
                attempts.append(attempt)
                attempt.start()
        for attempt in attempts:
            attempt.join()
        _error = errors[min(errors)] if errors and not _tcp_interfaces() else ''
    except Exception as e:_error=str(e)
    finally:
        with _lock:
            _connecting=False
            pending=_connect_pending
            _connect_pending=None
        if pending is not None:
            threading.Thread(target=_connect,kwargs={"reconnect":pending},daemon=True).start()

def _online():
    return bool(_online_tcp() or (_radio and _radio.snapshot()['online']))

def _contact(peer):
    return next((c for c in _state['contacts'] if c.get('addresses',{}).get('lxmf','').lower()==peer),None)

DEFAULT_DELIVERY_LIMIT = 10_000_000
MAX_DELIVERY_LIMIT = 1_000_000_000
# Outbound attachments cross the native app bridge as base64.
OUTBOUND_ATTACHMENT_LIMIT = 9_950_000
INLINE_IMAGES = {'png', 'jpeg', 'jpg', 'webp', 'gif', 'bmp', 'avif'}
MAX_ATTACHMENTS = 32


def _incoming_limit():
    return _state.get('incoming_delivery_limit', DEFAULT_DELIVERY_LIMIT)


def _attachment_name(value):
    value = str(value).replace('\\', '/').rsplit('/', 1)[-1]
    value = ''.join(char for char in value if char.isprintable()).strip('. ')
    return value[:120] or 'attachment'


def _attachments(row):
    return row.get('attachments') or ([row['attachment']] if row.get('attachment') else [])


def _attachment_file(mid, index, row):
    key = f'{mid}-{index}' if row.get('attachments') else mid
    return _root / 'attachments' / (key + '.bin')


def _save_attachments(mid, items):
    folder = _root / 'attachments'
    folder.mkdir(exist_ok=True, mode=0o700)
    active = {_attachment_file(row['id'], i, row) for row in _state['messages']
              for i in range(len(_attachments(row)))}
    used = 0
    for path in folder.glob('*.bin'):
        if path in active:
            used += path.stat().st_size
        else:
            path.unlink(missing_ok=True)
    if used + sum(len(data) for _, data, _ in items) > max(64_000_000, _incoming_limit()):
        raise ValueError('Attachment storage is full')
    saved = []
    paths = []
    try:
        for index, (name, data, image) in enumerate(items):
            path = folder / f'{mid}-{index}.bin'
            with path.open('xb') as stream:
                paths.append(path)
                stream.write(data)
            saved.append({'name': _attachment_name(name), 'size': len(data), 'image': image})
    except OSError:
        for path in paths:
            path.unlink(missing_ok=True)
        raise
    return saved


def attachment_path(contact_id, mid, index=0, image_only=False):
    if not isinstance(mid, str) or not re.fullmatch('[0-9a-f]{32}', mid):
        raise ValueError('Invalid attachment')
    with _lock:
        contact = next((c for c in _state['contacts'] if c['id'] == contact_id), None)
        row = next((m for m in _conversation_messages(contact) if m['id'] == mid), None) if contact else None
        items = _attachments(row) if row else []
        if type(index) is not int or not 0 <= index < len(items):
            raise ValueError('Attachment is unavailable')
        image = items[index].get('image')
        if image_only and image not in INLINE_IMAGES:
            raise ValueError('Photo preview is unavailable')
        path = str(_attachment_file(mid, index, row))
        return [path, 'image/' + ('jpeg' if image == 'jpg' else image)] if image_only else path


def read_attachment(contact_id, mid, index=0):
    return Path(attachment_path(contact_id, mid, index)).read_bytes()


def _received_attachments(fields):
    import LXMF
    items = []
    image = fields.get(LXMF.FIELD_IMAGE)
    if isinstance(image, (list, tuple)) and len(image) >= 2:
        kind, data = image[:2]
        if isinstance(kind, bytes):
            kind = kind.decode('ascii', errors='ignore')
        if isinstance(kind, str) and re.fullmatch('[a-zA-Z0-9.+-]{1,32}', kind) and isinstance(data, bytes) and data:
            items.append(('photo.' + kind.lower(), data, kind.lower()))
    files = fields.get(LXMF.FIELD_FILE_ATTACHMENTS)
    if isinstance(files, (list, tuple)):
        for file in files[:MAX_ATTACHMENTS-len(items)]:
            if isinstance(file, (list, tuple)) and len(file) >= 2:
                name, data = file[:2]
                if isinstance(name, bytes):
                    name = name.decode('utf-8', errors='replace')
                if isinstance(name, str) and isinstance(data, bytes) and data:
                    items.append((name, data, None))
    return items


def _decode_outbound_attachments(raw):
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_ATTACHMENTS:
        raise ValueError('Choose up to 32 files or photos')
    items = []
    remaining = OUTBOUND_ATTACHMENT_LIMIT
    for item in raw:
        encoded = item.get('data') if isinstance(item, dict) else None
        if not isinstance(encoded, str) or len(encoded) > 4 * ((remaining + 2) // 3):
            raise ValueError('Attachments exceed the 9.95 MB send limit')
        try:
            data = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError):
            raise ValueError('Could not read the attachment') from None
        if not data or len(data) > remaining:
            raise ValueError('Attachments exceed the 9.95 MB send limit or contain an empty file')
        image = item.get('image')
        if image is not None and (not isinstance(image, str) or not re.fullmatch('[a-z0-9.+-]{1,32}', image)):
            raise ValueError('Invalid photo format')
        if image and any(existing[2] for existing in items):
            raise ValueError('Send each photo in its own Reticulum message')
        items.append((item.get('name', 'attachment'), data, image))
        remaining -= len(data)
    return items


def _notify_native_inbox():
    if not _tcp_only:return
    try:
        import _family_native_events
        _family_native_events.inbox_changed()
    except ImportError:
        pass  # Desktop fixtures and Android have no native iOS event module.
    except Exception:
        pass  # A UI notification failure cannot undo an accepted private message.


def _receive(message):
    peer=message.source_hash.hex()
    with _lock:
        contact=_contact(peer)
        if not contact:return
        approved_key=contact.get('identityPublicKey')
    if _tcp_only and approved_key and not message.signature_validated:
        import RNS,LXMF
        # The saved guardian-approved key is available even if the path cache was lost.
        RNS.Identity.remember(None,message.source_hash,bytes.fromhex(approved_key))
        message=LXMF.LXMessage.unpack_from_bytes(message.packed, original_method=message.method)
        if not message.signature_validated:return
    if not message.signature_validated:
        import LXMF
        if getattr(message,'unverified_reason',None)!=LXMF.LXMessage.SOURCE_UNKNOWN:return
        key=message.hash.hex()
        with _lock:
            if key in _pending_inbound or len(_pending_inbound)>=16:return False
            _pending_inbound.add(key)
        def resolve():
            try:
                import RNS
                RNS.Transport.request_path(message.source_hash)
                deadline=time.time()+45
                while time.time()<deadline:
                    with _lock:
                        if not _contact(peer):return
                    if RNS.Identity.recall(message.source_hash):
                        verified=LXMF.LXMessage.unpack_from_bytes(message.packed)
                        if verified.signature_validated:_receive(verified)
                        return
                    time.sleep(.3)
            finally:
                with _lock:_pending_inbound.discard(key)
        threading.Thread(target=resolve,daemon=True).start()
        return False
    with _lock:
        contact=_contact(peer)
        if not contact:return
        import LXMF
        fields=getattr(message,'fields',{}) or {}
        if _locations and LXMF.FIELD_TELEMETRY in fields:
            _locations.receive(peer,fields[LXMF.FIELD_TELEMETRY])
        text=message.content_as_string()
        items=_received_attachments(fields)
        has_attachment=any(field in fields for field in (LXMF.FIELD_FILE_ATTACHMENTS,LXMF.FIELD_IMAGE))
        if not text.strip() and not has_attachment:return
        if any(m.get('hash')==message.hash.hex() for m in _state['messages']):return
        learned_key = message.source.identity.get_public_key().hex() if _tcp_only and not contact.get('identityPublicKey') else None
        mid=uuid.uuid4().hex
        row={'id':mid,'hash':message.hash.hex(),'peer':peer,'text':text[:4096],'status':'Received · signature verified','incoming':True,'timestamp':time.time()}
        if items and sum(len(data) for _,data,_ in items)<=_incoming_limit():
            try:
                row['attachments']=_save_attachments(mid,items)
            except (OSError, ValueError):
                row['attachmentError']='Attachment could not be saved'
        elif has_attachment:
            row['attachmentError']='Attachment is too large or unsupported'
        previous_messages=_state['messages']
        _state['messages']=(previous_messages+[row])[-500:]
        if learned_key:contact['identityPublicKey']=learned_key
        try:
            _save()
        except OSError:
            _state['messages']=previous_messages
            if learned_key:contact.pop('identityPublicKey',None)
            for index in range(len(_attachments(row))):
                _attachment_file(mid,index,row).unlink(missing_ok=True)
            raise
    _notify_native_inbox()

def _update(mid,status):
    with _lock:
        row=next((m for m in _state['messages'] if m['id']==mid),None)
        if row and row.get('service','reticulum')=='reticulum' and not row['status'].startswith('Delivered'):
            row['status']=status
            if status=='Delivered':row['deliveredAt']=time.time()
            _save()

def _usable_path(address):
    import RNS
    interface=RNS.Transport.next_hop_interface(address)
    usable=bool(interface and interface in RNS.Transport.interfaces and interface.online and not getattr(interface,'detached',False))
    if not usable and RNS.Transport.has_path(address):RNS.Transport.expire_path(address)
    return usable

def _await_identity(address,permitted,timeout=60):
    """Bounded, coalesced discovery survives a lost first radio request."""
    import RNS
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if not permitted():return None
        identity=RNS.Identity.recall(address)
        if _usable_path(address) and identity:return identity
        now=time.monotonic()
        with _path_request_lock:
            request=now-_path_request_last.get(address,float('-inf'))>=20
            if request:_path_request_last[address]=now
        if request:RNS.Transport.request_path(address)
        time.sleep(.3)
    return None

def _remember_client(destination_hash,app_data):
    import LXMF
    address=destination_hash.hex()
    if _destination and destination_hash==_destination.hash:return
    try:name=LXMF.display_name_from_app_data(app_data) or 'Unnamed messaging client'
    except Exception:name='Unnamed messaging client'
    with _lock:
        _announces[address]={'name':str(name)[:64],'service':'lxmf','address':address,'seen':time.time()}
        if len(_announces)>200:_announces.pop(min(_announces,key=lambda key:_announces[key]['seen']))

def _find_client(address,token):
    global _client_lookup
    import RNS
    destination=bytes.fromhex(address)
    def permitted():
        with _lock:return _sessions.get(token,0)>time.time()
    message='No client answered. Check the address and ask them to announce their Reticulum messaging identity.'
    client=None
    try:
        identity=_await_identity(destination,permitted,timeout=25)
        if identity and RNS.Destination.hash_from_name_and_identity('lxmf.delivery',identity)==destination:
            with _lock:
                if permitted():
                    _remember_client(destination,RNS.Identity.recall_app_data(destination))
                    client=dict(_announces[address])
                    message='Messaging client found. Review the address before approving it.'
        elif identity:
            message='This address belongs to a different Reticulum service.'
    except Exception:
        message='The Reticulum lookup failed. Check your connection and try again.'
    finally:
        with _lock:
            allowed=permitted()
            _client_lookup={'pending':False,'message':message if allowed else ''}
            if client and allowed:_client_lookup['client']=client

def _delivery_method(address):
    import RNS,LXMF
    interface=RNS.Transport.next_hop_interface(address)
    return LXMF.LXMessage.OPPORTUNISTIC if _radio and interface is _radio.interface else LXMF.LXMessage.DIRECT

def _dispatch_message(mid,service,peer,text,on_failure=None):
    if service=='reticulum':
        threading.Thread(target=_send,args=(mid,peer,text,on_failure),daemon=True).start()
    else:
        _meshcore.send(mid,peer,text,on_failure)

def _retry_message(mid,contact_id,service,peer,alternate,alternate_peer,status):
    """Switch a single conversation row to its other approved destination."""
    with _lock:
        row=next((m for m in _state['messages'] if m['id']==mid),None)
        contact=next((c for c in _state['contacts'] if c['id']==contact_id),None)
        if not row or not contact or row.get('service')!=service or row.get('peer')!=peer:
            return False
        if row['status'].startswith(('Delivered','Cancelled')):return False
        addresses=contact['addresses']
        current_key,alternate_key=('lxmf','meshcore') if service=='reticulum' else ('meshcore','lxmf')
        if addresses.get(current_key,'').lower()!=peer or addresses.get(alternate_key,'').lower()!=alternate_peer:
            return False
        if not any(route['service']==alternate for route in _message_routes(contact,row['text'])):
            return False
        text=row['text']
        row['fallbackFrom']={key:row[key] for key in ('service','peer','owner')}
        row['fallbackFrom']['status']=status
        row.update(service=alternate,peer=alternate_peer,
                   owner=(_state.get('meshcore') or {}).get('publicKey','') if alternate=='meshcore' else '',
                   status='Trying MeshCore' if alternate=='meshcore' else 'Trying Reticulum')
        row.pop('hash',None)
        _outbound.pop(mid,None)
        _save()
    _dispatch_message(mid,alternate,alternate_peer,text)
    return True

def _send(mid,peer,text,on_failure=None):
    send_started=False
    message=None
    def release(m):
        with _lock:
            if _outbound.get(mid) is m:
                _outbound.pop(mid, None)
    def fail(status):
        if send_started:status='Not confirmed · Reticulum'
        if on_failure is None or not on_failure(status):
            _update(mid,status)
    try:
        import RNS,LXMF,mailbox_push
        if not _online():raise ValueError('No Reticulum connection is online')
        def permitted():
            with _lock:return _contact(peer) is not None
        route=mailbox_push.route_for(_root,peer)
        mailbox=_state.get('mailbox')
        if route and mailbox and route.relay!=mailbox:route=None
        identity=RNS.Identity.recall(bytes.fromhex(peer)) if route else None
        if identity is None:identity=_await_identity(bytes.fromhex(peer),permitted)
        if identity is None:
            if not permitted():raise ValueError('Contact approval was removed')
            raise ValueError('No path to contact after 60 seconds')
        dest=RNS.Destination(identity,RNS.Destination.OUT,RNS.Destination.SINGLE,'lxmf','delivery')
        class TrackedMessage(LXMF.LXMessage):
            def send(self):
                nonlocal send_started
                send_started=True
                return super().send()
        # On an RNode, short messages can avoid a multi-packet link handshake.
        with _lock:
            contact=_contact(peer)
            row=next((m for m in _state['messages'] if m['id']==mid),None)
            if not contact or row is None:return
            attachments=_attachments(row)
            fields={}
            files=[]
            for index, attachment in enumerate(attachments):
                data=read_attachment(contact['id'],mid,index)
                if attachment.get('image'):
                    fields[LXMF.FIELD_IMAGE]=[attachment['image'],data]
                else:
                    files.append([attachment['name'],data])
            if files:
                fields[LXMF.FIELD_FILE_ATTACHMENTS]=files
        method=LXMF.LXMessage.DIRECT if attachments else _delivery_method(bytes.fromhex(peer))
        if route:method=LXMF.LXMessage.PROPAGATED
        message=TrackedMessage(dest,_destination,text,fields=fields,desired_method=method,include_ticket=True)
        def delivered(m):
            release(m)
            if m.method==LXMF.LXMessage.PROPAGATED and m.state==LXMF.LXMessage.SENT:
                _update(mid,'Sent · stored on mailbox')
                if route and permitted():mailbox_push.queue_accepted_hint(_root,m,route)
            else:
                _update(mid,'Delivered')
        def failed(m):
            release(m)
            if m.state!=LXMF.LXMessage.CANCELLED:
                fail('Failed · Reticulum could not send')
        message.register_delivery_callback(delivered)
        message.register_failed_callback(failed)
        # Recheck approval immediately before handing the packet to LXMF.
        with _mailbox_lock, _lock:
            if route:
                mailbox=_state.get('mailbox')
                if mailbox and route.relay!=mailbox:raise ValueError('Offline mailbox changed')
                relay=bytes.fromhex(route.relay)
                if (_router.get_outbound_propagation_node()!=relay
                        and any(pending.method==pending.PROPAGATED for pending in _outbound.values())):
                    raise ValueError('Another offline mailbox send is still in progress')
                _router.set_outbound_propagation_node(relay)
            if not _contact(peer):raise ValueError('Contact approval was removed')
            row=next((m for m in _state['messages'] if m['id']==mid),None)
            if row is None or row['status'].startswith(('Delivered','Cancelled')):return
            _outbound[mid]=message
            row['status']='Sending'
            _router.handle_outbound(message)
            if row['service']=='reticulum':
                row['hash']=message.hash.hex() if message.hash else None
                _save()
    except Exception as e:
        # The router can report failure synchronously before raising.
        if message is not None:
            release(message)
        if message is None or message.state not in (LXMF.LXMessage.FAILED,LXMF.LXMessage.REJECTED,LXMF.LXMessage.CANCELLED):
            fail('Failed · '+str(e))

def _message_routes(contact,text=None):
    from family_routes import choices
    return choices(contact,_state['messages'],{
        'reticulum':_online(),
        'meshcore':bool(_meshcore and _meshcore.connected),
    },owner=(_state.get('meshcore') or {}).get('publicKey',''),text=text)

def _room_transport_versions():
    versions={}
    for interface in _tcp_interfaces():
        versions[id(interface)]=(bool(interface.online),getattr(interface,'family_connection_epoch',0))
    radio=getattr(_radio,'interface',None) if _radio else None
    if radio:versions[id(radio)]=(bool(radio.online),getattr(getattr(radio,'ble',None),'connected_time',None))
    return versions

def _announce_available_routes():
    """Advertise each enabled service at startup, on route changes, and hourly."""
    if _destination is None:return
    import RNS
    with _announce_lock:
        versions=_room_transport_versions();radio=getattr(_radio,'interface',None)
        with _lock:
            peer_enabled=bool(_state['peer'].get('enabled'))
            radio_enabled=bool((_state.get('rnode') or {}).get('enabled'))
            voice=_voice.phone if _voice and _state.get('voiceEnabled') and not _voice_deferred else None
        candidates=(_tcp_interfaces() if peer_enabled else ())+(radio if radio_enabled and _radio and _radio.snapshot()['online'] else None,)
        interfaces=[interface for interface in candidates if interface is not None and interface.online and not getattr(interface,'detached',False) and interface in RNS.Transport.interfaces and id(interface) in versions]
        services=[('text',_destination)]
        if voice:services.append(('voice',voice))
        else:_last_announce_primary.pop('voice',None)
        live={(service,id(interface)) for service,_ in services for interface in interfaces}
        for key in (_announced_sessions.keys()|_announce_failures.keys())-live:
            _announced_sessions.pop(key,None);_announce_failures.pop(key,None)
        if not interfaces:
            _last_announce_primary.clear()
            return
        primary=id(interfaces[0])
        now=time.monotonic()
        for service,endpoint in services:
            for interface in interfaces:
                route=id(interface)
                key=(service,route)
                name=_state.get('device_name',DEFAULT_DEVICE_NAME)
                version=(versions[route],endpoint,name)
                primary_session=(route,version)
                preferred=route==primary and _last_announce_primary.get(service)!=primary_session
                previous=_announced_sessions.get(key)
                if previous and previous[0]==version and now-previous[1]<ANNOUNCE_INTERVAL and not preferred:continue
                if now-_announce_failures.get(key,float('-inf'))<10:continue
                try:
                    with _lock:
                        if service=='voice' and (_voice_deferred or not _state.get('voiceEnabled') or _voice.phone is not endpoint):continue
                        endpoint.announce(attached_interface=interface)
                    _announced_sessions[key]=(version,now);_announce_failures.pop(key,None)
                    if route==primary:_last_announce_primary[service]=primary_session
                except Exception:_announce_failures[key]=now

def _conversation_messages(contact):
    """Project approved direct rows while the caller holds the state lock."""
    peer=contact['addresses'].get('lxmf','').lower()
    mesh_peer=contact['addresses'].get('meshcore','').lower()
    owner=(_state.get('meshcore') or {}).get('publicKey','')
    return [dict(m,pending=False) for m in _state['messages'] if (m.get('service','reticulum')=='reticulum' and m['peer']==peer) or (m.get('service')=='meshcore' and m['peer']==mesh_peer and m.get('owner')==owner)]


def _mailbox_snapshot():
    address=_state.get('mailbox','')
    if not address:return {'address':'','status':'disabled'}
    if not _router:return {'address':address,'status':'waiting'}
    phase=_router.propagation_transfer_state
    if phase==_router.PR_COMPLETE:status='complete'
    elif _router.PR_IDLE<phase<_router.PR_COMPLETE:status='syncing'
    elif phase>_router.PR_COMPLETE:status='failed'
    else:status='waiting'
    return {'address':address,'status':status}

def _configure_mailbox(payload):
    _authorized(payload)
    address=payload.get('address','')
    if not isinstance(address,str) or (address and not re.fullmatch('[0-9a-fA-F]{32}',address)):
        raise ValueError('Enter a 32-character LXMF propagation node address.')
    address=address.lower()
    with _mailbox_lock:
        if address==_state.get('mailbox',''):return
        if _router:_router.cancel_propagation_node_requests()
        with _lock:
            previous=_state.get('mailbox','')
            _state['mailbox']=address
            try:_save()
            except OSError:
                _state['mailbox']=previous
                raise
            # A queued message must never move to a newly selected mailbox.
            for mid,message in list(_outbound.items()):
                if message.method==message.PROPAGATED:
                    _router.cancel_outbound(message.message_id)
                    _update(mid,'Not confirmed · Offline mailbox changed')

def _tcp_session():
    with _lock:
        interface = _online_tcp()
        return f'{id(interface)}:{interface.family_connection_epoch}' if interface else None

def _sync_mailbox():
    global _mailbox_tcp_session
    with _mailbox_lock:
        address=_state.get('mailbox','')
        session=_tcp_session()
        if not address or not _router or not _destination or session is None:return _mailbox_snapshot()
        if session!=_mailbox_tcp_session:
            _router.cancel_propagation_node_requests()
            _mailbox_tcp_session=session
        phase=_router.propagation_transfer_state
        if _router.PR_IDLE<phase<_router.PR_COMPLETE:return _mailbox_snapshot()
        _router.set_outbound_propagation_node(bytes.fromhex(address))
        _router.request_messages_from_propagation_node(_destination.identity,max_messages=50)
        return _mailbox_snapshot()

def _snapshot():
    import RNS
    _announce_available_routes()
    room_data={'rooms':[],'roomRuntime':{},'rrcHubs':[],'roomDiscovery':[],'roomError':_room_error}
    if _rooms:
        try:
            _rooms.transport(_online(),_room_transport_versions());room_data.update(_rooms.snapshot())
        except Exception as exc:room_data['roomError']=str(exc)
    with _lock:
        for mid,message in list(_outbound.items()):
            if message.state==4 and message.method!=message.PROPAGATED:_update(mid,'Sent · awaiting delivery proof')
        result={'messagingEnabled':bool(_state['peer'].get('enabled') or (_state.get('rnode') or {}).get('enabled') or (_state.get('meshcore') or {}).get('enabled')),'setupComplete':bool(_state.get('setup_complete')),'ready':_destination is not None,'online':_online(),'connecting':_connecting,'error':_error,'address':_destination.hash.hex() if _destination else '', 'peer':dict(_state['peer']),'contacts':_state['contacts'],'announces':sorted(_announces.values(),key=lambda a:a['seen'],reverse=True),'messages':{}}
        for c in _state['contacts']:
            result['messages'][str(c['id'])]=_conversation_messages(c)
        from family_radios import public
        result['rnode']=public(_state.get('rnode'))
        result['rnodeRuntime']=_radio.snapshot() if _radio else {'online':False,'connecting':False,'error':''}
        result['messageRoutes']={str(c['id']):_message_routes(c) for c in _state['contacts']}
        result['tcpOnline']=bool(_online_tcp())
        result['tcpConnections'] = _tcp_connection_status(_configured_tcp_peers())
        if _tcp_only:
            result['locationBackgroundEnabled']=_state.get('ios_location_background') is True
            result['mailbox']=_mailbox_snapshot()
            result['tcpSession']=_tcp_session()
        result['voice']=_voice.snapshot() if _voice else {'enabled':bool(_state.get('voiceEnabled',False)),'ready':False,'call_state':'idle'}
        if _tcp_only:
            result['voiceSupported']=_ios_voice
            result['voiceKeepAwake']=bool(_state.get('voiceKeepAwake',False))
        result['meshcore']=_meshcore.snapshot() if _meshcore else {}
        if _meshcore:result['announces']+=result['meshcore']['clientAnnounces']
        result['activeMap']=_state.get('active_map','pnw')
        result['mapPacks']=_maps.snapshot() if _maps else []
        result['location']=_locations.snapshot() if _locations else {}
        if _meshcore:result['location']['meshcoreStatus']=_meshcore.location_status
        result['preferences']=dict(_state.get('preferences',{}))
        result['incomingDeliveryLimit']=_incoming_limit()
        result['deviceName']=_state.get('device_name',DEFAULT_DEVICE_NAME)
        result['clientLookup']=dict(_client_lookup)
        if _meshcore and _meshcore.rooms:
            mc_rooms=_meshcore.rooms.snapshot();room_data['rooms']+=mc_rooms['rooms'];room_data['roomRuntime'].update(mc_rooms['roomRuntime'])
        if _room_names:room_data=_room_names.decorate(room_data)
        result.update(room_data)
        result['roomsEnabled']=_rooms_enabled
        return result

def background(lock_guardian=True):
    if lock_guardian:_sessions.clear()
    if _rooms:_rooms.close_view()
    if _meshcore and _meshcore.rooms:_meshcore.rooms.close_view()

def request(raw):
    global _client_lookup,_ios_voice_foreground,_ios_voice_presence_epoch,_ios_network_context_epoch
    action=None
    try:
        if len(raw)>14_000_000:raise ValueError('Request is too large')
        data=json.loads(raw);action=data.get('action');p=data.get('payload',{})
        if _tcp_only and action not in TCP_ONLY_ACTIONS:
            raise ValueError('This build supports Reticulum TCP messaging only.')
        if action=='setup':
            with _lock:
                if _state.get('setup_complete'):raise ValueError('Guardian setup is already complete')
                password=p.get('password');confirmation=p.get('confirmation');enabled=p.get('reticulumEnabled')
                if not isinstance(password,str) or not 8<=len(password)<=128:raise ValueError('Use a password of 8–128 characters.')
                if password!=confirmation:raise ValueError('The passwords do not match.')
                if type(enabled) is not bool:raise ValueError('Choose whether to enable Reticulum TCP.')
                _state['password_salt']=secrets.token_hex(16);_state['password_hash']=_password(password);_state['password_changed']=True;_state['setup_complete']=True;_set_tcp_peers([dict(peer, enabled=enabled) for peer in _configured_tcp_peers()]);_save()
            threading.Thread(target=_start,daemon=True).start()
            return json.dumps({'ok':True,**_snapshot()})
        if action=='radio_batteries':
            if _meshcore and _state.get('setup_complete'):
                _meshcore.request_battery()
            return json.dumps({'ok': True})
        if action=='ios_network_context':
            if not _tcp_only:raise ValueError('This network context is only available on iOS')
            context=p.get('context');generation=p.get('generation')
            if (not isinstance(context,str) or not re.fullmatch(r'ios:(?:wifi|cellular|wired|other|unknown)(?::[0-9a-f]{12})?',context)
                or type(generation) is not int or generation<0):raise ValueError('Invalid iOS network context')
            with _lock:
                if generation>_ios_network_context_epoch:
                    _ios_network_context_epoch=generation;set_network_context(context)
            return json.dumps({'ok':True})
        if action=='ios_location_background':
            if not _tcp_only:raise ValueError('This setting is only available on iOS')
            with _lock:
                _authorized(p)
                if type(p.get('enabled')) is not bool:raise ValueError('Choose whether to continue location sharing while locked')
                existed='ios_location_background' in _state
                previous=_state.get('ios_location_background')
                _state['ios_location_background']=p['enabled']
                try:_save()
                except Exception:
                    if existed:_state['ios_location_background']=previous
                    else:_state.pop('ios_location_background',None)
                    raise
                if not p['enabled'] and _locations:_locations.suspend_samples()
            return json.dumps({'ok':True,**_snapshot()})
        if action=='call_routes':
            return json.dumps({'ok':True,'callRoutes':json.loads(call_routes(json.dumps(p.get('sip',{}))))})
        if action=='runtime_diagnostics':
            _authorized(p)
            import sys,traceback
            # Frame locations only: never capture locals, source lines or keys.
            threads=[]
            for frame in list(sys._current_frames().values())[:128]:
                threads.append([{'file':Path(item.filename).name,'function':item.name,'line':item.lineno} for item in traceback.extract_stack(frame,limit=12)])
            hubs=[]
            if _rooms:
                for hub in list(_rooms.manager.hubs):
                    timer=getattr(hub,'_reconnect_timer',None)
                    hubs.append({'hubHash':hub.hub_hash.hex(),'status':hub.status,'autoReconnect':hub.auto_reconnect,'manualDisconnect':hub._manual_disconnect,'connectEpoch':getattr(hub,'_connect_epoch',0),'reconnectAttempts':hub._reconnect_attempts,'reconnectScheduled':bool(timer and timer.is_alive())})
            return json.dumps({'ok':True,'threads':threads,'hubs':hubs})
        if action=='tcp_network_changed':
            if not _tcp_only:raise ValueError('iOS network status is only available in the TCP build')
            with _lock:reconnect=bool(_rns and _state['peer'].get('enabled'))
            if reconnect:threading.Thread(target=_connect,kwargs={"reconnect":True},daemon=True).start()
            return json.dumps({'ok':True})
        if action in ('call_alert_route_get','call_alert_route_set'):
            from family_call_alerts import bound_contact,route_for,set_route
            with _lock:
                _authorized(p)
                contact_id=p.get('contactId')
                bound_contact(_state,contact_id)
                if action=='call_alert_route_set':
                    previous=_state.get('callAlertRoutes')
                    existed='callAlertRoutes' in _state
                    try:
                        set_route(_state,contact_id,p.get('route'))
                        _save()
                    except Exception:
                        if existed:_state['callAlertRoutes']=previous
                        else:_state.pop('callAlertRoutes',None)
                        raise
                route=route_for(_state,contact_id)
                return json.dumps({'ok':True,'callAlertRoute':{'provider':route.provider,'audience':route.audience} if route else None})
        if action in ('mailbox_route_get','mailbox_route_set'):
            import mailbox_push
            _authorized(p)
            with _lock:
                contact=next((c for c in _state['contacts'] if c['id']==p.get('contactId')),None)
                address=(contact or {}).get('addresses',{}).get('lxmf','').lower()
                if not address:raise ValueError('Choose an approved Reticulum messaging contact.')
                routes=mailbox_push.read_routes(_root)
                if action=='mailbox_route_set':
                    value=p.get('route')
                    if value is None:
                        routes.pop(address,None)
                    else:
                        route=mailbox_push.parse_route(value)
                        if route is None:raise ValueError('Enter an HTTPS provider, audience, and 32-character relay address.')
                        mailbox=_state.get('mailbox')
                        if mailbox and route.relay!=mailbox:
                            raise ValueError('The route must use the same relay as your offline mailbox.')
                        routes[address]={'provider':route.provider,'audience':route.audience,'relay':route.relay}
                    path=_root/'mailbox-push-routes.json'
                    pending=path.with_suffix('.tmp')
                    pending.write_text(json.dumps(routes))
                    os.chmod(pending,0o600)
                    pending.replace(path)
                route=mailbox_push.parse_route(routes.get(address))
                return json.dumps({'ok':True,'mailboxRoute':vars(route) if route else None})
        if action in ['mailbox_config','mailbox_sync']:
            if not _tcp_only:raise ValueError('Mailbox sync is only available in the TCP build')
            if action=='mailbox_sync':return json.dumps({'ok':True,'mailbox':_sync_mailbox()})
            _configure_mailbox(p)
            return json.dumps({'ok':True,**_snapshot()})
        if action=='unlock':
            if not _state.get('setup_complete'):raise ValueError('Finish guardian setup first.')
            now=time.time();_auth_failures[:]=[t for t in _auth_failures if now-t<60]
            if len(_auth_failures)>=5:raise ValueError('Too many attempts. Wait a minute.')
            if not hmac.compare_digest(_password(str(p.get('password',''))),_state['password_hash']):
                _auth_failures.append(now);raise ValueError('Incorrect guardian password')
            _auth_failures.clear()
            token=secrets.token_urlsafe(32);_sessions[token]=time.time()+900;return json.dumps({'ok':True,'token':token})
        if action=='lock':_sessions.pop(p.get('token',''),None);return json.dumps({'ok':True})
        if isinstance(action,str) and action.startswith('room_'):
            if not _rooms_enabled:raise ValueError('Rooms are unavailable in this edition')
            if action in ['room_save','room_remove','room_discover','room_name']:_authorized(p)
            if action=='room_name':
                _room_names.set(p.get('roomId'),p.get('participantId'),p.get('name'))
            elif action=='room_close':
                if _rooms:_rooms.close_view()
                if _meshcore and _meshcore.rooms:_meshcore.rooms.close_view()
            elif action=='room_discover':
                if p.get('service')=='meshcore':
                    if not _meshcore:raise ValueError('MeshCore is starting')
                    _meshcore.refresh_contacts()
                else:
                    if not _rooms:raise ValueError(_room_error or 'Room service is starting')
                    _rooms.discover(p.get('hubHash'))
            else:
                old=next((r for r in _state.get('rooms',[]) if r['id']==(p.get('room',{}).get('id') if action=='room_save' else p.get('roomId'))),None)
                service=p.get('room',{}).get('service','reticulum') if action=='room_save' else old.get('service','reticulum') if old else 'reticulum'
                if service not in ['reticulum','meshcore']:raise ValueError('Unsupported room service')
                if old and old.get('service','reticulum')!=service:raise ValueError('Remove this approval before changing room service')
                adapter=_meshcore.rooms if service=='meshcore' and _meshcore else _rooms if service=='reticulum' else None
                if not adapter:raise ValueError('Room service is starting')
                if action=='room_save':adapter.save_room(p)
                elif action=='room_remove':adapter.remove(p.get('roomId'))
                elif action=='room_open':
                    if service=='meshcore' and _rooms:_rooms.close_view()
                    elif service=='reticulum' and _meshcore:_meshcore.rooms.close_view()
                    adapter.open(p.get('roomId'))
                elif action=='room_post':
                    expected=p.get('expectedRoom')
                    if expected is not None:
                        current={'service':service,'key':old.get('key'),'channel':old.get('channel','')} if old else None
                        if not isinstance(expected,dict) or expected!=current:raise ValueError('Room settings changed; review the approved room before sending')
                    adapter.post(p.get('roomId'),p.get('text'))
                elif action=='room_retry':
                    if service!='reticulum':raise ValueError('Only Relay Chat messages support this retry')
                    adapter.retry(p.get('roomId'),p.get('seq'))
                else:raise ValueError('Unsupported room action')
        elif action=='ios_bluetooth':
            _authorized(p)
            if not _tcp_only:raise ValueError('iOS Bluetooth is only available on iOS')
            from family_ios_bluetooth import request as bluetooth_request
            operation=p.get('operation')
            if operation not in ('scan','devices'):raise ValueError('Unsupported Bluetooth operation')
            return json.dumps({'ok':True,'bluetooth':bluetooth_request(operation)})
        elif action in ['meshcore_config','meshcore_scan','meshcore_contacts','meshcore_advert']:
            _authorized(p)
            if not _meshcore:raise ValueError('MeshCore is starting')
            if action=='meshcore_config':_meshcore.configure(p.get('config'))
            elif action=='meshcore_scan':
                if not _rooms_enabled and not _tcp_only:raise ValueError('Use the system Bluetooth radio picker')
                _meshcore.scan()
            elif action=='meshcore_advert':
                if _tcp_only:_meshcore.advertise(p.get('flood'),lambda:_authorized(p))
                else:_meshcore.send_advert(p.get('flood'))
            else:_meshcore.refresh_contacts()
        elif action=='authorize_permissions':
            if _state.get('setup_complete'):_authorized(p)
            return json.dumps({'ok':True})
        elif _tcp_only and action in ['map_import_prepare','map_import','map_select','map_tile']:
            if not _maps:raise ValueError('Map service is starting')
            if action=='map_tile':
                with _lock:
                    if p.get('mapId')!=_state.get('active_map') or not _state['location_policy']['mapEnabled']:
                        raise ValueError('This map is not active')
                tile=(_maps.best_tile if p.get('bestAvailable') is True else _maps.tile)(p.get('mapId'),p.get('z'),p.get('x'),p.get('y'))
                return json.dumps({'ok':True,'tile':base64.b64encode(tile['bytes']).decode('ascii') if tile else None})
            _authorized(p)
            if action=='map_import_prepare':
                return json.dumps({'ok':True,'mapImportPath':str(_maps.root/('import-'+uuid.uuid4().hex+'.tmp'))})
            if action=='map_import':
                _maps.install(p.get('path'),p.get('name'))
            elif p.get('mapId')=='apple':
                with _lock:_state['active_map']='apple';_save()
            else:
                _maps.select(p.get('mapId'))
        elif action=='authorize_map_import':
            _authorized(p)
            return json.dumps({'ok':True})
        elif action=='map_remove':
            _authorized(p)
            if not _maps:raise ValueError('Map service is starting')
            _maps.remove(p.get('mapId'))
        elif _tcp_only and action in ['location_sample','location_suspend']:
            if action=='location_sample':
                _locations.record(p.get('fix'))
            else:
                _locations.suspend_samples()
            return json.dumps({'ok':True})
        elif action in ['location_policy','location_start','location_stop','authorize_location']:
            if not _locations:raise ValueError('Location service is starting')
            guardian=False
            try:_authorized(p);guardian=True
            except ValueError:pass
            if action=='location_policy':
                _authorized(p);_locations.configure(p)
            elif action=='authorize_location':
                if not _locations.permissions(guardian):raise ValueError('Location sharing is managed by your guardian')
            elif action=='location_start':_locations.start(str(p.get('duration','15')),guardian)
            elif action=='location_stop':
                if not _locations.permissions(guardian):raise ValueError('Location sharing is managed by your guardian')
                _locations.stop()
        elif action in ['authorize_update_config','authorize_apk_share']:
            _authorized(p)
            return json.dumps({'ok': True})
        elif action in ['authorize_camera','authorize_boot_config']:
            _authorized(p)
        elif action=='contact_card':
            from family_cards import export_contact
            with _lock:
                _authorized(p)
                identity = _destination.identity if _destination else None
                meshcore = _state.get('meshcore') or {}
                card = export_contact(
                    _state['device_name'], identity, _state.get('voiceEnabled', False),
                    (meshcore.get('publicKey') or '') if meshcore.get('enabled') else '',
                )
            return json.dumps({'ok': True, 'contactCardText': card})
        elif action=='qr_parse':
            _authorized(p)
            from family_cards import parse
            target=p.get('target','contact') if _rooms_enabled else 'contact'
            card=parse(p.get('text'),target)
            return json.dumps({'ok':True,'roomCard' if _tcp_only and target=='room' else 'card':card})
        elif action=='device_name':
            name=p.get('name')
            with _announce_lock,_lock:
                _authorized(p)
                if not isinstance(name,str) or not 1<=len(name.strip())<=32 or not name.strip().isprintable():
                    raise ValueError('Enter a device name of 1–32 printable characters.')
                name=name.strip()
                previous=_state['device_name']
                if name!=previous:
                    _state['device_name']=name
                    try:_save()
                    except OSError:
                        _state['device_name']=previous
                        raise
                    if _destination is not None:_destination.display_name=name
        elif action=='preferences':
            _authorized(p)
            values=p.get('values',{})
            if not isinstance(values,dict) or any(k not in ['announceEnabled','searchEnabled','roomAnnounceEnabled'] or not isinstance(v,bool) for k,v in values.items()):raise ValueError('Invalid discovery preferences')
            with _lock:_state['preferences'].update(values);_save()
        elif action=='discover_client':
            _authorized(p)
            address=p.get('address','')
            if not isinstance(address,str) or not re.fullmatch('[0-9a-fA-F]{32}',address):
                raise ValueError('Enter a 32-character LXMF address.')
            address=address.lower()
            if not _online():raise ValueError('Connect Reticulum before looking up a client.')
            if _destination and address==_destination.hash.hex():raise ValueError('This is Family’s own address.')
            with _lock:
                if _client_lookup.get('pending'):raise ValueError('A client lookup is already running.')
                _client_lookup={'pending':True,'message':'Looking for this messaging client…'}
            threading.Thread(target=_find_client,args=(address,p['token']),daemon=True).start()
            return json.dumps({'ok':True})
        elif action=='discover':
            _authorized(p)
            if not _rns:raise ValueError('Reticulum is still starting')
            import RNS
            for c in _state['contacts']:
                address=c.get('addresses',{}).get('lxmf','')
                if address:RNS.Transport.request_path(bytes.fromhex(address))
        elif action=='password':
            _authorized(p);value=p.get('password','')
            if not isinstance(value,str) or not 8<=len(value)<=128:raise ValueError('Use a password of 8–128 characters.')
            with _lock:
                _state['password_salt']=secrets.token_hex(16);_state['password_hash']=_password(value);_state['password_changed']=True;_save()
            keep=p['token'];_sessions.clear();_sessions[keep]=time.time()+900
        elif action=='contacts':
            _authorized(p);contacts=p.get('contacts');seen=set();voice_seen=set();ids=set()
            if not isinstance(contacts,list) or len(contacts)>100:raise ValueError('Invalid contact list')
            for c in contacts:
                if not isinstance(c.get('id'),int) or c['id'] in ids:raise ValueError('Invalid contact ID')
                ids.add(c['id'])
                address=c.get('addresses',{}).get('lxmf','').lower()
                if address and (not re.fullmatch('[a-f0-9]{32}',address) or address in seen):raise ValueError('Invalid or duplicate LXMF address')
                if address:seen.add(address)
                voice_address=c.get('addresses',{}).get('lxst','').lower()
                if voice_address and (not re.fullmatch('[a-f0-9]{32}',voice_address) or voice_address in voice_seen):raise ValueError('Invalid or duplicate Reticulum voice address')
                if voice_address:voice_seen.add(voice_address)
                mesh_address=c.get('addresses',{}).get('meshcore','')
                if mesh_address and (not re.fullmatch('[a-f0-9]{64}',mesh_address) or mesh_address in seen):raise ValueError('Invalid or duplicate full MeshCore public key')
                if mesh_address:seen.add(mesh_address)
                if c.get('identityPublicKey'):
                    from family_cards import validate_public_key
                    validate_public_key(address,c['identityPublicKey'])
                if not isinstance(c.get('name'),str) or not c['name'].strip() or len(c['name'])>32:raise ValueError('Invalid contact name')
            with _lock:
                if _tcp_only:
                    known_keys={c['addresses'].get('lxmf','').lower():c['identityPublicKey']
                                for c in _state['contacts'] if c.get('identityPublicKey')}
                    for contact in contacts:
                        address=contact['addresses'].get('lxmf','').lower()
                        if address in known_keys and not contact.get('identityPublicKey'):
                            contact['identityPublicKey']=known_keys[address]
                _state['contacts']=contacts
                from family_call_alerts import reconcile_routes
                reconcile_routes(_state)
                if _locations:_locations.reconcile()
                if _voice:_voice.reconcile()
                import RNS
                for contact in contacts:
                    if contact.get('identityPublicKey'):RNS.Identity.remember(None,bytes.fromhex(contact['addresses']['lxmf']),bytes.fromhex(contact['identityPublicKey']))
                for mid,message in list(_outbound.items()):
                    row=next((m for m in _state['messages'] if m['id']==mid),None)
                    if row and not _contact(row['peer']) and message.state not in [8,253,254,255]:
                        if _router:_router.cancel_outbound(message.message_id)
                        row['status']='Cancelled · contact approval removed'
                _save()
        elif action=='authorize_radio_picker':
            _authorized(p)
            return json.dumps({'ok':True})
        elif action in ['bluetooth_scan','bluetooth_devices','bluetooth_pair']:
            _authorized(p)
            if action=='bluetooth_scan' and not _rooms_enabled:raise ValueError('Use the system Bluetooth radio picker')
            from family_radios import bluetooth
            address=p.get('address','')
            if action=='bluetooth_pair' and not re.fullmatch(r'(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}',address):raise ValueError('Invalid Bluetooth address')
            value=bluetooth({'bluetooth_scan':'scan','bluetooth_devices':'devices','bluetooth_pair':'pair'}[action],address)
            return json.dumps({'ok':True,'devices':value} if isinstance(value,list) else {'ok':True,'pairing':value})
        elif action=='usb_devices':
            _authorized(p)
            from family_radios import usb_devices
            return json.dumps({'ok':True,'devices':usb_devices()})
        elif action=='rnode':
            _authorized(p)
            from family_radios import validate
            config=validate(p.get('config')) if p.get('config') is not None else None
            if _tcp_only and config and config['transport'] not in ('tcp','ble'):raise ValueError('Choose Bluetooth LE or Wi-Fi RNode for iOS')
            with _lock:_state['rnode']=config;_save()
            if _radio:_radio.configure(config)
        elif action=='incoming_delivery_limit':
            _authorized(p)
            limit=p.get('bytes')
            if type(limit) is not int or not 1_000<=limit<=MAX_DELIVERY_LIMIT:
                raise ValueError('Choose a limit from 1 KB to 1 GB')
            with _lock:
                _state['incoming_delivery_limit']=limit
                _save()
                if _router:_router.delivery_per_transfer_limit=limit/1000
        elif _tcp_only and action=='attachment_read':
            path=attachment_path(p.get('contactId'),p.get('messageId'),p.get('index'))
            return json.dumps({'ok':True,'attachmentPath':path})
        elif action=='peer':
            _authorized(p)
            host = str(p.get('host', '')).strip()
            port = p.get('port')
            enabled = p.get('enabled')
            if (not re.fullmatch('[A-Za-z0-9.-]{1,253}', host)
                    or not host.strip('.') or '..' in host
                    or type(port) is not int or not 1 <= port <= 65535):
                raise ValueError('Invalid TCP host or port')
            if type(enabled) is not bool:
                raise ValueError('Choose whether to enable this TCP peer')
            with _lock:
                previous_peers = _configured_tcp_peers()
                peers = list(previous_peers)
                peer_id = p.get('id')
                index = next((i for i, peer in enumerate(peers) if peer['id'] == peer_id), None)
                if peer_id is not None and index is None:
                    raise ValueError('This TCP peer no longer exists')
                if any(i != index and _tcp_key(peer['host'], peer['port']) == _tcp_key(host, port)
                       for i, peer in enumerate(peers)):
                    raise ValueError('This TCP host and port are already saved')
                row = {'id': peer_id if peer_id is not None else secrets.token_hex(8),
                       'host': host, 'port': port, 'enabled': enabled}
                if index is None:
                    peers.append(row)
                else:
                    peers[index] = row
                _set_tcp_peers(peers)
                try:
                    _save()
                except OSError:
                    _set_tcp_peers(previous_peers)
                    raise
            threading.Thread(target=_connect,daemon=True).start()
        elif action=='voice_keep_awake' and _ios_voice:
            _authorized(p)
            enabled=p.get('enabled')
            if type(enabled) is not bool:raise ValueError('Choose whether to keep the screen awake')
            with _lock:
                _state['voiceKeepAwake']=enabled
                _save()
        elif action=='voice_presence' and _ios_voice:
            if type(p.get('foreground')) is not bool:raise ValueError('Invalid voice availability')
            preserve = p.get('preserveCallId')
            if preserve is not None and (not isinstance(preserve, str) or not re.fullmatch('[a-f0-9]{32}', preserve)):
                raise ValueError('Invalid preserved voice call')
            epoch = p.get('generation')
            if epoch is not None and (type(epoch) is not int or epoch < 0):
                raise ValueError('Invalid voice availability generation')
            with _lock:
                if epoch is not None:
                    if epoch <= _ios_voice_presence_epoch:return json.dumps({'ok':True})
                    _ios_voice_presence_epoch = epoch
                resumed=p['foreground'] and not _ios_voice_foreground
                _ios_voice_foreground=p['foreground']
                if not _ios_voice_foreground and _voice and _voice.phase!='idle':
                    current_id = _voice.call_id
                    authenticated_wake=bool(getattr(_voice,'background_wake',False) and _voice.phase in ('incoming','connected'))
                    if not authenticated_wake and (preserve != current_id or _voice.phase not in ('finding', 'calling', 'incoming', 'connected')):
                        _voice.hangup(current_id)
            if resumed and _voice and _voice.phone:
                with _announce_lock:
                    primary=_last_announce_primary.get('voice')
                    if primary:
                        last=_announced_sessions.get(('voice',primary[0]))
                        if last and time.monotonic()-last[1]>=60:
                            _last_announce_primary.pop('voice',None)
                _announce_available_routes()
            return json.dumps({'ok':True})
        elif action=='voice_resolve':
            _authorized(p)
            import RNS
            contact=next((c for c in _state['contacts'] if c['id']==p.get('contactId')),None)
            if not contact or not contact.get('addresses',{}).get('lxmf'):raise ValueError('Select an approved LXMF contact')
            identity=RNS.Identity.recall(bytes.fromhex(contact['addresses']['lxmf']))
            if not identity:raise ValueError('Receive a signed message or discover this contact first')
            return json.dumps({'ok':True,'address':RNS.Destination.hash_from_name_and_identity('lxst.telephony',identity).hex()})
        elif action in ['voice_config','voice_call','voice_answer','voice_hangup','voice_mute']:
            if not _voice:raise ValueError('Reticulum is still starting')
            if action=='voice_config':_authorized(p);_voice.configure(p.get('enabled'))
            elif action=='voice_call':_voice.call(p.get('contactId'),automatic=p.get('automatic') is True)
            elif action=='voice_answer':_voice.answer(p.get('callId'))
            elif action=='voice_hangup':_voice.hangup(p.get('callId'))
            elif action=='voice_mute':
                if type(p.get('muted')) is not bool:raise ValueError('Invalid mute setting')
                with _lock:
                    if p.get('callId') is not None and (p['callId'] != _voice.call_id or _voice.phase == 'idle'):
                        raise ValueError('The call has changed')
                    _voice.set_muted(p['muted'])
        elif action=='conversation_read':
            with _lock:
                contact=next((c for c in _state['contacts'] if c['id']==p.get('contactId')),None)
                if contact is None:raise ValueError('Contact is not approved')
                # Never enter room/status locks while holding the state lock.
                # Background room snapshots acquire those locks in reverse order.
                visible=_conversation_messages(contact)
                requested=p.get('messageIds',[])
                if not isinstance(requested,list) or len(requested)>500:raise ValueError('Invalid message selection')
                allowed={m['id'] for m in visible if m.get('incoming') and m['id'] in requested}
                for row in _state['messages']:
                    if row['id'] in allowed:row['read']=True
                _save()
        elif action=='send':
            with _lock:
                c=next((c for c in _state['contacts'] if c['id']==p.get('contactId')),None)
                if not c:raise ValueError('Contact is not approved')
                method=p.get('method','auto')
                automatic=method=='auto'
                attachment=p.get('attachments')
                if attachment is None and p.get('attachment') is not None:
                    attachment=[p['attachment']]
                if method not in ['auto','reticulum','meshcore']:raise ValueError('Unsupported message method')
                reticulum=bool(c['addresses'].get('lxmf') and _online())
                meshcore=bool(c['addresses'].get('meshcore') and _meshcore and _meshcore.connected)
                if attachment is not None:
                    if method=='meshcore' or not reticulum:raise ValueError('Files and photos require a Reticulum connection to this contact')
                    method='reticulum'
                elif automatic:
                    options=_message_routes(c,str(p.get('text','')).strip())
                    method=options[0]['service'] if options else 'auto'
                if method=='reticulum' and not reticulum:raise ValueError('Reticulum is not connected or not approved for this contact')
                if method=='meshcore' and not meshcore:raise ValueError('MeshCore is not connected or not approved for this contact')
                if method=='auto':raise ValueError('Messaging is not connected for this contact')
                text=str(p.get('text','')).strip()
                if (not text and attachment is None) or len(text)>4096:raise ValueError('Message must contain 1–4096 characters or an attachment')
                if method=='meshcore' and len(text.encode())>160:raise ValueError('MeshCore messages support at most 160 UTF-8 bytes')
                mid=uuid.uuid4().hex;peer=c['addresses']['lxmf' if method=='reticulum' else 'meshcore'].lower()
                owner=(_state.get('meshcore') or {}).get('publicKey','') if method=='meshcore' else ''
                _state['messages']=_state['messages'][-499:]
                row={'id':mid,'peer':peer,'owner':owner,'service':method,'text':text,'incoming':False,'status':'Finding path' if method=='reticulum' else 'Sending to MeshCore companion','timestamp':time.time()}
                if attachment is not None:
                    row['attachments']=_save_attachments(mid,_decode_outbound_attachments(attachment))
                _state['messages'].append(row);_save()
                alternate,alternate_key=('meshcore','meshcore') if method=='reticulum' else ('reticulum','lxmf')
                alternate_peer=c['addresses'].get(alternate_key,'').lower()
                on_failure=None
                if automatic and attachment is None and alternate_peer and (alternate!='meshcore' or len(text.encode())<=160):
                    def on_failure(status):
                        return _retry_message(mid,c['id'],method,peer,alternate,alternate_peer,status)
            _dispatch_message(mid,method,peer,text,on_failure)
        elif action not in ['status','contacts','peer','password','discover']:raise ValueError('Unsupported action')
        return json.dumps({'ok':True,**_snapshot()})
    except Exception as e:
        reply={'ok':False,'error':str(e)}
        if action=='room_post' and _rooms_enabled and isinstance(e,getattr(_rooms,'reconnecting_error_type',())):
            reply['retryable']='reticulum-room-reconnect'
        return json.dumps(reply)

# Native audio bridge only: these are never exposed as Javascript request actions.
def voice_state():return json.dumps(_voice.snapshot() if _voice else {'enabled':bool((_state or {}).get('voiceEnabled',False)),'ready':False,'call_state':'idle'})
def voice_push(call_id,data,native_processing=False):
    if _voice:_voice.push(call_id,data,native_processing=native_processing)
def voice_pull(call_id):return _voice.pull(call_id) if _voice else b''
def voice_audio_error(detail):
    if _voice:_voice.error=str(detail)[:160];_voice.hangup()

# Called by the native host with its own SIP snapshot, never from request payloads.
def _voice_route_context(address):
    import RNS
    interface=RNS.Transport.next_hop_interface(bytes.fromhex(address))
    radio=getattr(_radio,'interface',None)
    if (radio is not None and interface is radio) or (not _online_tcp() and radio and radio.online):
        c=_state.get('rnode') or {}
        return 'radio:'+':'.join(str(c.get(k,'')) for k in ['endpoint','frequency','bandwidth','sf','cr'])
    tcp = interface if interface in _tcp_interfaces() else _online_tcp()
    p=_state['peer']
    return 'tcp:'+(tcp.target_ip if tcp else p['host'])+':'+str(tcp.target_port if tcp else p['port'])+':'+_network_context

def call_routes(sip_json):
    from family_call_quality import rank
    sip=json.loads(sip_json);results={}
    with _lock:
        contacts=list(_state['contacts']);history=list(_state.get('callQuality',[]))
    for contact in contacts:
        address=contact.get('addresses',{}).get('lxst','')
        context=_voice_route_context(address) if address else ''
        radio=context.startswith('radio:')
        reticulum={'available':bool(_voice and _voice.snapshot()['ready'] and _state.get('voiceEnabled') and _online()),'automatic':not radio,'context':context,'reason':'Radio link is too slow for this voice profile'}
        account=next((a for a in sip.get('accounts',[]) if a.get('id')==sip.get('selected')), {})
        sip_context=sip.get('quality_context','unknown')
        sr={'available':bool(sip.get('enabled') and sip.get('registered')),'context':sip_context}
        results[str(contact['id'])]=rank(contact,sr,reticulum,history+sip.get('route_quality',[]))
    return json.dumps(results)

def approved_call_target(contact_id,method):
    with _lock:
        contact=next((c for c in _state['contacts'] if c['id']==contact_id),None)
        if not contact or method not in ['sip','reticulum']:raise ValueError('Call contact is not approved')
        address=contact.get('addresses',{}).get('sip' if method=='sip' else 'lxst','')
        if not address:raise ValueError('Call method is not approved')
        return address

def set_voice_deferred(deferred):
    global _voice_deferred
    previous=_voice_deferred;_voice_deferred=bool(deferred)
    if previous and not _voice_deferred and _voice and _state.get('voiceEnabled'):
        threading.Thread(target=_voice._ensure,daemon=True).start()

def set_network_context(context):
    global _network_context,_tcp_network_context
    context=str(context)[:128]
    with _lock:
        _network_context=context
        if not context.partition(':')[0].isdigit() or context==_tcp_network_context:return
        reconnect=bool(_tcp_network_context and _state and _state['peer'].get('enabled') and _rns)
        _tcp_network_context=context
    if reconnect:threading.Thread(target=_connect,kwargs={"reconnect":True},daemon=True).start()
