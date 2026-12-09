#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
mkdir -p Results
xcrun simctl list devices available --json > Results/available-devices.json
python3 - "${FILES_CHECK_IOS_MAJOR:-}" <<'PYTHON'
import json,re,sys
from pathlib import Path
major=sys.argv[1]
assert not major or re.fullmatch(r"[0-9]{2}",major), 'Choose a two-digit installed iOS major version'
value=json.loads(Path('Results/available-devices.json').read_text())
if major:
    value['devices']={k:v for k,v in value['devices'].items() if re.search(r'\.iOS-'+re.escape(major)+r'(?:-|$)',k)}
    assert value['devices'], 'Requested iOS runtime is not installed; retained inventory does not qualify app tests'
Path('Results/filtered-devices.json').write_text(json.dumps(value)+'\n')
PYTHON
python3 ../select-family-simulator.py iPad --report Results/simulator.json < Results/filtered-devices.json > Results/selected-device.txt
IFS= read -r destination < Results/selected-device.txt
[[ "$destination" =~ ^[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$ ]]
python3 ../NextRuntimeProbe/boot-simulator.py "$destination" "$PWD/Results/boot.json"
xcodegen generate --spec project.yml
status=0
xcodebuild test -project FilesPickerChecks.xcodeproj -scheme FilesPickerChecks \
 -destination "platform=iOS Simulator,id=$destination" -derivedDataPath DerivedData \
 -resultBundlePath "$PWD/Results/FilesPicker.xcresult" -parallel-testing-enabled NO \
 -test-timeouts-enabled YES -default-test-execution-time-allowance 900 \
 -maximum-test-execution-time-allowance 900 CODE_SIGN_IDENTITY=- || status=$?
if [[ -d Results/FilesPicker.xcresult ]]; then
 xcrun xcresulttool get test-results summary --path Results/FilesPicker.xcresult > Results/summary.json || true
 xcrun xcresulttool export attachments --path Results/FilesPicker.xcresult --output-path Results/attachments || true
fi
python3 - "$destination" "$PWD/Results/files-provider.log" <<'PYTHON'
import subprocess,sys
from pathlib import Path
try:
    result=subprocess.run(['xcrun','simctl','spawn',sys.argv[1],'log','show','--last','20m','--style','compact','--predicate','process == "fileproviderd" OR subsystem BEGINSWITH "com.apple.DocumentManager"'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=30)
    Path(sys.argv[2]).write_bytes(result.stdout[-8*1024*1024:])
except subprocess.TimeoutExpired as error:
    Path(sys.argv[2]).write_bytes(b'Bounded diagnostic log query timed out\n'+(error.stdout or b'')[-1024*1024:])
PYTHON
exit "$status"
