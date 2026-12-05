# SPDX-License-Identifier: 0BSD
import importlib.util
import json
from pathlib import Path

import pytest


spec = importlib.util.spec_from_file_location('interface_report', Path(__file__).parents[1] / 'ios/NextRuntimeProbe/collect-interface-report.py')
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def entry():
    return {'phase': 'stalled', 'generation': 2, 'evaluationFailed': False,
            'evaluationPending': False, 'snapshot': {'ready': 'complete',
            **{key: 3 for key in report.COUNTS}, **{key: False for key in report.FLAGS},
            'resources': 0, 'errors': ['TypeError']}}


def test_only_structural_data_is_exported(tmp_path):
    source, output = tmp_path / 'native.json', tmp_path / 'collected.json'
    source.write_text(json.dumps([entry()]))
    report.collect(source, output)
    assert json.loads(output.read_text()) == [entry()]


@pytest.mark.parametrize('kind', ['body', 'url', 'address', 'error-message', 'too-large', 'symlink', 'wrong-type'])
def test_private_or_unbounded_data_is_rejected_before_publication(tmp_path, kind):
    source, output = tmp_path / 'native.json', tmp_path / 'collected.json'
    value = entry()
    if kind in {'body', 'url', 'address'}:
        value['snapshot'][kind] = 'synthetic private value'
    elif kind == 'error-message':
        value['snapshot']['errors'] = ['synthetic private exception message']
    elif kind == 'wrong-type':
        value['snapshot']['resources'] = True
    source.write_text(json.dumps([value]) if kind != 'too-large' else 'x' * 32769)
    if kind == 'symlink':
        target = tmp_path / 'target.json'
        source.rename(target)
        source.symlink_to(target)
    with pytest.raises((ValueError, OSError)):
        report.collect(source, output)
    assert not output.exists()


@pytest.mark.parametrize('recorded_at', [0, 1796495351.5, 4102444800])
def test_native_record_time_is_exported_without_private_fields(tmp_path, recorded_at):
    source, output = tmp_path / 'native.json', tmp_path / 'collected.json'
    value = {**entry(), 'recordedAt': recorded_at}
    source.write_text(json.dumps([value]))
    report.collect(source, output)
    assert json.loads(output.read_text()) == [value]


@pytest.mark.parametrize('recorded_at', [True, False, None, '1796495351', -1,
    4102444801, float('nan'), float('inf'), -float('inf'), {}, []])
def test_invalid_native_record_time_is_rejected_before_publication(tmp_path, recorded_at):
    source, output = tmp_path / 'native.json', tmp_path / 'collected.json'
    value = {**entry(), 'recordedAt': recorded_at}
    source.write_text(json.dumps([value]))
    with pytest.raises(ValueError):
        report.collect(source, output)
    assert not output.exists()
