#!/usr/bin/env bash
set -euo pipefail

family_ios="$(cd -- "${1:?Pass the Family checkout ios directory}" && pwd)"
mode="${2:-simulators}"
# Generate the exact Store project in a credential-free step on the same runner.
prepare_testflight=false
if [[ "$mode" == testflight-prepare ]]; then
    : "${GITHUB_OUTPUT:?TestFlight preparation requires a job output file}"
    [[ -z "${NEXT_IOS_CANDIDATE_INPUTS_DIR:-}" ]] || { echo "Use released inputs for TestFlight" >&2; exit 2; }
    prepare_testflight=true
    mode=appstore
fi
case "$mode" in simulators|device|inspection-device|appstore) ;; *) exit 2 ;; esac
# macOS ships Bash 3.2: expanding an empty array under nounset fails.
# Pass an explicit empty build setting for the normal personal-signing case.
push_settings=("NEXT_APNS_ENVIRONMENT=")
# Store/TestFlight builds require production APNs. Personal device builds keep
# their existing empty default and do not acquire a paid signing requirement.
if [[ "$mode" == appstore ]]; then
    if [[ -n "${NEXT_APNS_ENVIRONMENT:-}" && "$NEXT_APNS_ENVIRONMENT" != production ]]; then
        echo "App Store archives require the production push environment" >&2; exit 2
    fi
    push_settings=("NEXT_APNS_ENVIRONMENT=production" "CODE_SIGN_ENTITLEMENTS=AppPush.entitlements")
elif [[ -n "${NEXT_APNS_ENVIRONMENT:-}" ]]; then
    case "$NEXT_APNS_ENVIRONMENT" in development|production) ;;
        *) echo "NEXT_APNS_ENVIRONMENT must be development or production" >&2; exit 2 ;;
    esac
    if [[ "$mode" != device ]]; then
        echo "APNs entitlements require a device build and matching Apple profile" >&2; exit 2
    fi
    push_settings=("NEXT_APNS_ENVIRONMENT=$NEXT_APNS_ENVIRONMENT" "CODE_SIGN_ENTITLEMENTS=AppPush.entitlements")
fi
simulator_families=(iPhone iPad)
if [[ -n "${NEXT_PROBE_DEVICE:-}" ]]; then
    case "$NEXT_PROBE_DEVICE" in iPhone|iPad) simulator_families=("$NEXT_PROBE_DEVICE") ;;
        *) echo "Choose iPhone or iPad for NEXT_PROBE_DEVICE" >&2; exit 2 ;; esac
fi
case "${NEXT_PROBE_PHONE_CLASS:-default}" in
    default|large) ;;
    *) echo "Choose default or large for NEXT_PROBE_PHONE_CLASS" >&2; exit 2 ;;
esac
if [[ "${NEXT_PROBE_PHONE_CLASS:-default}" == large && "${NEXT_PROBE_DEVICE:-}" != iPhone ]]; then
    echo "The large display option requires NEXT_PROBE_DEVICE=iPhone" >&2; exit 2
fi
probe="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
python3 "$probe/test-run-ui-cases.py"
python3 "$probe/test-ui-startup-fixture.py"
python3 "$family_ios/test-stop-test-processes.py"
scratch="$(mktemp -d "${TMPDIR:-/tmp}/next-runtime-probe.XXXXXXXX")"
peer_pid=
sip_pid=
sip_incoming_pid=
sip_outgoing_pid=
location_pid=
startup_fixture_pid=
owned_simulators=("")
cleanup() {
    # A Reticulum fixture can ignore TERM during shutdown. Never wait on it
    # indefinitely after a real boot/test failure; only our recorded direct
    # children may receive the bounded TERM/KILL cleanup.
    if [[ -n "${result_set:-}" ]]; then
        python3 "$family_ios/stop-test-processes.py" --parent "$$" \
            --report "$result_set/process-cleanup.json" \
            "$startup_fixture_pid" "$location_pid" "$sip_incoming_pid" "$sip_outgoing_pid" "$peer_pid" "$sip_pid" || true
    else
        python3 "$family_ios/stop-test-processes.py" --parent "$$" \
            "$startup_fixture_pid" "$location_pid" "$sip_incoming_pid" "$sip_outgoing_pid" "$peer_pid" "$sip_pid" || true
    fi
    for simulator in "${owned_simulators[@]}"; do
        [[ -n "$simulator" ]] || continue
        python3 "$probe/boot-simulator.py" "$simulator" --cleanup-owned 2>/dev/null || true
    done
    rm -rf -- "$scratch"
}
trap cleanup EXIT

bash "$family_ios/prepare-live.sh"
cd -- "$scratch"
cp -R "$probe/App" "$probe/project.yml" .
cp "$family_ios/SIP-NOTICES.txt" "$probe/PrivacyInfo.xcprivacy" .
cp "$probe/AppSimulator.entitlements" "$probe/TestsSimulator.entitlements" "$probe/AppPush.entitlements" .
ln -s "$family_ios/RuntimeBuild/sip" SIPBuild
cp "$family_ios/LiveRuntime/FamilySIP.c" "$family_ios/LiveRuntime/FamilySIP.h" "$family_ios/LiveRuntime/FamilySIPIdentity.c" "$family_ios/LiveRuntime/mobile_sip_audio.h" App/
cp "$family_ios/FamilyLive/FamilySIPPolicy.swift" "$family_ios/FamilyLive/FamilyKeyboard.swift" App/
cp "$family_ios/FamilyLive/FamilyVoiceAudio.swift" "$family_ios/FamilyLive/FamilyVoicePlaybackClock.swift" "$family_ios/FamilyLive/FamilyVoicePCMExchange.swift" "$family_ios/LiveRuntime/FamilyVoicePlayback.h" App/
cp "$family_ios/FamilyLive/FamilyLocationSession.swift" App/
cp "$family_ios/FamilyLive/FamilyCallWake.swift" App/
cp "$family_ios/FamilyLive/FamilyQRScanner.swift" App/
cp "$family_ios/FamilyLive/FamilyContactQRRenderer.swift" App/
cp "$family_ios/FamilyLive/FamilyNativeHTTPS.swift" App/
cp "$family_ios/FamilyLive/FamilySystemCalls.swift" "$family_ios/FamilyLive/FamilyCallKitDriver.swift" "$family_ios/FamilyLive/FamilyCallAudioSession.swift" App/
cp "$family_ios/FamilyLive/FamilyBluetooth.swift" "$family_ios/FamilyLive/FamilyBluetoothRestoration.swift" "$family_ios/FamilyLive/FamilyBluetoothPicker.swift" "$family_ios/FamilyLive/FamilyRadioWake.swift" "$family_ios/FamilyLive/FamilyRadioInbox.swift" App/
ln -s "$family_ios/RuntimeBuild/Python.xcframework" Python.xcframework
ln -s "$family_ios" VoiceBuild
mkdir staged
if [[ -n "${NEXT_IOS_CANDIDATE_INPUTS_DIR:-}" ]]; then
    python3 "$probe/verify-candidate-inputs.py" "$NEXT_IOS_CANDIDATE_INPUTS_DIR" \
        --proof-output "$family_ios/RuntimeBuild/NextCandidateInputProof.json"
    cp "$NEXT_IOS_CANDIDATE_INPUTS_DIR/meshchatnext-frontend.zip" frontend.zip
else
    curl --fail --silent --show-error --location --retry 3 \
        https://github.com/HK1200/Meshchat-neXt/releases/download/v0.1.46/meshchatnext-frontend.zip \
        --output frontend.zip
fi
printf '%s\n' 'de52846df15ea7c57a0dce17df526ba457a39306f98caac6f06875d19a5a2ecb  frontend.zip' \
    | shasum -a 256 -c -
unzip -q frontend.zip -d staged/frontend
python3 "$probe/sip_frontend.py" staged/frontend
python3 "$probe/voice_frontend.py" staged/frontend
python3 "$probe/audio_frontend.py" staged/frontend
node --test "$probe/test-native-location-client.mjs"
python3 "$probe/location_frontend.py" staged/frontend
python3 "$probe/rncp_frontend.py" staged/frontend
python3 "$probe/terminal_frontend.py" staged/frontend
python3 "$probe/rnx_frontend.py" staged/frontend
node --test "$probe/test-native-filesync-export.mjs"
python3 "$probe/filesync_frontend.py" staged/frontend
python3 "$probe/repository_frontend.py" staged/frontend
python3 "$probe/forwarder_frontend.py" staged/frontend
python3 "$probe/bot_frontend.py" staged/frontend
NEXT_FORWARDER_PAGE="$PWD/staged/frontend/assets/ForwarderPage-DtLgUAGE.js" node --test "$probe/test-forwarder-frontend.mjs"
python3 "$probe/network_frontend.py" staged/frontend
node --test "$probe/test-native-archive-export.mjs"
python3 "$probe/nomad_frontend.py" staged/frontend
python3 "$probe/nomad_accessibility.py" staged/frontend
python3 "$probe/updates_frontend.py" staged/frontend "$mode"
python3 "$probe/terminal_frontend.py" staged/frontend --controls
python3 "$probe/about_frontend.py" staged/frontend
python3 "$probe/block_frontend.py" staged/frontend
if [[ -n "${NEXT_IOS_CANDIDATE_INPUTS_DIR:-}" ]]; then
    cp "$NEXT_IOS_CANDIDATE_INPUTS_DIR/meshchat_next-0.1.46-py3-none-any.whl" next-backend.whl
else
    curl --fail --silent --show-error --location --retry 3 \
        https://github.com/HK1200/Meshchat-neXt/releases/download/v0.1.46/meshchat_next-0.1.46-py3-none-any.whl \
        --output next-backend.whl
fi
python3 "$probe/stage-backend.py" next-backend.whl staged "$family_ios"
python3 -m venv wheels-env
wheels-env/bin/python -m pip install --disable-pip-version-check --target staged \
    --only-binary=:all: --platform any --python-version 3.14 \
    --require-hashes --requirement "$probe/requirements.lock"
cp -R "$family_ios/RuntimeBuild/staged/RNS" "$family_ios/RuntimeBuild/staged/LXMF" staged/
cp "$probe/loopback_probe.py" "$probe/messaging_probe.py" "$probe/tcp_peers.py" "$probe/attachment_fields.py" "$probe/voice_notes.py" "$probe/discovery.py" staged/
cp "$probe/meshcore_runtime.py" "$probe/meshcore_keychain.py" "$probe/meshcore_notices.py" "$probe/meshcore_repeat_crypto.py" "$probe/sip_native.py" "$probe/sip_runtime.py" "$probe/runtime_access.py" "$probe/durable_inbox.py" "$probe/offline_mailbox.py" "$probe/loopback_listener.py" staged/
cp "$probe/rnode_settings.py" "$family_ios/../app/src/main/python/family_radios.py" "$family_ios/../app/src/main/python/family_ios_bluetooth.py" staged/
cp "$family_ios/../app/src/main/python/family_tcp.py" "$family_ios/../app/src/main/python/lxmf_reconnect.py" staged/
test -s staged/lxmf_reconnect.py
cp "$family_ios/../app/src/main/python/mailbox_push.py" staged/mailbox_push.py
cp "$family_ios/../app/src/main/python/family_call_wake.py" "$family_ios/../app/src/main/python/family_call_hints.py" "$probe/call_alerts.py" staged/
cp "$probe/voice_codec_probe.py" staged/voice_codec_probe.py
cp "$probe/voice_runtime.py" staged/voice_runtime.py
cp "$probe/blocked_destinations.py" "$probe/block_runtime.py" "$probe/contact_import.py" staged/
cp "$probe/network_runtime.py" "$probe/remote_diagnostics.py" "$probe/file_runtime.py" "$probe/mobile_rncp_guard.py" "$probe/terminal_runtime.py" "$probe/rnx_runtime.py" "$probe/filesync_runtime.py" "$probe/repository_runtime.py" "$probe/forwarder_runtime.py" "$probe/forwarder_journal.py" "$probe/native_lxmf_aliases.py" "$probe/bot_runtime.py" "$probe/bot_controls.py" staged/
cp "$probe/location_sessions.py" "$probe/location_runtime.py" staged/
test -s staged/location_sessions.py && test -s staged/location_runtime.py
cp "$probe/map_runtime.py" staged/map_runtime.py
cp "$probe/relay_runtime.py" staged/relay_runtime.py
cp "$probe/outbound_mailbox.py" staged/outbound_mailbox.py
cp "$probe/durable_outbox.py" staged/durable_outbox.py
cp "$probe/page_host.py" "$probe/nomad_store.py" "$probe/nomad_crawler.py" "$probe/nomad_runtime.py" "$probe/nomad_policy.py" "$probe/nomad_frame.py" staged/
cp "$probe/push_receiving.py" staged/push_receiving.py
cp "$probe/telemetry_runtime.py" staged/telemetry_runtime.py
cp "$probe/conversation_organization.py" staged/conversation_organization.py
cp "$family_ios/../app/src/main/python/family_location.py" "$family_ios/../app/src/main/python/family_meshcore_location.py" staged/
cp "$family_ios/../app/src/main/python/family_cards.py" staged/
test -s staged/family_cards.py
cp "$family_ios/../app/src/main/python/family_maps.py" staged/family_maps.py
cp "$family_ios/../app/src/main/python/lxst_pyogg_ctypes_compat.py" staged/lxst_pyogg_ctypes_compat.py
cp -R "$family_ios/RuntimeBuild/staged/pycparser" staged/pycparser
cp -R "$family_ios/RuntimeBuild/staged/runtime-notices" staged/
python3 "$probe/verify-runtime-imports.py" "$scratch/staged" "$probe" "$family_ios/../app/src/main/python"
PYTHONPATH="$scratch/staged" python3 "$probe/test-sip-accounts.py"
PYTHONPATH="$scratch/staged" python3 "$probe/test-sip-runtime.py"
if [[ "$mode" == device || "$mode" == inspection-device || "$mode" == appstore ]]; then
    # The device project excludes the simulator test target and its echo fixture.
    awk '/^  NextRuntimeProbeUnitTests:/ {exit} {print}' project.yml > device.yml
    cat >> device.yml <<'YAML'
schemes:
  NextRuntimeProbe:
    build:
      targets:
        NextRuntimeProbe: all
YAML
    python3 "$family_ios/build-sip.py" iphoneos arm64
    xcodegen generate --spec device.yml
    if [[ "$prepare_testflight" == true ]]; then
        # The generated project uses absolute symlinks into this checkout.
        # Keep it only for the next step on this ephemeral hosted runner.
        printf 'project=%s\n' "$scratch" >> "$GITHUB_OUTPUT"
        trap - EXIT
        exit 0
    fi
    if [[ "$mode" == appstore ]]; then
        archive="$family_ios/RuntimeBuild/Next.xcarchive"
        xcodebuild archive -project NextRuntimeProbe.xcodeproj -scheme NextRuntimeProbe \
            -configuration Release -destination 'generic/platform=iOS' -derivedDataPath DerivedData \
            -archivePath "$archive" SKIP_INSTALL=NO CODE_SIGNING_ALLOWED=NO \
            PRODUCT_BUNDLE_IDENTIFIER=org.meshchat.next.ios \
            "CURRENT_PROJECT_VERSION=${GITHUB_RUN_NUMBER:-1}.${GITHUB_RUN_ATTEMPT:-1}" "${push_settings[@]}"
        app="$archive/Products/Applications/NextRuntimeProbe.app"
    else
        # Inspection is a separate development artifact, off unless its per-launch
        # argument and the device's own Web Inspector setting are both enabled.
        # Keep code in the actual executable so signing and byte-policy checks
        # cover it directly instead of Xcode's optional preview debug dylib.
        configuration=Release
        if [[ "$mode" == inspection-device ]]; then configuration=Debug; fi
        xcodebuild build -project NextRuntimeProbe.xcodeproj -scheme NextRuntimeProbe \
            -configuration "$configuration" -destination 'generic/platform=iOS' -derivedDataPath DerivedData \
            CODE_SIGNING_ALLOWED=NO ENABLE_DEBUG_DYLIB=NO \
            "CURRENT_PROJECT_VERSION=${GITHUB_RUN_NUMBER:-1}.${GITHUB_RUN_ATTEMPT:-1}" "${push_settings[@]}"
        app="DerivedData/Build/Products/$configuration-iphoneos/NextRuntimeProbe.app"
    fi
    python3 - "$app/NextRuntimeProbe" "$mode" <<'PYTHON'
from pathlib import Path
import sys
binary = Path(sys.argv[1]).read_bytes()
assert (b"--inspect-web-interface" in binary) == (sys.argv[2] == "inspection-device"), "Web inspection must be confined to the separate development artifact"
assert (b"--check-private-backup" in binary) == (sys.argv[2] == "inspection-device"), "Backup diagnosis must be confined to the separate development artifact"
assert (b"--check-disposable-restore" in binary) == (sys.argv[2] == "inspection-device"), "Disposable restore must be excluded from Release and Store packages"
assert (b"--check-backup-passwords" in binary) == (sys.argv[2] == "inspection-device"), "Synthetic password diagnostics must be excluded from Release and Store packages"
PYTHON
    lipo "$app/NextRuntimeProbe" -verify_arch arm64
    test -f "$app/Frameworks/Python.framework/Python"
    test -f "$app/staged/frontend/index.html"
    test -s "$app/staged/family_cards.py"
    test -s "$app/SIP-NOTICES.txt"
    lipo "$app/Frameworks/FamilyVoiceCodecs.framework/FamilyVoiceCodecs" -verify_arch arm64
    test -s "$app/staged/LXST/Codecs/Opus.py"
    test -s "$app/staged/LXST/Codecs/Codec2.py"
    for notice in Opus-COPYING Codec2-COPYING audioop-LICENSE; do
        test -s "$app/staged/voice-notices/$notice"
    done
    test -s "$app/PrivacyInfo.xcprivacy"
    plutil -lint "$app/PrivacyInfo.xcprivacy"
    test ! -e "$app/staged/peer.json"
    test ! -e "$app/sip-account.json"
    /usr/libexec/PlistBuddy -c 'Print :UILaunchScreen' "$app/Info.plist" >/dev/null
    /usr/libexec/PlistBuddy -c 'Print :NSMicrophoneUsageDescription' "$app/Info.plist" >/dev/null
    python3 - "$app/Info.plist" <<'PYTHON'
import plistlib, sys
with open(sys.argv[1], 'rb') as stream:
    value = plistlib.load(stream)
assert {'audio', 'voip', 'location'}.issubset(value.get('UIBackgroundModes', [])), 'The actual device app must include its call and opt-in location modes'
PYTHON
    if [[ "$mode" == appstore ]]; then
        python3 "$probe/verify-appstore-archive.py" "$archive" "$family_ios/RuntimeBuild/Next-AppStore-proof.json"
        package="$family_ios/RuntimeBuild/neXt-AppStore-unsigned.xcarchive.zip"
        ditto -c -k --keepParent "$archive" "$package"
        unzip -tq "$package"
        (cd "$family_ios/RuntimeBuild" && shasum -a 256 "$(basename "$package")" > Next-AppStore-SHA256SUMS.txt)
        exit
    fi
    test "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$app/Info.plist")" = org.meshchat.next.ios.runtimeprobe
    mkdir Payload
    ditto "$app" Payload/NextRuntimeProbe.app
    ipa="$family_ios/RuntimeBuild/neXt-iOS-unsigned.ipa"
    if [[ "$mode" == inspection-device ]]; then ipa="$family_ios/RuntimeBuild/neXt-iOS-inspection-unsigned.ipa"; fi
    rm -f -- "$ipa"
    ditto -c -k --keepParent Payload "$ipa"
    unzip -tq "$ipa"
    shasum -a 256 "$ipa"
    exit
fi

# These UI checks require an actual software keyboard. A hosted runner's
# hardware-keyboard attachment can suppress it even when the field is focused.
# Set and verify this only on disposable simulator jobs, never a device build.
defaults write com.apple.iphonesimulator ConnectHardwareKeyboard -bool NO
test "$(defaults read com.apple.iphonesimulator ConnectHardwareKeyboard)" = 0

cp -R "$probe/Tests" .
# The shared wake type is compiled into this test target; do not import the Family app.
sed '/^@testable import FamilyLive$/d' "$family_ios/ContactPhotoTests/FamilyRadioWakeTests.swift" > Tests/FamilyRadioWakeTests.swift
sed '/^@testable import FamilyLive$/d' "$family_ios/ContactPhotoTests/FamilySystemCallTests.swift" > Tests/FamilySystemCallTests.swift
sed '/^@testable import FamilyLive$/d' "$family_ios/ContactPhotoTests/FamilyVoicePlaybackClockTests.swift" > Tests/FamilyVoicePlaybackClockTests.swift
sed '/^@testable import FamilyLive$/d' "$family_ios/ContactPhotoTests/FamilyVoicePCMExchangeTests.swift" > Tests/FamilyVoicePCMExchangeTests.swift
sed '/^@testable import FamilyLive$/d' "$family_ios/ContactPhotoTests/FamilyContactQRRendererTests.swift" > Tests/FamilyContactQRRendererTests.swift
sed '/^@testable import FamilyLive$/d' "$family_ios/ContactPhotoTests/FamilyBluetoothRestorationTests.swift" > Tests/FamilyBluetoothRestorationTests.swift
sed '/^@testable import FamilyLive$/d' "$family_ios/ContactPhotoTests/FamilyRadioInboxTests.swift" > Tests/FamilyRadioInboxTests.swift
FAMILY_STORE_SCREENSHOTS=0 NEXT_STORE_SCREENSHOTS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$scratch/staged" python3 "$family_ios/simulator-peer.py" "$scratch/echo" local-no-drop attachment-echo location-echo nomad-browser require-stamps > "$scratch/echo.log" 2>&1 &
peer_pid=$!
for ((i=0; i<200; i++)); do
    [[ ! -f "$scratch/echo/peer.json" ]] || break
    kill -0 "$peer_pid" 2>/dev/null || { cat "$scratch/echo.log"; exit 1; }
    sleep 0.1
done
[[ -f "$scratch/echo/peer.json" ]] || { cat "$scratch/echo.log"; exit 1; }
cp "$scratch/echo/peer.json" staged/
# Only the test bundle receives the readiness endpoint. The application fixture
# and every device/App Store package remain unchanged.
python3 "$probe/ui-startup-fixture.py" "$scratch/startup-ready" > "$scratch/startup-ready.log" 2>&1 &
startup_fixture_pid=$!
for ((i=0; i<100; i++)); do
    [[ ! -f "$scratch/startup-ready/fixture.json" ]] || break
    kill -0 "$startup_fixture_pid" 2>/dev/null || { cat "$scratch/startup-ready.log"; exit 1; }
    sleep 0.1
done
[[ -f "$scratch/startup-ready/fixture.json" ]] || { cat "$scratch/startup-ready.log"; exit 1; }
python3 - "$scratch/echo/peer.json" "$scratch/startup-ready/fixture.json" Tests/peer.json <<'PYTHON'
import json,sys
from pathlib import Path
peer=json.loads(Path(sys.argv[1]).read_text());ready=json.loads(Path(sys.argv[2]).read_text())
assert peer['host']=='127.0.0.1' and set(ready)=={'startupReadyPort','startupReadyToken'}
Path(sys.argv[3]).write_text(json.dumps({**peer,**ready})+'\n')
PYTHON
python3 "$family_ios/sip-simulator-registrar.py" "$scratch/sip" > "$scratch/sip.log" 2>&1 &
sip_pid=$!
for ((i=0; i<100; i++)); do
    [[ ! -f "$scratch/sip/account.json" ]] || break
    kill -0 "$sip_pid" 2>/dev/null || { cat "$scratch/sip.log"; exit 1; }
    sleep 0.1
done
[[ -f "$scratch/sip/account.json" ]] || { cat "$scratch/sip.log"; exit 1; }
cp "$scratch/sip/account.json" Tests/sip-account.json
for direction in incoming outgoing; do
    python3 "$probe/sip_call_fixture.py" "$scratch/sip-$direction" "$direction" > "$scratch/sip-$direction.log" 2>&1 &
    call_pid=$!
    if [[ "$direction" == incoming ]]; then sip_incoming_pid=$call_pid; else sip_outgoing_pid=$call_pid; fi
    for ((i=0; i<100; i++)); do
        [[ ! -f "$scratch/sip-$direction/account.json" ]] || break
        kill -0 "$call_pid" 2>/dev/null || { cat "$scratch/sip-$direction.log"; exit 1; }
        sleep 0.1
    done
    [[ -f "$scratch/sip-$direction/account.json" ]] || { cat "$scratch/sip-$direction.log"; exit 1; }
    cp "$scratch/sip-$direction/account.json" "Tests/sip-$direction.json"
done


xcodegen generate
mkdir -p "$family_ios/RuntimeBuild/next-results"
result_set="$(mktemp -d "$family_ios/RuntimeBuild/next-results/run.XXXXXXXX")"
python3 - "$scratch/echo/peer.json" "$result_set/message-validation-policy.json" <<'PYTHON'
import json,sys
from pathlib import Path
fixture=json.loads(Path(sys.argv[1]).read_text())
assert fixture['host']=='127.0.0.1'
assert fixture['stampCost']==8 and fixture['requiresValidStamps'] is True and fixture['includesReplyTickets'] is True
Path(sys.argv[2]).write_text(json.dumps({'loopback_only':True,'stamp_cost':8,'valid_stamps_required':True,'reply_tickets_offered':True})+'\n')
PYTHON
# The embedded Python packager selects lib-$ARCHS. Build the host slice only;
# generic simulator destinations otherwise request "arm64 x86_64" as one path.
simulator_arch="$(uname -m)"
case "$simulator_arch" in arm64|x86_64) ;; *) echo "Unsupported simulator host architecture" >&2; exit 1 ;; esac
python3 "$family_ios/build-sip.py" iphonesimulator "$simulator_arch"
xcodebuild build-for-testing -project NextRuntimeProbe.xcodeproj -scheme NextRuntimeProbe \
    -destination 'generic/platform=iOS Simulator' -derivedDataPath DerivedData \
    -parallel-testing-enabled NO \
        -test-timeouts-enabled YES -default-test-execution-time-allowance 600 \
        -maximum-test-execution-time-allowance 900 CODE_SIGN_IDENTITY=- "ARCHS=$simulator_arch" ONLY_ACTIVE_ARCH=YES
python3 "$probe/inspect-simulator-apps.py" DerivedData/Build/Products/Debug-iphonesimulator "$result_set"
test_runs=(DerivedData/Build/Products/*.xctestrun)
[[ ${#test_runs[@]} == 1 && -f "${test_runs[0]}" ]]
native_test_run="$(dirname -- "${test_runs[0]}")/native-models.xctestrun"
python3 "$probe/isolate-native-model-host.py" "${test_runs[0]}" "$native_test_run" "$result_set/native-model-host-proof.json"
native_test_arguments=(-xctestrun "$native_test_run")
case "${NEXT_PROBE_UNIT_ONLY:-false}" in
    true) ;;
    false) ;;
    *) echo "NEXT_PROBE_UNIT_ONLY must be true or false" >&2; exit 2 ;;
esac
# Hosted native tests initialize CPython, WebKit and audio. XCTest must not
# reuse that host during its UI launch handoff. Keep independent real results
# and require both phases. Native and UI hosts use distinct disposable
# containers; UI restart/data-preservation assertions still run unchanged.
run_device_tests() {
    local unit_result="$result_set/$device-native.xcresult"
    local ui_result="$result_set/$device-ui.xcresult"
    failed_result_bundle="$unit_result"
    local native_status=0 export_status=0
    if xcodebuild test-without-building "${native_test_arguments[@]}" \
        -only-testing:NextRuntimeProbeUnitTests \
        -destination "platform=iOS Simulator,arch=$simulator_arch,id=$destination" \
        -resultBundlePath "$unit_result" -parallel-testing-enabled NO \
        -test-timeouts-enabled YES -default-test-execution-time-allowance 600 \
        -maximum-test-execution-time-allowance 900; then
        native_status=0
    else native_status=$?; fi
    # Failed native runs need the same machine-readable original records.
    # Preserve the actual xcodebuild failure; exporting diagnostics is no pass.
    xcrun xcresulttool get test-results summary --path "$unit_result" > "$result_set/$device-native-summary.json" || export_status=$?
    xcrun xcresulttool get test-results tests --path "$unit_result" > "$result_set/$device-native-tests.json" || export_status=$?
    if (( native_status != 0 )); then return "$native_status"; fi
    if (( export_status != 0 )); then return "$export_status"; fi
    if [[ "${NEXT_PROBE_UNIT_ONLY:-false}" == true ]]; then
        cp "$result_set/$device-native-summary.json" "$result_set/$device-summary.json" || return $?
        cp "$result_set/$device-native-tests.json" "$result_set/$device-tests.json" || return $?
        return 0
    fi
    # A reboot alone still left Xcode attaching to a terminated unit-test
    # host on iPad. Use a clean simulator of the same runtime and device type.
    # This never clones/erases app data and never targets a USB device.
    local ui_destination
    ui_destination="$(python3 "$probe/fresh-simulator.py" "$template_destination" "$device")" || return $?
    owned_simulators+=("$ui_destination")
    xcrun simctl shutdown "$destination" || return $?
    destination="$ui_destination"
    python3 "$probe/boot-simulator.py" "$destination" "$result_set/$device-ui-boot.json" || return $?
    # GPS is synthetic only inside this disposable simulator. The UI test
    # explicitly approves the first-use prompt; the checkup never grants it.
    # Keep its timestamp fresh even when the preceding message UI checks are long.
    xcrun simctl install "$destination" DerivedData/Build/Products/Debug-iphonesimulator/NextRuntimeProbe.app || return $?
    # Distinguish normal app startup from XCTest's first launch on a fresh OS.
    # This owned simulator receives no permission grants or profile reset.
    # The app is stopped again before the unchanged XCTest UI sequence.
    python3 "$probe/prepare-simulator-app.py" "$destination" \
        "$result_set/$device-ui-normal-start-proof.json" || return $?
    # Bind the read-only observer to exactly this owned simulator after its normal
    # preflight. It never launches the app or performs an accessibility query.
    python3 - "$destination" "$scratch/startup-ready/binding.json" <<'PYTHON'
import json,subprocess,sys
from pathlib import Path
inventory=json.loads(subprocess.check_output(['xcrun','simctl','list','devices','available','--json']))
container=subprocess.check_output(['xcrun','simctl','get_app_container',sys.argv[1],'org.meshchat.next.ios.runtimeprobe','data'],text=True).strip()
Path(sys.argv[2]).write_text(json.dumps(dict(inventory=inventory,simulator=sys.argv[1],container=container))+'\n')
PYTHON
    # Only the disposable simulator receives this private fixture's public code.
    # The native import test uses Apple's explicit Paste button, never the host's
    # clipboard or a physical device, and must not overwrite the existing contact.
    python3 - "$scratch/echo/peer.json" "$scratch/qr-import-code.txt" <<'PYTHON'
import json, sys
from pathlib import Path
peer = json.loads(Path(sys.argv[1]).read_text())
assert peer['host'] == '127.0.0.1'
Path(sys.argv[2]).write_text('lxmf://' + peer['address'])
PYTHON
    # Keep failures labelled and bounded. A transient CoreSimulator input-service
    # timeout is retried only on this owned simulator. Exact clipboard content
    # is verified by the unchanged real Paste-button test, not by pbpaste.
    python3 "$probe/simulator-input-services.py" "$scratch/startup-ready/binding.json" \
        "$scratch/echo/peer.json" "$result_set/$device-ui-input-services.json" || return $?
    (
        while true; do
            xcrun simctl location "$destination" set 48.7500000,-122.4800000 || exit $?
            sleep 15
        done
    ) > "$result_set/$device-synthetic-location.log" 2>&1 &
    location_pid=$!
    failed_result_bundle="$ui_result"
    # A failed UI case can leave XCTest's app host unusable. Run each unchanged
    # case in its own test invocation, preserving the same simulator/app data.
    # Stop on the first failure rather than turning it into launch-timeout noise.
    local toolbar_options=(--input-peer "$scratch/echo/peer.json")
    if [[ "${NEXT_PROBE_TOOLBAR_DIAGNOSTIC:-false}" == true ]]; then
        toolbar_options+=(--toolbar-diagnostic)
    fi
    if python3 "$probe/run-ui-cases.py" --source "$scratch/Tests/ProbeUITests.swift" \
        --xctestrun "${test_runs[0]}" \
        --destination "platform=iOS Simulator,arch=$simulator_arch,id=$destination" \
        --prefix "$result_set/$device-ui" \
        --input-binding "$scratch/startup-ready/binding.json" "${toolbar_options[@]}"; then
        if [[ "${NEXT_PROBE_TOOLBAR_DIAGNOSTIC:-false}" == true ]]; then
            python3 "$probe/collect-toolbar-diagnostic.py"                 "$scratch/startup-ready/binding.json" "$result_set" "$device"
            exit $?
        fi
    else
        local ui_status=$?
        mkdir -p "$result_set/$device-startup-readiness"
        for proof in "$scratch/startup-ready/"*.json; do
            case "$(basename -- "$proof")" in fixture.json|binding.json) continue ;; esac
            [[ ! -f "$proof" ]] || cp "$proof" "$result_set/$device-startup-readiness/"
        done
        if [[ -s "$result_set/$device-ui-failed-path.txt" ]]; then
            failed_result_bundle="$(cat "$result_set/$device-ui-failed-path.txt")"
        fi
        return "$ui_status"
    fi
    mkdir -p "$result_set/$device-startup-readiness"
    for proof in "$scratch/startup-ready/"*.json; do
        case "$(basename -- "$proof")" in fixture.json|binding.json) continue ;; esac
        [[ ! -f "$proof" ]] || cp "$proof" "$result_set/$device-startup-readiness/"
    done
    python3 "$probe/verify-test-results.py" \
        "$result_set/$device-native-summary.json" "$result_set/$device-native-tests.json" "$scratch/Tests" \
        --ui-summary "$result_set/$device-ui-summary.json" --ui-tree "$result_set/$device-ui-tests.json" \
        --write-prefix "$result_set/$device" > "$result_set/$device-phase-proof.json" || return $?
}

sip_expected=0
for device in "${simulator_families[@]}"; do
    sip_expected=$((sip_expected + 1))
    destination="$(xcrun simctl list devices available --json | python3 -c '
import json, sys
family = sys.argv[1] + " "
phone_class = sys.argv[2]
devices = json.load(sys.stdin)["devices"]
for runtime in sorted(devices, key=lambda k: tuple(int(v) for v in k.split("iOS-")[-1].split("-"))
                      if "iOS-" in k else (), reverse=True):
    matches = [row["udid"] for row in devices[runtime]
               if row["name"].startswith(family)
               and (phone_class != "large" or row["name"].endswith("Pro Max"))]
    if matches:
        print(matches[0])
        break
else:
    raise SystemExit(f"No {family.strip()} simulator available")
' "$device" "${NEXT_PROBE_PHONE_CLASS:-default}")"
    # Hosted devices can hang migrating old template data before any test runs.
    # Use a fresh simulator; preserve the original template for the UI sibling.
    template_destination="$destination"
    destination="$(python3 "$probe/fresh-simulator.py" "$template_destination" "$device" native)"
    owned_simulators+=("$destination")
    python3 "$probe/boot-simulator.py" "$destination" "$result_set/$device-native-boot.json"
    if run_device_tests; then
        if [[ -f "$scratch/sip/observed.json" ]]; then cp "$scratch/sip/observed.json" "$result_set/$device-sip-observed.json"; fi
        proof_arguments=("$result_set/$device-summary.json" "$result_set/$device-tests.json" "$scratch/Tests")
        if [[ "${NEXT_PROBE_UNIT_ONLY:-false}" == true ]]; then proof_arguments+=(--unit-only); fi
        python3 "$probe/verify-test-results.py" "${proof_arguments[@]}" > "$result_set/$device-proof.json"
        cat "$result_set/$device-proof.json"
        python3 - "$scratch/sip/observed.json" "$result_set/$device-sip-proof.json" "$sip_expected" <<'PYTHON'
import json, sys
from pathlib import Path
value=json.loads(Path(sys.argv[1]).read_text())
assert value.get("authenticated") is True and value.get("unregistered") is True and value.get("host")=="127.0.0.1", "The native app did not authenticate and unregister"
assert value.get("registrations",0)>=int(sys.argv[3]) and value.get("unregistrations",0)>=int(sys.argv[3]), "A simulator reused a previous account proof"
Path(sys.argv[2]).write_text(json.dumps(value,sort_keys=True)+"\n")
PYTHON
        for direction in incoming outgoing; do
            cp "$scratch/sip-$direction/observed.json" "$result_set/$device-sip-$direction-observed.json"
            python3 - "$result_set/$device-sip-$direction-observed.json" "$result_set/$device-sip-$direction-proof.json" "$sip_expected" <<'PYTHON'
import json,sys
from pathlib import Path
value=json.loads(Path(sys.argv[1]).read_text())
assert value.get("authenticated") is True and value.get("bound_local_interface") is True
if value.get("mode")=="incoming":
    assert value.get("host")=="127.0.0.1" and value.get("scope")=="loopback"
else:
    assert value.get("scope")=="local-interface" and value.get("host")!="127.0.0.1"
for field in ("registrations","unregistrations","completed_calls"):
    assert value.get(field,0)>=int(sys.argv[3]), "Native SIP direction lacks fresh wire proof: "+field
Path(sys.argv[2]).write_text(json.dumps(value,sort_keys=True)+"\n")
PYTHON
        done
        # Release the previous simulator before testing the other device family.
        xcrun simctl shutdown "$destination" || true
    else
        next_probe_exit=$?
        # These bundles use only fresh synthetic simulator profiles. Export
        # every synthetic test's recording as well as its issue text, preserving
        # the actual test exit code even if diagnostic extraction fails.
        if [[ -d "$failed_result_bundle" ]]; then
            xcrun xcresulttool export attachments --path "$failed_result_bundle" \
                --output-path "$result_set/activity-$device" \
                || echo "Synthetic activity export unavailable; the original test failure is retained"
        fi
        xcrun simctl spawn "$destination" log show --style compact --last 45m \
            --predicate 'process == "NextRuntimeProbe" OR process == "SpringBoard" OR process == "runningboardd"' \
            > "$result_set/$device-launch-system.log" 2>&1 || true
        # Retain the app's bounded, content-free structural renderer report
        # before deleting this fresh synthetic simulator. No database, private
        # key, message body, URL or contact data is copied into CI artifacts.
        next_synthetic_data=$(xcrun simctl get_app_container "$destination" \
            org.meshchat.next.ios.runtimeprobe data 2>/dev/null) || next_synthetic_data=""
        if [[ -n "$next_synthetic_data" && -f "$next_synthetic_data/Library/Application Support/next-native-panel-state.json" ]]; then
            cp "$next_synthetic_data/Library/Application Support/next-native-panel-state.json"                 "$result_set/$device-native-panel-state.json"
        fi
        if [[ -n "$next_synthetic_data" && -f "$next_synthetic_data/Library/Application Support/next-interface-state.json" ]]; then
            python3 "$probe/collect-interface-report.py" \
                "$next_synthetic_data/Library/Application Support/next-interface-state.json" \
                "$result_set/$device-interface-state.json" \
                || echo "Structural report unavailable; the original test failure is retained"
        fi
        # Distinguish a missing encrypted export from a blank system picker.
        # Only sizes/existence are retained; no backup contents or paths leave
        # this fresh disposable simulator.
        if [[ -n "$next_synthetic_data" ]]; then
            python3 "$probe/collect-backup-cache-report.py" "$next_synthetic_data" \
                "$result_set/$device-backup-cache-state.json" \
                || echo "Backup cache metadata unavailable; the original test failure is retained"
        fi
        mkdir -p "$result_set/crashes-$device"
        for report in "$HOME/Library/Logs/DiagnosticReports/"NextRuntimeProbe*.ips \
                      "$HOME/Library/Logs/DiagnosticReports/"NextRuntimeProbe*.crash; do
            if [[ -f "$report" ]]; then cp "$report" "$result_set/crashes-$device/"; fi
        done
        for app_name in NextRuntimeProbe NextRuntimeProbeUITests-Runner; do
            bundle="DerivedData/Build/Products/Debug-iphonesimulator/$app_name.app"
            if [[ -d "$bundle" ]]; then
                codesign -d --entitlements :- "$bundle" > "$result_set/$app_name-entitlements.plist" 2> "$result_set/$app_name-codesign.log" || true
            fi
        done
        if [[ -f "$scratch/sip/observed.json" ]]; then cp "$scratch/sip/observed.json" "$result_set/$device-sip-observed.json"; fi
        for direction in incoming outgoing; do
            if [[ -f "$scratch/sip-$direction/observed.json" ]]; then
                cp "$scratch/sip-$direction/observed.json" "$result_set/$device-sip-$direction-observed.json"
            fi
        done
        for direction in incoming outgoing; do
            if [[ -f "$scratch/sip-$direction.log" ]]; then
                cp "$scratch/sip-$direction.log" "$result_set/$device-sip-$direction-fixture.log"
            fi
        done
        cp "$scratch/echo.log" "$result_set/echo.log"
        cat "$scratch/echo.log"
        exit "$next_probe_exit"
    fi
done

for device in "${simulator_families[@]}"; do test -s "$result_set/$device-proof.json"; done
