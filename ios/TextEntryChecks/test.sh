#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
family="${1:?Choose iPhone or iPad}"
case "$family" in iPhone|iPad) ;; *) exit 2 ;; esac
mkdir -p Results
xcrun simctl list devices available --json > Results/available-devices.json
python3 ../select-family-simulator.py "$family" --report Results/selected.json < Results/available-devices.json > Results/selected-device.txt
IFS= read -r destination < Results/selected-device.txt
[[ "$destination" =~ ^[0-9A-Fa-f-]{36}$ ]]
python3 ../NextRuntimeProbe/boot-simulator.py "$destination" "$PWD/Results/boot.json"
xcodegen generate --spec project.yml
status=0
xcodebuild test -project TextEntryChecks.xcodeproj -scheme TextEntryChecks \
 -destination "platform=iOS Simulator,id=$destination" -derivedDataPath DerivedData \
 -resultBundlePath "$PWD/Results/TextEntry.xcresult" -parallel-testing-enabled NO \
 -test-timeouts-enabled YES -default-test-execution-time-allowance 180 \
 -maximum-test-execution-time-allowance 180 CODE_SIGN_IDENTITY=- || status=$?
if [[ -d Results/TextEntry.xcresult ]]; then
 xcrun xcresulttool get test-results summary --path Results/TextEntry.xcresult > Results/summary.json || true
 xcrun xcresulttool get test-results tests --path Results/TextEntry.xcresult > Results/tests.json || true
 xcrun xcresulttool export attachments --path Results/TextEntry.xcresult --output-path Results/attachments || true
fi
exit "$status"
