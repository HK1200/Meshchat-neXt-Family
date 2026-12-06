# SPDX-License-Identifier: 0BSD
"""Verify privacy metadata and native seals using pinned public iOS binaries."""
import hashlib
import importlib.util
import json
from pathlib import Path
import plistlib
import shutil
import stat
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
REPO = "HK1200/Meshchat-neXt-Family"
SOURCE = "f3c4484630fb50fc090e28b91dc356ebb9438d57"
RUN, JOB, ARTIFACT = 47622958539, 145997963109, 15976617206
ZIP_SIZE = 66713760
ZIP_SHA = "d044673b445035ea30053d914c9ae51ae63ebd3394730cca6dd2a5f8c627bd93"
IPA_SHA = "7d3423e4ffb165f32eb903f318c275f39e4b731b6cecbf1554cb08f7332ced7d"


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", "repos/" + REPO + "/" + path], timeout=45))


def hashes(app):
    return {p.relative_to(app).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in app.rglob("*") if p.is_file()}


def check():
    output = HERE / "RuntimeBuild/framework-privacy-checks"
    output.mkdir(parents=True, exist_ok=False)
    run, job, artifact = api("actions/runs/" + str(RUN)), api("actions/jobs/" + str(JOB)), api("actions/artifacts/" + str(ARTIFACT))
    assert run["head_sha"] == job["head_sha"] == artifact["workflow_run"]["head_sha"] == SOURCE
    assert job["run_id"] == artifact["workflow_run"]["id"] == RUN and job["conclusion"] == "success"
    assert artifact["name"] == "next-ios-inspection-unsigned" and artifact["size_in_bytes"] == ZIP_SIZE
    assert not artifact["expired"] and artifact["digest"] == "sha256:" + ZIP_SHA
    spec = importlib.util.spec_from_file_location("framework_privacy", HERE / "install-framework-privacy.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix="sdk-privacy-synthetic-") as temporary:
        scratch = Path(temporary)
        archive = scratch / "original.zip"
        with archive.open("xb") as stream:
            subprocess.run(["gh", "api", "repos/" + REPO + "/actions/artifacts/" + str(ARTIFACT) + "/zip"], stdout=stream, check=True, timeout=180)
        assert archive.stat().st_size == ZIP_SIZE and hashlib.sha256(archive.read_bytes()).hexdigest() == ZIP_SHA
        ipa = scratch / "original.ipa"
        with zipfile.ZipFile(archive) as z:
            assert z.namelist() == ["neXt-iOS-inspection-unsigned.ipa"]
            assert z.infolist()[0].file_size < 100 * 1024**2
            with z.open(z.infolist()[0]) as source, ipa.open("xb") as target:
                shutil.copyfileobj(source, target)
        assert hashlib.sha256(ipa.read_bytes()).hexdigest() == IPA_SHA
        with zipfile.ZipFile(ipa) as z:
            assert len(z.namelist()) == len(set(z.namelist())) and sum(p.file_size for p in z.infolist()) < 600 * 1024**2
            for entry in z.infolist():
                path = Path(entry.filename)
                assert not path.is_absolute() and ".." not in path.parts and not stat.S_ISLNK(entry.external_attr >> 16)
            z.extractall(scratch / "package")
            for entry in z.infolist():
                path = scratch / "package" / entry.filename
                mode = (entry.external_attr >> 16) & 0o777
                if mode:
                    path.chmod(mode)
        app = scratch / "package/Payload/NextRuntimeProbe.app"
        assert plistlib.loads((app / "Info.plist").read_bytes())["CFBundleVersion"] == "610.1"
        before = hashes(app)
        try:
            m.prepare(app, check_only=True)
        except ValueError as error:
            assert str(error) == "Missing embedded runtime privacy metadata"
        else:
            raise AssertionError("The real old package must reproduce its missing SDK metadata")
        assert hashes(app) == before
        installed = m.prepare(app)
        assert installed["manifests_added"] == installed["framework_signatures_refreshed"] == 4
        verified = m.prepare(app, check_only=True)
        assert verified["ok"] and verified["manifests_added"] == 0
        # Verify the real installed SDK identities without copying, modifying
        # or signing Apple's test-support frameworks or running an app.
        platform = Path(subprocess.check_output(["xcrun", "--sdk", "iphonesimulator", "--show-sdk-platform-path"], text=True).strip())
        context = dict(PLATFORM_NAME="iphonesimulator", ENABLE_TESTABILITY="YES", PLATFORM_DIR=str(platform))
        apple_sources = []
        for name, library in m.APPLE_TEST_SUPPORT.items():
            source = platform / "Developer/Library" / library / name
            info = plistlib.loads((source / "Info.plist").read_bytes())
            app_info = dict(CFBundleSupportedPlatforms=["iPhoneSimulator"])
            assert m.verified_apple_test_support(source, info, app_info, context)
            assert not m.verified_apple_test_support(source, info, dict(CFBundleSupportedPlatforms=["iPhoneOS"]), context)
            apple_sources.append(dict(framework=name,bundle_identifier=info["CFBundleIdentifier"],version=info["CFBundleVersion"],SDK_source_read_only=True))
        after = hashes(app)
        allowed = set()
        for name in m.POLICIES:
            folder = app / "Frameworks" / name
            executable = plistlib.loads((folder / "Info.plist").read_bytes())["CFBundleExecutable"]
            allowed |= {"Frameworks/" + name + "/" + suffix for suffix in [executable, "PrivacyInfo.xcprivacy", "_CodeSignature/CodeResources"]}
        changes = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
        assert changes <= allowed and len(changes) >= 8
        report = dict(ok=True,original_source=SOURCE,original_run=RUN,original_run_conclusion=run["conclusion"],original_passed_job=JOB,original_artifact=ARTIFACT,original_artifact_sha256=ZIP_SHA,unsigned_IPA_sha256=IPA_SHA,missing_declarations_reproduced_before=True,read_only_check_changed_nothing=True,installed=installed,verified=verified,verified_read_only_Apple_test_support_sources=apple_sources,only_reviewed_metadata_and_Apple_signature_paths_changed=True,all_other_bundle_files_byte_identical=True,changed_paths=sorted(changes),application_executed=False,physical_device_used=False,owner_data_or_Apple_credentials_used=False,Apple_enrollment=False,release_qualified=False)
        (output / "proof.json").write_text(json.dumps(report,indent=2) + "\n")
        print(json.dumps(report,indent=2))


if __name__ == "__main__":
    check()
