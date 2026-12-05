#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
xcodegen generate --spec project.yml
xcodebuild build-for-testing -project NextDeviceChecks.xcodeproj -scheme NextDeviceChecks \
  -destination 'generic/platform=iOS' -derivedDataPath DerivedData CODE_SIGNING_ALLOWED=NO
runner=DerivedData/Build/Products/Debug-iphoneos/NextDeviceChecks-Runner.app
test -d "$runner/PlugIns/NextDeviceChecks.xctest"
test -s "$runner/Frameworks/XCTest.framework/XCTest"
lipo "$runner/NextDeviceChecks-Runner" -verify_arch arm64
python3 - "$runner" <<'PY'
import plistlib, sys
from pathlib import Path
root = Path(sys.argv[1])
info = plistlib.loads((root / 'Info.plist').read_bytes())
assert info['CFBundleIdentifier'] == 'org.meshchat.next.ios.devicechecks.tests.xctrunner'
assert info['CFBundlePackageType'] == 'APPL'
# Build output must contain code/resources only, never an app's saved data.
for name in ('reticulum', 'identity', 'next-runtime-info.json', 'sip-account.json', 'peer.json'):
    assert not list(root.rglob(name)), 'Unexpected private runtime input in runner'
PY
mkdir -p Package/Payload
# Xcode can place debug-symbol companions beside the test plug-in. Those
# are retained in DerivedData for diagnostics, not shipped as app code.
python3 - "$runner" <<'PYTHON'
import shutil, sys
from pathlib import Path
source = Path(sys.argv[1])
target = Path("Package/Payload") / source.name
shutil.copytree(source, target, symlinks=True, ignore=shutil.ignore_patterns("*.dSYM"))
assert not list(target.rglob("*.dSYM")), "Debug symbols must not be embedded in the device IPA"
assert (target / "PlugIns/NextDeviceChecks.xctest/NextDeviceChecks").is_file()
PYTHON
(cd Package && zip -qry ../neXt-Device-Checks-unsigned.ipa Payload)
shasum -a 256 neXt-Device-Checks-unsigned.ipa > neXt-Device-Checks-unsigned.ipa.sha256

# Keep the exact result verifier and test inventory with the built runner.
# A transport exit of zero does not prove that any UI case ran.
python3 - <<'VERIFY_SOURCE'
import hashlib, json, re, shutil, subprocess
from pathlib import Path
root = Path.cwd()
target = root / "verification"
(target / "Tests").mkdir(parents=True, exist_ok=True)
files = ["Tests/PreviewChecks.swift", "verify-result.py"]
for name in files:
    shutil.copyfile(root / name, target / name)
cases = re.findall(r"\bfunc\s+(test\w+)\s*\(", (target / files[0]).read_text())
assert len(cases) == len(set(cases)) >= 2
assert {"testOnlyASeparateDevelopmentAppCanBeInspectedWithoutResettingIt",
        "testSeparateNextTCPMenuOpensAndClosesWithoutSaving"}.issubset(cases)
manifest = {
    "source": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
    "expected_cases": cases,
    "files": {name: hashlib.sha256((target / name).read_bytes()).hexdigest() for name in files},
    "target_scope": "Separate neXt preview or Family Mailbox Test only; regular Family excluded",
    "saved_settings_written": False,
}
(target / "source-inventory.json").write_text(json.dumps(manifest, indent=2) + "\n")
VERIFY_SOURCE
