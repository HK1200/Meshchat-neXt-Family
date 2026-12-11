"""Keep failed native result exports without converting a failed build to success."""
from pathlib import Path
import os
import subprocess
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(('native', 'export', 'expected'), [(65, 0, 65), (0, 9, 9), (0, 0, 0)])
def test_original_native_status_and_both_result_records_are_preserved(tmp_path, native, export, expected):
    script = (ROOT/'ios/NextRuntimeProbe/test-simulators.sh').read_text()
    start = script.index('run_device_tests() {')
    end = script.index('    # A reboot alone', start)
    capture = script[start:end] + '}\n'
    driver = tmp_path/'capture.sh'
    driver.write_text('''#!/usr/bin/env bash
set -e
result_set="$CAPTURE_ROOT"
device=iPhone
simulator_arch=private
destination=private
native_test_arguments=()
xcodebuild() { return "$NATIVE_STATUS"; }
xcrun() { printf '{"diagnostic":true}\n'; return "$EXPORT_STATUS"; }
''' + capture + 'run_device_tests\n')
    env = {**os.environ, 'CAPTURE_ROOT': str(tmp_path), 'NATIVE_STATUS': str(native),
           'EXPORT_STATUS': str(export), 'NEXT_PROBE_UNIT_ONLY': 'true'}
    result = subprocess.run(['bash', str(driver)], env=env, capture_output=True, text=True, timeout=5)
    assert result.returncode == expected, result.stderr
    assert (tmp_path/'iPhone-native-summary.json').read_text().strip() == '{"diagnostic":true}'
    assert (tmp_path/'iPhone-native-tests.json').read_text().strip() == '{"diagnostic":true}'
    assert (tmp_path/'iPhone-summary.json').exists() == (expected == 0)
