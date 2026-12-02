# SPDX-License-Identifier: 0BSD
"""Verify the actual neXt C entrypoint reads Unicode in an ASCII process locale."""
import json
from pathlib import Path
import shlex
import subprocess
import sys
import sysconfig
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
assert sys.version_info[:2] == (3, 14), 'Use the same Python minor version as the bundled runtime'
base = ROOT/'temp-tests'; base.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(prefix='next-native-bootstrap-', dir=base) as directory:
    work = Path(directory)
    shim = work/'headers/Python'; shim.mkdir(parents=True)
    (shim/'Python.h').write_text('#include <Python.h>\n')
    driver = work/'driver.c'
    driver.write_text('''#include "ProbeRuntime.h"
#include <locale.h>
int main(int argc, char **argv) {
    if (argc != 4) return 2;
    setlocale(LC_ALL, "C");
    next_probe_run(argv[1], argv[2], argv[3]);
    return 0;
}
''')
    modules = work/'modules'; modules.mkdir()
    name = 'Família 家族 🌲'
    (modules/'fixture.json').write_text(json.dumps({'name': name}, ensure_ascii=False), encoding='utf-8')
    (modules/'loopback_probe.py').write_text('''import json, sys
from pathlib import Path
def run_for_app(destination):
    value = json.loads((Path(__file__).parent/'fixture.json').read_text())
    value['utf8_mode'] = sys.flags.utf8_mode
    Path(destination).write_text(json.dumps(value))
''')
    library = Path(sysconfig.get_config_var('LIBDIR'))/sysconfig.get_config_var('LDLIBRARY')
    assert library.is_file()
    binary = work/'bootstrap'
    command = [shlex.split(sysconfig.get_config_var('CC'))[0], '-std=gnu11',
               '-Werror=implicit-function-declaration', '-I'+str(work/'headers'),
               '-I'+sysconfig.get_path('include'), '-I'+str(HERE/'App'),
               '-I'+str(HERE.parent/'LiveRuntime'), str(driver),
               str(HERE/'App/ProbeRuntime.c'), str(library),
               '-Wl,-rpath,'+str(library.parent), '-o', str(binary)]
    command += shlex.split((sysconfig.get_config_var('LIBS') or '')+' '+
                          (sysconfig.get_config_var('SYSLIBS') or ''))
    result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    destination = work/'result.json'
    result = subprocess.run([str(binary), sys.base_prefix, str(modules), str(destination)],
                            capture_output=True, text=True, timeout=20)
    assert result.returncode == 0 and destination.is_file(), result.stderr
    assert json.loads(destination.read_text()) == {'name': name, 'utf8_mode': 1}
    print(json.dumps({'ok': True, 'actual_next_C_entrypoint': True, 'ascii_process_locale': True,
                      'unicode_file_round_trip': True, 'utf8_mode': 1, 'network_used': False}))
