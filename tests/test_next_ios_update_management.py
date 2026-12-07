"""iOS update status must be explicit and cannot invoke another platform's installer."""
from contextlib import ExitStack
import hashlib
import json
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

import pytest

from test_next_ios_tcp_integration import api, backend, run_server, start, wait


def test_ios_updates_are_managed_and_package_requests_never_change_the_profile(tmp_path):
    app = tmp_path / 'app'
    app.mkdir()
    settings = app / 'settings.json'
    settings.write_text(json.dumps({'peers': [dict(id='private-disabled', host='127.0.0.1', port=45454, enabled=False)]}))
    original_settings = settings.read_bytes()
    ready = app / 'ready'
    with ExitStack() as stack:
        start(stack, run_server, app, ready, settings)
        wait(ready.exists)
        base = backend(ready)
        assert not any(row['enabled'] for row in api(base, 'preview/reticulum-connections')[1]['peers'])
        identity = app / 'reticulum/identity'
        before = hashlib.sha256(identity.read_bytes()).hexdigest()
        status, data = api(base, 'update/status')
        assert status == 200
        assert data['enabled'] is False and data['managed_by'] == 'ios'
        assert data['installation_supported'] is False
        assert api(base, 'update/pending') == (200, {'pending': None})
        with pytest.raises(HTTPError) as denied:
            urlopen(Request(urljoin(base, '/api/v1/update/status')), timeout=5)
        assert denied.value.code == 403
        token = api(base, 'auth/csrf')[1]['csrf_token']
        assert api(base, 'update/check', body={})[0] == 403
        status, data = api(base, 'update/check', body={}, token=token)
        assert status == 200 and data['enabled'] is False and data['update_available'] is False
        assert data['managed_by'] == 'ios' and not data.get('artifacts')
        for action in ('download', 'apply-file', 'discard'):
            assert api(base, 'update/' + action, body={})[0] == 403
            status, response = api(base, 'update/' + action, body={'url': 'https://example.invalid/not-an-ios-app'}, token=token)
            assert status == 409 and 'iOS' in json.loads(response)['message']
        assert hashlib.sha256(identity.read_bytes()).hexdigest() == before
        assert settings.read_bytes() == original_settings
        assert not list(app.rglob('*.apk')) and not list(app.rglob('*.ipa'))
