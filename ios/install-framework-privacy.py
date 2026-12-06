# SPDX-License-Identifier: 0BSD
"""Audit and package reviewed API-reason metadata in the actual runtime bundles."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import subprocess

HERE = Path(__file__).resolve().parent
POLICIES = {
    "Python.framework": "Python.xcprivacy",
    "_hashlib.framework": "FileAccess.xcprivacy",
    "_ssl.framework": "FileAccess.xcprivacy",
    "cryptography.hazmat.bindings._rust.framework": "FileAccess.xcprivacy",
}
COVERED = {
    "FileTimestamp": {"_stat", "_fstat", "_lstat", "_stat64", "_fstat64", "_lstat64", "_getattrlist", "_fgetattrlist", "_getattrlistat"},
    "DiskSpace": {"_statfs", "_fstatfs", "_statvfs", "_fstatvfs"},
    "SystemBootTime": {"_mach_absolute_time", "_mach_continuous_time"},
}
PREFIX = "NSPrivacyAccessedAPICategory"


def declarations(data):
    rows = data.get("NSPrivacyAccessedAPITypes")
    if not isinstance(rows, list):
        raise ValueError("Missing framework API declarations")
    found = {}
    for row in rows:
        category, reasons = row.get("NSPrivacyAccessedAPIType"), row.get("NSPrivacyAccessedAPITypeReasons")
        if not isinstance(category, str) or category in found or not isinstance(reasons, list) or not reasons or not all(isinstance(reason, str) for reason in reasons):
            raise ValueError("Invalid framework API declarations")
        found[category] = set(reasons)
    return found


def undefined_symbols(binary):
    result = subprocess.run(["xcrun", "nm", "-u", "-j", str(binary)], capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise ValueError("Cannot inspect native framework imports: " + binary.parent.name)
    return {line.strip().split("$", 1)[0] for line in result.stdout.splitlines() if line.strip().startswith("_")}


def sign_framework(folder):
    identity = os.environ.get("EXPANDED_CODE_SIGN_IDENTITY") or "-"
    result = subprocess.run(["codesign", "--force", "--sign", identity, "--timestamp=none", "--preserve-metadata=identifier,entitlements,flags", str(folder)], capture_output=True, timeout=60)
    if result.returncode:
        raise ValueError("Cannot refresh framework signature: " + folder.name)
    result = subprocess.run(["codesign", "--verify", "--strict", str(folder)], capture_output=True, timeout=30)
    if result.returncode:
        raise ValueError("Framework signature verification failed: " + folder.name)


def prepare(app, *, check_only=False, inspect=undefined_symbols, signer=sign_framework):
    app = Path(app).resolve()
    if not app.is_dir() or app.suffix != ".app":
        raise ValueError("Pass a generated application bundle")
    frameworks = app / "Frameworks"
    if not frameworks.is_dir() or frameworks.is_symlink():
        raise ValueError("Missing generated framework directory")
    pending, report, seen = [], [], set()
    # Finish the entire audit before modifying or re-signing any framework.
    for folder in sorted(frameworks.glob("*.framework")):
        if folder.is_symlink() or not folder.resolve().is_relative_to(app):
            raise ValueError("Do not modify a linked upstream framework")
        info = plistlib.loads((folder / "Info.plist").read_bytes())
        name = info.get("CFBundleExecutable")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
            raise ValueError("Invalid framework executable")
        binary = folder / name
        if not binary.is_file() or binary.is_symlink():
            raise ValueError("Missing generated framework executable")
        symbols = inspect(binary)
        used = {PREFIX + category for category, values in COVERED.items() if values & symbols}
        if folder.name not in POLICIES:
            if used:
                raise ValueError("Review newly covered native APIs: " + folder.name)
            continue
        seen.add(folder.name)
        raw = (HERE / "framework-privacy" / POLICIES[folder.name]).read_bytes()
        expected = declarations(plistlib.loads(raw))
        if used != set(expected):
            raise ValueError("Review changed native API imports: " + folder.name)
        target = folder / "PrivacyInfo.xcprivacy"
        exists = target.exists()
        if exists:
            if target.is_symlink() or not target.is_file():
                raise ValueError("Do not replace linked SDK metadata")
            original = target.read_bytes()
            actual = declarations(plistlib.loads(original))
            if not all(actual.get(key, set()) >= values for key, values in expected.items()):
                raise ValueError("Review conflicting upstream privacy metadata: " + folder.name)
        else:
            pending.append((folder, target, raw))
        report.append(dict(framework=folder.name,covered_categories=sorted(used),existing_upstream_metadata_unchanged=exists,policy_sha256=hashlib.sha256(raw).hexdigest()))
    if seen != set(POLICIES):
        raise ValueError("A reviewed runtime framework is missing")
    if check_only and pending:
        raise ValueError("Missing embedded runtime privacy metadata")
    for folder, target, raw in pending:
        with target.open("xb") as stream:
            stream.write(raw)
        signer(folder)
    return dict(ok=True,scope="reviewed required-reason C imports in packaged runtime frameworks",frameworks=report,manifests_added=len(pending),framework_signatures_refreshed=len(pending),upstream_notices_or_library_code_changed=False,Apple_enrollment=False,check_only=check_only)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    print(json.dumps(prepare(args.app,check_only=args.check_only),indent=2))
