# SPDX-License-Identifier: 0BSD
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('store_simulators', Path(__file__).resolve().parents[1] / 'ios/select-family-simulator.py')
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)


def inventory():
    names = ['iPhone 17 Pro', 'iPhone 17 Pro Max', 'iPad Pro 13-inch (M5)', 'iPad mini (A17 Pro)']
    return {'devices': {'com.apple.CoreSimulator.SimRuntime.iOS-26-5': [
        dict(name=name, udid=f'00000000-0000-0000-0000-{index:012d}', isAvailable=True) for index, name in enumerate(names, 1)
    ]}}


def test_primary_phone_capture_uses_the_largest_accepted_class_without_replacing_compact_coverage():
    large = module.select(inventory(), 'iPhone', store=True)
    compact = module.select(inventory(), 'iPhone', store=True, phone_class='compact')
    assert large['name'] == 'iPhone 17 Pro Max' and large['display_class'] == '6.9-inch'
    assert compact['name'] == 'iPhone 17 Pro' and compact['display_class'] == '6.3-inch'
    assert large['simulator'] != compact['simulator']


def test_ipad_capture_requires_13_inches_and_not_a_smaller_device():
    chosen = module.select(inventory(), 'iPad', store=True)
    assert chosen['name'] == 'iPad Pro 13-inch (M5)' and chosen['display_class'] == '13-inch'
    assert chosen['physical_device'] is False


def test_missing_large_phone_fails_instead_of_silently_claiming_the_wrong_store_size():
    value = inventory()
    value['devices']['com.apple.CoreSimulator.SimRuntime.iOS-26-5'].pop(1)
    with pytest.raises(ValueError): module.select(value, 'iPhone', store=True)
    assert module.select(value, 'iPhone', store=True, phone_class='compact')['display_class'] == '6.3-inch'


def test_functional_runs_continue_to_accept_other_available_phone_models():
    value = {'devices': {'com.apple.CoreSimulator.SimRuntime.iOS-26-5': [dict(name='iPhone Air', udid='00000000-0000-0000-0000-000000000001', isAvailable=True)]}}
    assert module.select(value, 'iPhone')['display_class'] == 'functional-test'
    with pytest.raises(ValueError): module.select(value, 'iPhone', store=True)


@pytest.mark.parametrize('change', ['unavailable', 'old', 'physical', 'malformed_identifier'])
def test_non_simulator_unavailable_or_unsupported_inputs_cannot_be_selected(change):
    value = inventory(); devices=value['devices']['com.apple.CoreSimulator.SimRuntime.iOS-26-5']
    if change == 'unavailable':
        for d in devices: d['isAvailable'] = False
    elif change == 'old': value['devices'] = {'com.apple.CoreSimulator.SimRuntime.iOS-16-4': devices}
    elif change == 'physical': value['devices'] = {'USB-connected-devices': devices}
    else:
        for d in devices: d['udid'] = '00008020-real-device-shaped'
    with pytest.raises(ValueError): module.select(value, 'iPhone', store=True)


def test_preserves_the_exact_simctl_destination_identifier_including_case():
    value = inventory()
    expected = '53F06185-FD9D-4901-B900-E241B9D45EB6'
    value['devices']['com.apple.CoreSimulator.SimRuntime.iOS-26-5'][1]['udid'] = expected
    assert module.select(value, 'iPhone', store=True)['simulator'] == expected


def test_fresh_phone_uses_the_selected_template_and_records_the_real_destination(monkeypatch):
    value = inventory()
    template = module.select(value, 'iPhone')
    new_id = '53F06185-FD9D-4901-B900-E241B9D45EB6'

    def create(command, *, text):
        assert text and Path(command[1]).name == 'fresh-simulator.py'
        assert command[2:] == [template['simulator'], 'iPhone']
        return new_id + '\n'

    monkeypatch.setattr(module.subprocess, 'check_output', create)
    assert module.fresh_phone(value, template) == dict(
        template, simulator=new_id, template_simulator=template['simulator'])


@pytest.mark.parametrize('result', ['invalid', '00000000-0000-0000-0000-000000000001',
                                    '53f06185-fd9d-4901-b900-e241b9d45eb6'])
def test_fresh_phone_never_accepts_an_existing_or_invalid_cleanup_target(monkeypatch, result):
    value = inventory()
    value['devices']['com.apple.CoreSimulator.SimRuntime.iOS-26-5'][1]['udid'] = '53F06185-FD9D-4901-B900-E241B9D45EB6'
    monkeypatch.setattr(module.subprocess, 'check_output', lambda *args, **kwargs: result)
    with pytest.raises(ValueError):
        module.fresh_phone(value, module.select(value, 'iPhone'))


@pytest.mark.parametrize('family,store', [('iPhone', True), ('iPad', False)])
def test_fresh_phone_excludes_store_and_tablet_runs(family, store):
    value = inventory()
    with pytest.raises(ValueError):
        module.fresh_phone(value, module.select(value, family, store=store))


def test_hosted_phone_prefers_compact_pro_on_latest_runtime_only():
    value = inventory()
    air = dict(name='iPhone Air', udid='00000000-0000-0000-0000-000000000005', isAvailable=True)
    value['devices']['com.apple.CoreSimulator.SimRuntime.iOS-26-5'].append(air)
    assert module.select(value, 'iPhone')['name'] == 'iPhone Air'
    preferred = module.select(value, 'iPhone', prefer_compact_pro=True)
    assert preferred['name'] == 'iPhone 17 Pro'
    assert preferred['display_class'] == 'functional-test'
    value['devices']['com.apple.CoreSimulator.SimRuntime.iOS-26-6'] = [dict(
        air, udid='00000000-0000-0000-0000-000000000006')]
    latest = module.select(value, 'iPhone', prefer_compact_pro=True)
    assert latest['name'] == 'iPhone Air' and latest['runtime'].endswith('26-6')
