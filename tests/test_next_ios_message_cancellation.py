"""Cancel the actual signed offline queue without deleting its conversation."""
from contextlib import ExitStack
import json
from pathlib import Path
import sqlite3
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'ios/NextRuntimeProbe'),str(ROOT/'app/src/main/python')]
import RNS
from family_cards import export_contact
from test_next_ios_tcp_integration import api,backend,run_server,start,wait


def test_cancel_queued_signed_message_survives_real_backend_restart(tmp_path):
    app=tmp_path/'app';app.mkdir();settings=app/'peers.json';settings.write_text(json.dumps({'peers':[]}))
    remote=RNS.Identity();address=RNS.Destination.hash_from_name_and_identity('lxmf.delivery',remote).hex()
    ready=app/'backend.url'
    with ExitStack() as lifetime:
        process,_=start(lifetime,run_server,app,ready,settings);wait(ready.exists);base=backend(ready)
        token=api(base,'auth/csrf')[1]['csrf_token']
        assert api(base,'preview/contact-import/save',body={'code':export_contact('Offline fixture',remote),'name':'Offline fixture'},token=token)[0]==200
        code,response=api(base,'lxmf-messages/send',body={'lxmf_message':{'destination_hash':address,'content':'Cancel this offline signed message','fields':{}}},token=token)
        assert code==200;queued=response['lxmf_message'];assert queued['state']=='sending'
        before=api(base,'telephone/contacts')[1]['contacts']
        code,response=api(base,'lxmf-messages/'+queued['hash']+'/cancel',body={},token=token)
        assert code==200,response
        assert response['lxmf_message']['state']=='cancelled'
        own=ready.with_suffix('.address').read_text()
        with sqlite3.connect(app/('messages-'+own+'.sqlite3')) as db:
            assert db.execute('SELECT COUNT(*) FROM next_pending_messages').fetchone()[0]==0
        assert api(base,'telephone/contacts')[1]['contacts']==before
        process.terminate();process.join(8);assert not process.is_alive();ready.unlink()
        start(lifetime,run_server,app,ready,settings);wait(ready.exists);base=backend(ready)
        rows=api(base,'lxmf-messages/conversation/'+address)[1]['lxmf_messages']
        assert len(rows)==1 and rows[0]['hash']==queued['hash'] and rows[0]['state']=='cancelled'
        assert rows[0]['content']==queued['content']
        assert api(base,'telephone/contacts')[1]['contacts']==before


def controlled_callback_server(folder, ready, settings, pipe):
    """Exercise real HTTP/SQLite with explicitly delayed SDK callbacks; no RF."""
    import asyncio
    import threading
    import loopback_probe
    original = loopback_probe.MessagingProbe
    records = {}
    attempts = folder / 'attempts.jsonl'

    def factory(*args, **kwargs):
        probe = original(*args, **kwargs)
        compose = probe.compose
        callbacks = {}

        def controlled_compose(*args, **kwargs):
            if (folder / 'pause-compose').exists():
                import time
                (folder / 'compose-entered').touch()
                deadline = time.monotonic() + 15
                while not (folder / 'release-compose').exists():
                    if time.monotonic() >= deadline:
                        raise TimeoutError('Fixture composition was not released')
                    time.sleep(.01)
            message = compose(*args, **kwargs)
            registers = (message.register_delivery_callback, message.register_failed_callback)
            item = {'message': message}
            for name, register in zip(('delivered', 'failed'), registers):
                def capture(callback, name=name, register=register):
                    item[name] = callback
                    register(callback)
                setattr(message, 'register_' + ('delivery' if name == 'delivered' else 'failed') + '_callback', capture)
            callbacks[id(message)] = item
            return message

        def hold(message):
            records[message.hash.hex()] = callbacks[id(message)]
            with attempts.open('a') as stream:
                stream.write(message.hash.hex() + '\n')
        probe.compose = controlled_compose
        probe.send = hold
        probe.router.handle_outbound = hold
        return probe

    async def run():
        loop = asyncio.get_running_loop()
        def commands():
            while True:
                try:
                    command = pipe.recv()
                except (EOFError, OSError):
                    return
                item = records[command['hash']]
                if command['action'] == 'failed':
                    import LXMF
                    item['message'].state = LXMF.LXMessage.FAILED
                item[command['action']](item['message'])
                # Let the app-loop callbacks and their scheduled tasks finish.
                asyncio.run_coroutine_threadsafe(asyncio.sleep(.1), loop).result(5)
                pipe.send('processed')
        threading.Thread(target=commands, daemon=True).start()
        frontend = folder / 'frontend'; frontend.mkdir()
        (frontend / 'index.html').write_text('<html>Private cancellation fixture</html>')
        await loopback_probe.serve(ready, frontend, settings, device=True)
    loopback_probe.MessagingProbe = factory
    asyncio.run(run())


def test_late_callbacks_cannot_relabel_cancelled_send_or_retry_it_via_mailbox(tmp_path):
    app = tmp_path / 'app'; app.mkdir()
    settings = app / 'peers.json'; settings.write_text(json.dumps({'peers': []}))
    remote = RNS.Identity(); address = RNS.Destination.hash_from_name_and_identity('lxmf.delivery', remote).hex()
    ready = app / 'backend.url'
    with ExitStack() as lifetime:
        _, pipe = start(lifetime, controlled_callback_server, app, ready, settings)
        wait(ready.exists); base = backend(ready); token = api(base, 'auth/csrf')[1]['csrf_token']
        assert api(base, 'preview/contact-import/save', body={'code': export_contact('Offline', remote), 'name': 'Offline'}, token=token)[0] == 200
        assert api(base, 'preview/mailbox', body={'address': 'ab' * 16, 'send_fallback': True}, token=token)[0] == 200
        code, response = api(base, 'lxmf-messages/send', body={'lxmf_message': {'destination_hash': address, 'content': 'Stop before callback', 'fields': {}}}, token=token)
        assert code == 200; key = response['lxmf_message']['hash']; path = 'lxmf-messages/' + key + '/cancel'
        assert api(base, path, body={})[0] == 403
        assert api(base, path, body={}, token='incorrect')[0] == 403
        assert api(base, 'lxmf-messages/invalid/cancel', body={}, token=token)[0] == 400
        assert api(base, 'lxmf-messages/' + 'ef' * 32 + '/cancel', body={}, token=token)[0] == 404
        assert api(base, 'lxmf-messages/' + key.upper() + '/cancel', body={}, token=token)[1]['lxmf_message']['state'] == 'cancelled'
        for action in ('failed', 'delivered', 'failed'):
            pipe.send({'action': action, 'hash': key})
            assert pipe.poll(6) and pipe.recv() == 'processed'
            rows = api(base, 'lxmf-messages/conversation/' + address)[1]['lxmf_messages']
            assert len(rows) == 1 and rows[0]['state'] == 'cancelled'
            assert (app / 'attempts.jsonl').read_text().splitlines() == [key]
        assert api(base, path, body={}, token=token)[1]['lxmf_message']['state'] == 'cancelled'
        assert api(base, 'preview/mailbox')[1]['send_fallback'] is True


def test_cancel_preserves_history_attachments_and_rejects_late_journal_reinsertion(tmp_path):
    import runpy
    from loopback_probe import ConversationHistory
    sample = runpy.run_path(str(ROOT / 'ios/test-next-durable-outbox.py'))['sample']
    message, probe, row, policy = sample('Keep the private text', {5: [['keep.bin', b'exact attachment']]})
    row['source_hash'] = probe.source.hash.hex()
    row['fields'] = {'file_attachments': [{'file_name': 'keep.bin', 'file_bytes': 'ZXhhY3QgYXR0YWNobWVudA=='}]}
    history = ConversationHistory(tmp_path / 'messages.sqlite3')
    try:
        original = history.save(row['destination_hash'], row, pending=(message.packed, policy))
        cancelled = history.cancel_message(row['hash'])
        assert cancelled == {**original, 'state': 'cancelled'}
        assert history.db.execute('SELECT COUNT(*) FROM next_pending_messages').fetchone()[0] == 0
        for state in ('sending', 'failed', 'delivered', 'sent'):
            assert history.save(row['destination_hash'], {**row, 'state': state}) == cancelled
        assert history.save(row['destination_hash'], row, pending=(message.packed, policy)) == cancelled
        assert history.db.execute('SELECT COUNT(*) FROM next_pending_messages').fetchone()[0] == 0
    finally:
        history.close()


def test_failed_cancellation_commit_preserves_original_queue(tmp_path):
    import runpy
    import pytest
    from loopback_probe import ConversationHistory
    sample = runpy.run_path(str(ROOT / 'ios/test-next-durable-outbox.py'))['sample']
    message, _, row, policy = sample()
    history = ConversationHistory(tmp_path / 'messages.sqlite3')
    try:
        original = history.save(row['destination_hash'], row, pending=(message.packed, policy))
        history.db.execute("CREATE TRIGGER deny_cancel BEFORE UPDATE ON messages WHEN NEW.state='cancelled' BEGIN SELECT RAISE(ABORT,'fixture storage error'); END")
        with pytest.raises(sqlite3.IntegrityError):
            history.cancel_message(row['hash'])
        assert history.message_record(row['hash']) == original
        assert history.db.execute('SELECT packet FROM next_pending_messages').fetchone()[0] == message.packed
    finally:
        history.close()


def test_finished_sends_are_unchanged_and_incoming_messages_cannot_be_cancelled(tmp_path):
    import pytest
    from loopback_probe import ConversationHistory
    history = ConversationHistory(tmp_path / 'messages.sqlite3')
    try:
        for index, state in enumerate(('delivered', 'sent', 'received'), 1):
            row = {'hash': f'{index:064x}', 'source_hash': 'cd' * 16,
                   'destination_hash': 'ab' * 16, 'content': state,
                   'is_outbound': state != 'received', 'state': state}
            saved = history.save('ab' * 16, row)
            if state == 'received':
                with pytest.raises(ValueError, match='outgoing'):
                    history.cancel_message(row['hash'])
            else:
                assert history.cancel_message(row['hash']) == saved
            assert history.message_record(row['hash']) == saved
        with pytest.raises(KeyError):
            history.cancel_message('ff' * 32)
        assert history.db.execute('SELECT COUNT(*) FROM messages').fetchone()[0] == 3
    finally:
        history.close()


def test_resend_atomically_replaces_the_cancelled_bubble_and_preserves_attachments(tmp_path):
    app = tmp_path / 'app'; app.mkdir()
    settings = app / 'peers.json'; settings.write_text(json.dumps({'peers': []}))
    remote = RNS.Identity(); address = RNS.Destination.hash_from_name_and_identity('lxmf.delivery', remote).hex()
    ready = app / 'backend.url'
    with ExitStack() as lifetime:
        start(lifetime, run_server, app, ready, settings); wait(ready.exists)
        base = backend(ready); token = api(base, 'auth/csrf')[1]['csrf_token']
        assert api(base, 'preview/contact-import/save', body={'code': export_contact('Offline', remote), 'name': 'Offline'}, token=token)[0] == 200
        draft = {'destination_hash': address, 'content': 'Keep this exact cancelled draft',
                 'fields': {'file_attachments': [{'file_name': 'private.txt', 'file_bytes': 'cHJpdmF0ZQ=='}]}}
        code, sent = api(base, 'lxmf-messages/send', body={'lxmf_message': draft}, token=token)
        assert code == 200; key = sent['lxmf_message']['hash']
        assert api(base, 'lxmf-messages/' + key + '/cancel', body={}, token=token)[0] == 200
        path = 'lxmf-messages/' + key + '/resend'
        assert api(base, path, body={})[0] == 403
        code, retried = api(base, path, body={}, token=token)
        assert code == 200, retried
        retry = retried['lxmf_message']; assert retry['hash'] != key and retry['state'] == 'sending'
        rows = api(base, 'lxmf-messages/conversation/' + address)[1]['lxmf_messages']
        assert len(rows) == 1 and rows[0]['hash'] == retry['hash']
        assert retry['content'] == draft['content'] and retry['destination_hash'] == address
        assert retry['fields'] == sent['lxmf_message']['fields']
        assert api(base, 'lxmf-messages/' + retry['hash'] + '/resend', body={}, token=token)[0] == 409


def test_retry_rejects_injected_options_incoming_finished_and_old_location(tmp_path):
    app = tmp_path / 'app'; app.mkdir()
    settings = app / 'peers.json'; settings.write_text(json.dumps({'peers': []}))
    remote = RNS.Identity(); address = RNS.Destination.hash_from_name_and_identity('lxmf.delivery', remote).hex()
    ready = app / 'backend.url'
    with ExitStack() as lifetime:
        start(lifetime, controlled_callback_server, app, ready, settings); wait(ready.exists)
        base = backend(ready); token = api(base, 'auth/csrf')[1]['csrf_token']
        assert api(base, 'preview/contact-import/save', body={'code': export_contact('Offline', remote), 'name': 'Offline'}, token=token)[0] == 200
        _, response = api(base, 'lxmf-messages/send', body={'lxmf_message': {'destination_hash': address, 'content': 'Original only', 'fields': {}}}, token=token)
        key = response['lxmf_message']['hash']; assert api(base, 'lxmf-messages/' + key + '/cancel', body={}, token=token)[0] == 200
        for options, status in [([], 400), ({'content': 'Injected replacement'}, 400),
                                ({'delivery_method': 'invalid'}, 400),
                                ({'delivery_method': 'x' * 1025}, 413)]:
            assert api(base, 'lxmf-messages/' + key + '/resend', body=options, token=token)[0] == status
        own = ready.with_suffix('.address').read_text()
        database = app / ('messages-' + own + '.sqlite3')
        variants = [('received', False, False, 'Incoming'), ('delivered', True, False, 'Finished'),
                    ('failed', True, True, 'Private fix'), ('failed', True, False, '!NFLOC1:geo:48,-122')]
        for index, (state, outgoing, telemetry, content) in enumerate(variants, 100):
            identifier = f'{index:064x}'
            row = {'hash': identifier, 'source_hash': own if outgoing else address,
                   'destination_hash': address if outgoing else own, 'is_outbound': outgoing,
                   'is_private_telemetry': telemetry, 'content': content, 'fields': {}}
            with sqlite3.connect(database) as db:
                db.execute('INSERT INTO messages(id,hash,peer,state,payload) VALUES(?,?,?,?,?)',
                           (index, identifier, address, state, json.dumps(row)))
            assert api(base, 'lxmf-messages/' + identifier + '/resend', body={}, token=token)[0] == 409
        with sqlite3.connect(database) as db:
            assert db.execute('SELECT COUNT(*) FROM messages').fetchone()[0] == 5
            assert db.execute('SELECT COUNT(*) FROM next_pending_messages').fetchone()[0] == 0
        assert (app / 'attempts.jsonl').read_text().splitlines() == [key]


def test_retry_preserves_a_saved_quote_even_after_quoted_message_was_deleted(tmp_path):
    app=tmp_path/'app';app.mkdir();settings=app/'peers.json';settings.write_text(json.dumps({'peers':[]}))
    remote=RNS.Identity();address=RNS.Destination.hash_from_name_and_identity('lxmf.delivery',remote).hex();ready=app/'backend.url'
    with ExitStack() as lifetime:
        start(lifetime,run_server,app,ready,settings);wait(ready.exists);base=backend(ready);token=api(base,'auth/csrf')[1]['csrf_token']
        assert api(base,'preview/contact-import/save',body={'code':export_contact('Offline',remote),'name':'Offline'},token=token)[0]==200
        _,first=api(base,'lxmf-messages/send',body={'lxmf_message':{'destination_hash':address,'content':'The original quote','fields':{}}},token=token)
        first_key=first['lxmf_message']['hash'];assert api(base,'lxmf-messages/'+first_key+'/cancel',body={},token=token)[0]==200
        _,second=api(base,'lxmf-messages/send',body={'lxmf_message':{'destination_hash':address,'content':'Quoted reply','fields':{},'reply_to_hash':first_key}},token=token)
        original=second['lxmf_message'];assert api(base,'lxmf-messages/'+original['hash']+'/cancel',body={},token=token)[0]==200
        assert api(base,'lxmf-messages/'+first_key,body={},method='DELETE',token=token)[0]==200
        code,result=api(base,'lxmf-messages/'+original['hash']+'/resend',body={},token=token)
        assert code==200,result
        assert result['lxmf_message']['reply_to_hash']==first_key
        assert result['lxmf_message']['fields']==original['fields']
        rows=api(base,'lxmf-messages/conversation/'+address)[1]['lxmf_messages']
        assert len(rows)==1 and rows[0]['hash']==result['lxmf_message']['hash']


def test_retry_replacement_failure_rolls_back_original_and_new_journal(tmp_path):
    import runpy
    import pytest
    from loopback_probe import ConversationHistory
    sample=runpy.run_path(str(ROOT/'ios/test-next-durable-outbox.py'))['sample']
    original,builder,row,policy=sample('Preserve failed draft')
    row['source_hash']=builder.source.hash.hex()
    history=ConversationHistory(tmp_path/'history.sqlite3')
    try:
        history.save(row['destination_hash'],row,pending=(original.packed,policy));saved=history.cancel_message(row['hash'])
        retry=builder._message(original.destination.identity,row['content'],{},original.desired_method);retry.pack()
        retry_row={**row,'hash':retry.hash.hex()}
        history.db.execute("CREATE TRIGGER deny_retry BEFORE INSERT ON messages WHEN NEW.hash!='"+row['hash']+"' BEGIN SELECT RAISE(ABORT,'fixture storage error'); END")
        with pytest.raises(sqlite3.IntegrityError):
            history.save(row['destination_hash'],retry_row,pending=(retry.packed,policy),replace_failed=row['hash'])
        assert history.message_record(row['hash'])==saved
        assert history.db.execute('SELECT COUNT(*) FROM next_pending_messages').fetchone()[0]==0
        assert history.db.execute('SELECT COUNT(*) FROM deleted_message_hashes').fetchone()[0]==0
    finally:history.close()


def test_newer_cancel_stops_retry_while_composition_is_pending(tmp_path):
    import threading
    app=tmp_path/'app';app.mkdir();settings=app/'peers.json';settings.write_text(json.dumps({'peers':[]}))
    remote=RNS.Identity();address=RNS.Destination.hash_from_name_and_identity('lxmf.delivery',remote).hex();ready=app/'backend.url'
    with ExitStack() as lifetime:
        start(lifetime,controlled_callback_server,app,ready,settings);wait(ready.exists);base=backend(ready);token=api(base,'auth/csrf')[1]['csrf_token']
        assert api(base,'preview/contact-import/save',body={'code':export_contact('Offline',remote),'name':'Offline'},token=token)[0]==200
        _,result=api(base,'lxmf-messages/send',body={'lxmf_message':{'destination_hash':address,'content':'Stop the newer Retry','fields':{}}},token=token)
        key=result['lxmf_message']['hash'];path='lxmf-messages/'+key+'/cancel'
        assert api(base,path,body={},token=token)[0]==200
        (app/'pause-compose').touch();reply=[]
        worker=threading.Thread(target=lambda:reply.append(api(base,'lxmf-messages/'+key+'/resend',body={},token=token)))
        worker.start()
        try:
            wait((app/'compose-entered').exists,5)
            assert api(base,path,body={},token=token)[0]==200
        finally:
            (app/'release-compose').touch();worker.join(7)
        assert not worker.is_alive() and reply[0][0]==409
        rows=api(base,'lxmf-messages/conversation/'+address)[1]['lxmf_messages']
        assert len(rows)==1 and rows[0]['hash']==key and rows[0]['state']=='cancelled'
        assert (app/'attempts.jsonl').read_text().splitlines()==[key]
