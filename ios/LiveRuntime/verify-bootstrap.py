# SPDX-License-Identifier: 0BSD
"""Run the actual native bootstrap in separate, private CPython processes."""
import json
from pathlib import Path
import shlex
import subprocess
import sys
import sysconfig
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


class BootstrapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if sys.version_info < (3, 11):
            raise RuntimeError('Use Python 3.11+ for the runtime C API checks')
        base = ROOT/'temp-tests'
        base.mkdir(exist_ok=True)
        cls.folder = tempfile.TemporaryDirectory(prefix='native-bootstrap-', dir=base)
        cls.work = Path(cls.folder.name)
        driver = cls.work/'driver.c'
        driver.write_text('''#include "FamilyRuntime.h"
#include <stdio.h>
#include <stdlib.h>
#include <locale.h>
int main(int argc, char **argv) {
    if (argc != 4) return 2;
    setlocale(LC_ALL, "C");
    int first = family_runtime_start(argv[1], argv[2], argv[3]);
    int second = family_runtime_start(argv[1], argv[2], argv[3]);
    printf("first=%d\\nsecond=%d\\nerror=%s\\n", first, second, family_runtime_startup_error());
    if (first) {
        char *response = family_runtime_request("{}");
        printf("response=%s\\n", response ? response : "missing");
        free(response);
        printf("request_error=%s\\n", family_runtime_request_error());
        response = family_runtime_request("{}");
        printf("response2=%s\\nrequest_error2=%s\\n", response ? response : "missing", family_runtime_request_error());
        free(response);
    }
    return 0;
}
''')
        cls.binary = cls.work/'bootstrap'
        library = Path(sysconfig.get_config_var('LIBDIR'))/sysconfig.get_config_var('LDLIBRARY')
        if not library.is_file():
            raise RuntimeError('The host Python shared library is required for this C embedding check')
        command = [shlex.split(sysconfig.get_config_var('CC'))[0], '-std=c11',
                   '-D_POSIX_C_SOURCE=200809L', '-Werror=implicit-function-declaration',
                   '-I'+sysconfig.get_path('include'), '-I'+str(HERE), str(driver),
                   str(HERE/'FamilyRuntime.c'), str(HERE/'FamilyCallWakeGate.c'), str(library),
                   '-Wl,-rpath,'+str(library.parent), '-o', str(cls.binary)]
        command += shlex.split((sysconfig.get_config_var('LIBS') or '')+' '+
                              (sysconfig.get_config_var('SYSLIBS') or ''))
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise RuntimeError('Native bootstrap compilation failed:\n'+result.stderr)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def bootstrap(self, name, body, *, files=None):
        modules = self.work/name
        modules.mkdir()
        (modules/'family_backend.py').write_text(body)
        state = modules/'state'
        state.mkdir()
        for filename, data in (files or {}).items():
            (state/filename).write_text(data, encoding='utf-8')
        result = subprocess.run([str(self.binary), sys.base_prefix, str(modules), str(state)],
                                capture_output=True, text=True, timeout=20, check=True)
        values = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
        return values, result.stderr

    def test_ready_interpreter_is_reused_and_request_still_works(self):
        values, stderr = self.bootstrap('ready', '''import json
def initialize(path, **options): return object()
def request(value): return json.dumps({'ok': True})
def voice_push(*args): return None
def voice_pull(*args): return None
''')
        self.assertEqual(values['first'], '1')
        self.assertEqual(values['second'], '1')
        self.assertEqual(values['error'], '')
        self.assertEqual(json.loads(values['response']), {'ok': True})
        self.assertEqual(stderr, '')

    def test_failed_initialize_keeps_original_type_but_private_value_out_of_ui(self):
        values, stderr = self.bootstrap('failed', '''def initialize(path, **options):
    raise RuntimeError('private-bootstrap-value-not-for-the-visible-error')
''')
        self.assertEqual(values['first'], '0')
        self.assertEqual(values['second'], '0')
        self.assertIn('RuntimeError', values['error'])
        self.assertNotIn('private-bootstrap-value', values['error'])
        self.assertIn('RuntimeError: private-bootstrap-value', stderr)
        self.assertEqual(stderr.count('Traceback (most recent call last)'), 1)

    def test_import_failure_is_reported_without_a_second_vm(self):
        values, stderr = self.bootstrap('import', 'import no_such_private_bootstrap_fixture\n')
        self.assertEqual(values['first'], '0')
        self.assertEqual(values['second'], '0')
        self.assertIn('ModuleNotFoundError', values['error'])
        self.assertNotIn('no_such_private_bootstrap_fixture', values['error'])
        self.assertIn('no_such_private_bootstrap_fixture', stderr)
        self.assertEqual(stderr.count('Traceback (most recent call last)'), 1)

    def test_request_exception_is_distinct_and_does_not_poison_a_ready_vm(self):
        values, stderr = self.bootstrap('request-failure', """import json
calls = 0
def initialize(path, **options): return object()
def request(value):
    global calls
    calls += 1
    if calls == 1: raise ValueError('private-request-value-not-for-ui')
    return json.dumps({'recovered': True})
def voice_push(*args): return None
def voice_pull(*args): return None
""")
        self.assertEqual(values['first'], '1')
        self.assertEqual(values['second'], '1')
        self.assertEqual(values['error'], '')
        self.assertEqual(values['response'], 'missing')
        self.assertIn('Family request failed (ValueError)', values['request_error'])
        self.assertNotIn('private-request-value', values['request_error'])
        self.assertIn('ValueError: private-request-value', stderr)
        self.assertEqual(json.loads(values['response2']), {'recovered': True})
        self.assertEqual(values['request_error2'], '')

    def test_utf8_state_loads_in_the_actual_c_locale_runtime(self):
        expected = 'Família 家族 🌲'
        values, stderr = self.bootstrap('utf8-state', """import json, sys
from pathlib import Path
name = None
def initialize(path, **options):
    global name
    name = json.loads((Path(path)/'fixture.json').read_text())['name']
    return object()
def request(value): return json.dumps({'name': name, 'utf8_mode': sys.flags.utf8_mode})
def voice_push(*args): return None
def voice_pull(*args): return None
""", files={'fixture.json': json.dumps({'name': expected}, ensure_ascii=False)})
        self.assertEqual(values['first'], '1', values['error'])
        self.assertEqual(values['second'], '1')
        self.assertEqual(json.loads(values['response']), {'name': expected, 'utf8_mode': 1})
        self.assertEqual(stderr, '')

    def test_missing_request_handler_cannot_masquerade_as_ready(self):
        values, stderr = self.bootstrap('missing-handler', '''def initialize(path, **options): return object()
request = None
''')
        self.assertEqual(values['first'], '0')
        self.assertEqual(values['second'], '0')
        self.assertIn('Missing request handler', values['error'])
        self.assertNotIn('response', values)
        self.assertEqual(stderr, '')


if __name__ == '__main__':
    unittest.main()
