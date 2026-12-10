# Family iOS / Android verification status

Updated December 10, 2026. Detailed dated results and earlier build scopes are
preserved in [the verification history](FEATURE-PARITY-HISTORY-20261210.md).

## Current builds

Public Family Android is **0.6.35 / code 49**. Its GitHub and Play closed-test
packages and updater selections are verified. Play production access is still
pending; see [public-launch readiness](../docs/RELEASE_READINESS.md).

The separate iPad **Family Mailbox Test 777.1 / 0.6.35** is installed alongside
regular Family **47.6**. The normal suites passed 212 actual records and the
Store suites passed 312. All six original Store screenshots were reviewed.
The preserving upgrade and actual Photos/Files attachment trial passed with
regular Family and neXt data intact.

The new **830.1** candidate at `96f285a` adds explicit location acquisition
status and a bounded private recovery log. Both normal and App Store archives
compiled and passed native-library/resource integrity verification. The new
log implementation is present in both native binaries. The candidate's two
live simulator suites require **234 actual cases**, including twelve new
native checks on each device; those suites are still running. New Store
verification remains required. This candidate has not been installed.

[777 complete normal checks](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48505584265)
· [830 archives](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48608862215)
· [new live checks](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48608870220)

## Current physical checks

On 777.1, private LoRa messages passed both ways with the confirmed RNode route
and verified signatures/receipts. The trial preserved the original seven
contacts, 44 messages, identity, radio profiles, TCP peers and location policy;
only two labelled private test texts were added. The checked regular Family
and neXt state, identities and preferences remained byte-identical.

Explicit Stop and automatic 15-minute sharing expiry passed. **No fresh
location reached the private receiver in that trial**, and no locked-location
window was started. Those control results do not establish location delivery.
Both radios later timed out after the app returned through startup; the cause
is not yet established. The candidate provides clearer acquisition state and
private connection/process markers for this investigation.

Cleanup restored sharing and background sharing to off, closed the test app,
stopped the owned radio receiver and resumed the Android 9's regular Family
service. No pairing or saved radio setting was changed.

## Feature coverage

| Area | Present and tested | Remaining verification |
| --- | --- | --- |
| Guardian setup and approved contacts | Password controls, nickname, service addresses, QR camera/image import, discovery and contact-photo controls have native and backend tests. Actual iPad photo persistence passed. | Remaining physical OS prompt, camera and contact-editor matrix. |
| Messaging and attachments | Automatic/manual transport, fallback, signed Reticulum delivery, MeshCore handling, files/photos and native export are integrated. Actual iPad private attachment preparation and signed exchange passed on 777.1. | Current incoming MeshCore, interruption/fallback and real Wi-Fi handover. |
| RNode and MeshCore | Bluetooth selection, pairing help, reconnect lifecycle, battery reads and private delivery are implemented. Current awake LoRa passed both ways. Earlier locked-radio alerts retain their exact build scopes in the history. | Current power-cycle reconnect, locked incoming, alert opening and physical iPhone. |
| SIP and Reticulum calls | Approved caller checks, Automatic/manual routing, native call controls, audio routes and signalling tests are implemented. Earlier separate iPad ↔ 9 SIP speech passed both ways. | Current-build speech/echo, headset/interruption, reconnect and locked incoming. |
| Family map and location | Offline regions/downloads/imports, point ages, approved recipients, optional background sharing, expiry and Stop are implemented. Current Stop/expiry passed. | Diagnose the current missing fresh location, then prove locked delivery, expiry silence and restored settings. |
| Rooms and Relay Chat | GitHub builds retain approved rooms, discovery/QR and participant labels. Store distributions exclude rooms and Relay Chat as directed. | Current GitHub physical-room controls; verify Store restrictions on each new Store candidate. |
| Mailbox and push | Reconnect, native inbox signalling, opt-in enrollment, signed hints/routes and mock provider checks exist. | Real Apple push tokens, deployed provider and reliable suspended notifications. |
| Recovery and distribution | Same-account preserving upgrades, setup/recovery guidance and unsigned Store archives exist. | Physical iPhone, current device reliability matrix, production signing, TestFlight and App Store review. |

The private recovery log stores at most 32 typed state changes and 64 KiB.
It contains connection flags, acquisition status, error categories and times;
it cannot contain message bodies, coordinates, contact names, keys or arbitrary
error descriptions. It stays in the app's private storage and is not uploaded
automatically.

Regular Family remains intact. Apple enrollment stays on hold. See the
[iPhone/iPad guide](../docs/IOS_SETUP_AND_RECOVERY.md) for setup and recovery,
and [release readiness](../docs/RELEASE_READINESS.md) for distribution gates.
