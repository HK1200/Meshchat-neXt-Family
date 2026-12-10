# neXt iOS verification status

Updated December 10, 2026. This distinguishes implemented features, actual
passing tests and outstanding release checks. The dated investigation records
are preserved in [the verification history](NEXT_FEATURE_PARITY-HISTORY-20261210.md).

## Installed and candidate builds

The separate iPad preview is **819.1 / 0.1.44**. Its complete compact-iPhone,
large-iPhone and iPad suites passed **1,398 actual cases**: 445 native and 21
interface cases on each display. Its normal, inspection and App Store archives
passed integrity verification. The normal same-account upgrade preserved all
6,313 checked saved files, including both Family installs. The actual iPad
conversation and software-keyboard composer were readable; the bell and own
contact QR opened with one ordinary tap.

The **823.1** candidate adds an authenticated standard RNX remote client. Its
normal, inspection and App Store archives passed native/runtime integrity
checks. The application was built from `a5f54a0`; test-only `5073b98` corrects
the observed More-button label without changing any application, runtime,
dependency or archive input. The replacement complete simulator runs require
**1,401 actual passing cases**: 445 native and 22 interface cases per display.
The `5073b98` iPad run exposed another icon-prefixed RNX tool-card lookup,
and its large-phone run stopped at simulator clipboard setup before any UI
journey. Both failed originals are retained. The complete `6a30e14` control and
runner audit keeps all 1,401 required records; its reruns are queued. The
candidate is not installed or qualified for public release.

[819 qualification](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48555217569)
· [823 archives](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48587551998)
· [candidate compact phone](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48616554617)
· [candidate large phone](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48616565498)
· [candidate iPad](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48616559944)

## Feature coverage

| Area | Implemented and verified | Remaining physical or integration checks |
| --- | --- | --- |
| Reticulum messages, signed replies and history | Actual 819.1 ↔ Android 9 messages and two native cost-8 replies passed with original data preserved. Complete interface suites cover signed replies and cold-start history. | Physical iPhone, prolonged outage and real Wi-Fi/cellular handover. The device exchange did not establish a particular TCP or radio route. |
| Contacts, QR, discovery, profile and appearance | Complete native/interface checks cover QR decoding, approved data import, saved profile/theme and drafts. The owner confirmed a clear iPad QR. | Physical camera/image selection and phone-specific controls. |
| Files, photos and voice notes | File limits, signed attachment recovery, native preparation and full encrypted Files backup/restore journeys passed in the simulator suites. Earlier exact-byte physical transfer results retain their recorded build scope. | Current physical Photos/Files/camera, microphone recording, sharing and restore controls. |
| Conversation organization and peer blocking | Pin/move/import/export, deletion/restart/fresh reply and local blocking have passing protected runtime checks and complete interface journeys. | Current physical editor gestures and optional transport-level blocking controls. |
| Individual TCP peers and announcements | Four independent peers, editing/toggling/add/remove, saved settings and startup/hourly announces are implemented and tested. | Real handover, extended outages and provider failover. |
| RNode and MeshCore | Both Bluetooth bridges, battery reporting, approved messaging and multipart receipts are implemented. Earlier real-radio and locked-message results remain in the history with their exact build scope. | Current-build incoming/outgoing, power-cycle reconnect and notification-opening matrix; physical iPhone. |
| Calls | Native SIP and Reticulum calling, routing, answer/mute/hangup and CallKit integration exist. Actual 819.1 private Reticulum calls passed capture/playback counters, all four quality profiles and hangup. | Current two-device speech/echo, headset and interruption checks. Native counters do not establish subjective audio quality or locked incoming calls. |
| Maps and private location | Offline regions, downloads/imports, map points/age, recipient controls, expiry and Stop are implemented. Earlier locked-location results remain explicitly scoped in the history. | Current-build locked sharing, expiry/Stop, radio and MeshCore delivery, map import/export controls and handover. |
| Relay Chat and Nomad | Relay joins/rejoins and private round trips, page/file loading, static hosting, cache and crawler controls have runtime tests. | Current physical controls, long outages and slow-radio transfers. |
| RNCP, RNSh and diagnostics | Bounded file transfer, authenticated remote terminal and read-only local/remote Reticulum diagnostics are integrated. | Current physical controls, interruption recovery and slower links. |
| RNX client | Standard authenticated command/result exchange, bounded output, cancellation, history and no replay have passing local tests. The new complete native UI journey is running. | Candidate qualification, preserving iPad upgrade and actual RNX controls. No local shell listener is offered on iOS. |
| Mailbox and alerts | Offline recovery, signed hints, recipient routes, provider mocks and native registration/cancellation are implemented. | Real APNs/PushKit tokens, deployed provider, suspended retrieval and alert taps. Personal signing and mock tests do not establish Apple push delivery. |
| Permissions and recovery | First-run/checkup, encrypted backup and native Files cancellation/restore have complete simulator checks. The owner saved an actual iPad backup. | Remaining physical OS prompts, real restore using a disposable profile and physical iPhone. |

RNS FileSync is now implemented in development source using the unchanged
protocol in the pinned neXt 0.1.44 wheel. An authenticated private peer exchanged
exact file bytes both ways, including segmented resources. The actual protected
app server passed capability, CSRF, origin, import/export and path-confinement
checks. The 156 related backend regressions and four JavaScript export checks
passed. The new native policy and complete FileSync Start/Stop/files/restart
journey still require Xcode and physical verification. No FileSync candidate
has been installed or publicly released.

The shared desktop interface still contains bots, the message forwarder and
repository-server entries without dedicated iOS runtime support. Those remain
implementation gaps; full desktop feature parity is not claimed.

## Release gates

Regular Family **47.6** remains intact; Apple enrollment is on hold. Neither
neXt iOS nor Family iOS is publicly released. Actual iPhone qualification,
production Apple signing, deployed push, TestFlight and App Store review remain
required. Fully suspended SIP incoming calls also need a verified compatible
provider wake path; the signed Reticulum call-alert route does not wake SIP.

See [public-launch readiness](../docs/RELEASE_READINESS.md) and
[iPhone/iPad setup and recovery](../docs/IOS_SETUP_AND_RECOVERY.md).
