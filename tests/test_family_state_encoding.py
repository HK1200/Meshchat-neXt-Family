"""Saved UTF-8 settings must load even with Python UTF-8 mode disabled."""
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def test_state_names_round_trip_independently_of_the_process_locale(tmp_path):
    expected = 'Família 家族 🌲'
    state = dict(contacts=[], messages=[], peer=dict(host='127.0.0.1', port=4242, enabled=False),
                 tcpPeers=[], setup_complete=False, device_name=expected,
                 password_salt='00'*16, password_hash='test-only', preferences={})
    (tmp_path/'state.json').write_text(json.dumps(state, ensure_ascii=False), encoding='utf-8')
    script = r'''
import json, locale, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
assert sys.flags.utf8_mode == 0
assert locale.getencoding().lower() in ('ascii', 'ansi_x3.4-1968')
expected = json.loads((Path(sys.argv[2])/'state.json').read_text(encoding='utf-8'))['device_name']
import family_backend as backend
backend.initialize(sys.argv[2], tcp_only=True)
assert backend._state['device_name'] == expected
backend._save()
saved = json.loads((Path(sys.argv[2])/'state.json').read_text(encoding='utf-8'))
assert saved['device_name'] == expected
assert saved['contacts'] == [] and saved['messages'] == []
print(json.dumps({'ok': True, 'utf8_mode': sys.flags.utf8_mode, 'name': saved['device_name']}))
'''
    env = dict(os.environ, LC_ALL='C', PYTHONCOERCECLOCALE='0', PYTHONUTF8='0')
    result = subprocess.run([sys.executable, '-X', 'utf8=0', '-c', script,
                             str(ROOT/'app/src/main/python'), str(tmp_path)],
                            env=env, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {'ok': True, 'utf8_mode': 0, 'name': expected}
