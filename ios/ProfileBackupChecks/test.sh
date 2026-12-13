#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
case "${DEVICE_FAMILY:?}" in iPhone|iPad) ;; *) exit 2 ;; esac
xcodegen generate --spec project.yml
mkdir -p Results
owned_simulator=""
cleanup() {
    if [[ -n "$owned_simulator" ]]; then
        python3 ../NextRuntimeProbe/boot-simulator.py "$owned_simulator" --cleanup-owned || true
    fi
}
trap cleanup EXIT
python3 - "$DEVICE_FAMILY" > Results/template <<'PYTHON'
import json,re,subprocess,sys
inventory=json.loads(subprocess.check_output(['xcrun','simctl','list','devices','available','--json']))
choices=[]
for runtime,devices in inventory['devices'].items():
    match=re.fullmatch(r'com\.apple\.CoreSimulator\.SimRuntime\.iOS-(\d+(?:-\d+)*)',runtime)
    if not match:continue
    version=tuple(map(int,match[1].split('-')))
    if version<(17,):continue
    choices.extend((version,row['name'],row['udid']) for row in devices if row.get('isAvailable') and row['name'].startswith(sys.argv[1]+' '))
assert choices,'A supported iPhone/iPad simulator is required'
print(max(choices)[2])
PYTHON
owned_simulator="$(python3 ../NextRuntimeProbe/fresh-simulator.py "$(cat Results/template)" "$DEVICE_FAMILY" native)"
printf '%s\n' "$owned_simulator" > Results/owned-simulator
python3 ../NextRuntimeProbe/boot-simulator.py "$owned_simulator" Results/boot.json
xcodebuild test -project ProfileBackupChecks.xcodeproj -scheme ProfileBackupChecks \
    -destination "platform=iOS Simulator,arch=$(uname -m),id=$owned_simulator" \
    -derivedDataPath DerivedData -resultBundlePath Results/snapshot.xcresult \
    -parallel-testing-enabled NO -test-timeouts-enabled YES \
    -default-test-execution-time-allowance 30 -maximum-test-execution-time-allowance 120 \
    CODE_SIGN_IDENTITY=- "ARCHS=$(uname -m)" ONLY_ACTIVE_ARCH=YES
xcrun xcresulttool get test-results summary --path Results/snapshot.xcresult > Results/summary.json
xcrun xcresulttool get test-results tests --path Results/snapshot.xcresult > Results/tests.json
python3 - <<'PYTHON'
import hashlib,importlib.util,json,subprocess
from pathlib import Path
source=Path('Results/source-inventory');source.mkdir()
for name in ['ProfileSQLiteSnapshotTests.swift','EncryptedArchiveTests.swift','ProfilePackageTests.swift','ProfileSnapshotTests.swift','ProfileRecoveryTests.swift','ProfileBackupOperationsTests.swift','ProfileNotificationBaselineTests.swift']:
    original=Path('../NextRuntimeProbe/Tests')/name;(source/original.name).write_bytes(original.read_bytes())
spec=importlib.util.spec_from_file_location('verify','../NextRuntimeProbe/verify-test-results.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
proof=module.verify(json.loads(Path('Results/summary.json').read_text()),json.loads(Path('Results/tests.json').read_text()),source,unit_only=True)
assert proof['source_cases_verified']==87
production={name:hashlib.sha256((Path('../NextRuntimeProbe/App')/name).read_bytes()).hexdigest() for name in ['NextDisposableRestore.swift','NextSQLiteSnapshot.swift','NextEncryptedArchive.swift','NextProfilePackage.swift','NextProfileSnapshot.swift','NextProfileRecovery.swift','NextProfileNotificationBaselines.swift','NextLocationGrants.swift','NextProfileBackupOperations.swift','NextProfileBackupTrace.swift']}
proof.update(source=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),production_source_sha256=production,synthetic_files_only=True,radio_or_network_used=False,physical_device_used=False,runner_architecture=subprocess.check_output(['uname','-m'],text=True).strip(),xcode_version=subprocess.check_output(['xcodebuild','-version'],text=True).strip())
Path('Results/proof.json').write_text(json.dumps(proof,indent=2)+'\n');print(json.dumps(proof))
PYTHON
