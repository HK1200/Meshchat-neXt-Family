#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
mkdir -p Results
xcrun simctl list devices available --json | python3 ../select-family-simulator.py iPad --report Results/simulator.json > Results/selected-device.txt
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
exit "$status"
