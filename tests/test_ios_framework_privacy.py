"""Required-reason metadata is packaged in its own reviewed runtime bundle."""
import importlib.util
from pathlib import Path
import plistlib

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sdk_privacy", ROOT / "ios/install-framework-privacy.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


@pytest.fixture
def package(tmp_path):
    app = tmp_path / "Example.app"
    imports = {}
    for name in m.POLICIES:
        folder = app / "Frameworks" / name
        folder.mkdir(parents=True)
        (folder / "Info.plist").write_bytes(plistlib.dumps({"CFBundleExecutable": folder.stem}))
        (folder / folder.stem).write_bytes(b"Original native library placeholder; not executable proof")
        (folder / "UPSTREAM-NOTICE.txt").write_text("Keep this notice byte for byte")
        imports[name] = {"_stat"}
    imports["Python.framework"] |= {"_mach_absolute_time", "_statfs"}
    return app, imports


def inspect(imports):
    return lambda path: imports.get(path.parent.name, set())


def state(app):
    return {p.relative_to(app).as_posix(): p.read_bytes() for p in app.rglob("*") if p.is_file()}


def test_check_only_rejects_missing_metadata_without_writing_or_signing(package):
    app, imports = package
    before = state(app)
    with pytest.raises(ValueError, match="Missing embedded"):
        m.prepare(app, check_only=True, inspect=inspect(imports), signer=lambda _: pytest.fail("Read-only check signed a file"))
    assert state(app) == before


def test_packages_reviewed_metadata_and_preserves_every_original_library_and_notice(package):
    app, imports = package
    before, signed = state(app), []
    report = m.prepare(app, inspect=inspect(imports), signer=lambda folder: signed.append(folder.name))
    assert report["ok"] and report["manifests_added"] == report["framework_signatures_refreshed"] == 4
    assert set(signed) == set(m.POLICIES)
    assert all(state(app)[name] == data for name, data in before.items())
    for name, policy in m.POLICIES.items():
        assert (app / "Frameworks" / name / "PrivacyInfo.xcprivacy").read_bytes() == (ROOT / "ios/framework-privacy" / policy).read_bytes()
    checked = m.prepare(app, check_only=True, inspect=inspect(imports))
    assert checked["ok"] and checked["manifests_added"] == 0


def test_sufficient_upstream_metadata_is_kept_byte_identical_without_resigning(package):
    app, imports = package
    m.prepare(app, inspect=inspect(imports), signer=lambda _: None)
    for name in m.POLICIES:
        p = app / "Frameworks" / name / "PrivacyInfo.xcprivacy"
        value = plistlib.loads(p.read_bytes())
        value["NSPrivacyTracking"] = False
        p.write_bytes(plistlib.dumps(value, fmt=plistlib.FMT_BINARY))
    before = state(app)
    report = m.prepare(app, inspect=inspect(imports), signer=lambda _: pytest.fail("Unchanged SDK metadata was re-signed"))
    assert all(row["existing_upstream_metadata_unchanged"] for row in report["frameworks"])
    assert state(app) == before


def test_conflicting_upstream_metadata_stops_before_other_sdk_files_are_added(package):
    app, imports = package
    (app / "Frameworks/Python.framework/PrivacyInfo.xcprivacy").write_bytes(plistlib.dumps({"NSPrivacyAccessedAPITypes": []}))
    before = state(app)
    with pytest.raises(ValueError, match="conflicting upstream"):
        m.prepare(app, inspect=inspect(imports))
    assert state(app) == before


def test_newly_covered_framework_is_not_given_a_generic_policy(package):
    app, imports = package
    folder = app / "Frameworks/Unreviewed.framework"
    folder.mkdir()
    (folder / "Info.plist").write_bytes(plistlib.dumps({"CFBundleExecutable": "Unreviewed"}))
    (folder / "Unreviewed").write_bytes(b"Unreviewed native placeholder")
    imports[folder.name] = {"_fstat"}
    before = state(app)
    with pytest.raises(ValueError, match="newly covered"):
        m.prepare(app, inspect=inspect(imports))
    assert state(app) == before


def test_changed_import_policy_requires_review_without_mutating_bundles(package):
    app, imports = package
    imports["_ssl.framework"].add("_statfs")
    before = state(app)
    with pytest.raises(ValueError, match="changed native API"):
        m.prepare(app, inspect=inspect(imports))
    assert state(app) == before


def test_inspection_error_is_not_treated_as_no_covered_api(package):
    app, _ = package
    before = state(app)
    def failed(_):
        raise ValueError("Native inspector failed")
    with pytest.raises(ValueError, match="inspector failed"):
        m.prepare(app, inspect=failed)
    assert state(app) == before


def test_upstream_framework_symlink_is_not_followed_for_writes(package, tmp_path):
    app, imports = package
    original = app / "Frameworks/_ssl.framework"
    outside = tmp_path / "upstream-sdk"
    original.rename(outside)
    original.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="linked upstream"):
        m.prepare(app, inspect=inspect(imports))
    assert not (outside / "PrivacyInfo.xcprivacy").exists()
    assert not (app / "Frameworks/Python.framework/PrivacyInfo.xcprivacy").exists()


def test_missing_reviewed_framework_stops_before_mutation(package):
    app, imports = package
    folder = app / "Frameworks/_ssl.framework"
    for path in folder.iterdir():
        path.unlink()
    folder.rmdir()
    before = state(app)
    with pytest.raises(ValueError, match="framework is missing"):
        m.prepare(app, inspect=inspect(imports))
    assert state(app) == before



def apple_test_support(package, tmp_path):
    app, imports = package
    folder = app / "Frameworks/Testing.framework"
    folder.mkdir()
    info = dict(CFBundleIdentifier="com.apple.dt.Testing", CFBundleExecutable="Testing", CFBundleVersion="fixture")
    raw = plistlib.dumps(info)
    (folder / "Info.plist").write_bytes(raw)
    (folder / "Testing").write_bytes(b"Apple test-support fixture; not a shipped runtime")
    (app / "Info.plist").write_bytes(plistlib.dumps(dict(CFBundleSupportedPlatforms=["iPhoneSimulator"])))
    platform = tmp_path / "Xcode/iPhoneSimulator.platform"
    sdk = platform / "Developer/Library/Frameworks/Testing.framework"
    sdk.mkdir(parents=True)
    (sdk / "Info.plist").write_bytes(raw)
    environment = dict(PLATFORM_NAME="iphonesimulator", ENABLE_TESTABILITY="YES", PLATFORM_DIR=str(platform))
    imports[folder.name] = {"_stat"}
    return folder, sdk, environment


def test_matching_apple_simulator_test_support_is_untouched(package, tmp_path):
    app, imports = package
    folder, sdk, environment = apple_test_support(package, tmp_path)
    test_before = {p.name: p.read_bytes() for p in folder.iterdir()}
    sdk_before = (sdk / "Info.plist").read_bytes()
    signed = []
    report = m.prepare(app, inspect=inspect(imports), signer=lambda p: signed.append(p.name), environment=environment)
    assert report["Apple_simulator_test_support_untouched"] == ["Testing.framework"]
    assert set(signed) == set(m.POLICIES) and "Testing.framework" not in signed
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == test_before
    assert (sdk / "Info.plist").read_bytes() == sdk_before


@pytest.mark.parametrize("problem", ["device-platform", "device-app", "release", "wrong-sdk-identity", "missing-sdk-copy"])
def test_apple_test_support_exception_cannot_hide_a_shipping_or_unverified_framework(package, tmp_path, problem):
    app, imports = package
    folder, sdk, environment = apple_test_support(package, tmp_path)
    if problem == "device-platform":
        environment["PLATFORM_NAME"] = "iphoneos"
    elif problem == "device-app":
        (app / "Info.plist").write_bytes(plistlib.dumps(dict(CFBundleSupportedPlatforms=["iPhoneOS"])))
    elif problem == "release":
        environment["ENABLE_TESTABILITY"] = "NO"
    elif problem == "wrong-sdk-identity":
        value = plistlib.loads((folder / "Info.plist").read_bytes())
        value["CFBundleIdentifier"] = "example.unreviewed"
        (folder / "Info.plist").write_bytes(plistlib.dumps(value))
    else:
        (sdk / "Info.plist").unlink()
    before = state(app)
    with pytest.raises(ValueError, match="verified simulator"):
        m.prepare(app, inspect=inspect(imports), environment=environment)
    assert state(app) == before
