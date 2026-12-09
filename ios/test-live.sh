#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
mode="${2:-local}"
case "$mode" in
    local|rmap) ;;
    *) echo "Usage: bash ios/test-live.sh iPhone|iPad [local|rmap]" >&2; exit 2 ;;
esac
bash prepare-live.sh

run="$(mktemp -d "$PWD/RuntimeBuild/simulator-test.XXXXXXXX")"
peer_pid=
device_family="${1:-unknown}"
cleanup() {
    python3 "$PWD/stop-test-processes.py" --parent "$$" "$peer_pid" || true
    # Retain synthetic-only peer events beside XCTest results so an inbox/UI
    # failure can be distinguished from a missing network delivery.
    mkdir -p "$PWD/RuntimeBuild/results"
    if [[ -f "$run/peer.log" && ! -L "$run/peer.log" ]]; then
        cp -- "$run/peer.log" "$PWD/RuntimeBuild/results/peer-${device_family}.log"
    fi
    rm -f -- "$PWD/RuntimeBuild/test-peer.json"
    rm -rf -- "$run"
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT
# Keep synthetic peer events outside the temporary run even if the CI job is
# cancelled before its EXIT trap can finish.
mkdir -p "$PWD/RuntimeBuild/results"
peer_log="$PWD/RuntimeBuild/results/peer-${device_family}.log"
# Match an ordinary neXt receiver on the private network: require proof of
# work for the first message and offer a signed reply ticket for later sends.
# Public RMAP probing keeps its existing opt-in behavior and cannot use this
# loopback-only fixture policy.
peer_arguments=("$run/hub" "$mode")
if [[ "$mode" == local ]]; then
    # Native attachment actions use a signed synthetic file/image reply. Keep
    # public and Store screenshot fixtures free of this extra test content.
    attachment_mode=""
    if [[ "${FAMILY_STORE_SCREENSHOTS:-0}" != 1 ]]; then attachment_mode="attachment-echo"; fi
    peer_arguments+=("$attachment_mode" "" "" "require-stamps")
fi
PYTHONPATH="$PWD/RuntimeBuild/staged" python3 -u -S simulator-peer.py "${peer_arguments[@]}" > "$peer_log" 2>&1 &
ln -s -- "$peer_log" "$run/peer.log"
peer_pid=$!
for ((i=0; i<300; i++)); do
    if [[ -f "$run/hub/peer.json" ]]; then break; fi
    if ! kill -0 "$peer_pid" 2>/dev/null; then cat "$run/peer.log"; exit 1; fi
    sleep 0.1
done
test -f "$run/hub/peer.json" || { cat "$run/peer.log"; exit 1; }
cp -- "$run/hub/peer.json" RuntimeBuild/test-peer.json
if [[ "$mode" == local ]]; then
    python3 - "$run/hub/peer.json" "$PWD/RuntimeBuild/results/peer-${device_family}-validation-policy.json" <<'PYTHON'
import json, sys
from pathlib import Path
peer = json.loads(Path(sys.argv[1]).read_text())
assert peer['host'] == '127.0.0.1'
assert peer['stampCost'] == 8 and peer['requiresValidStamps'] is True and peer['includesReplyTickets'] is True
Path(sys.argv[2]).write_text(json.dumps({'loopback_only': True, 'stamp_cost': 8,
    'valid_stamps_required': True, 'reply_tickets_offered': True}) + '\n')
PYTHON
fi
bash test-preview.sh "${1:-}" FamilyLive || { cat "$run/peer.log"; exit 1; }
