# neXt iOS verification status

Updated December 10, 2026. Implemented features, passing checks and remaining
release requirements are distinguished below. Earlier exact build results are
preserved in [the verification history](NEXT_FEATURE_PARITY-HISTORY-20261210.md).

## Installed preview and development candidate

The separate iPad preview remains **819.1 / 0.1.44**. Its three complete display
suites passed **1,398 actual cases**: 445 native and 21 interface cases each.
Normal, inspection and App Store archives passed integrity checks. Its
same-account upgrade preserved all 6,313 files checked at that upgrade. Actual
iPad messaging, readable keyboard/composer, the bell and own contact QR passed.
Regular Family **47.6** remains intact.

The development candidate adds RNX, RNS FileSync, repository sharing and the
message forwarder. The three **855.1** archives passed integrity verification
before the forwarder was added. Simulator failure originals are retained:
multiline tool-card labels, simulator launch/readiness limits and earlier input
or startup-observer failures. The label repair preserves every interface check;
an Apple Silicon comparison keeps the same readiness and test requirements.

The forwarder changes application inputs and requires three fresh archives and
**1,413 actual passing cases**: 446 native and 25 interface cases on compact
iPhone, large iPhone and iPad. Complete current qualification is pending.
This candidate has not been installed or publicly released.

[819 complete checks](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48555217569)
· [839 archives](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48628103381)
· [current native workflows](https://github.com/HK1200/Meshchat-neXt-Family/actions/workflows/ios-preview.yml)

## Feature coverage

| Area | Implemented and verified | Remaining physical or integration checks |
| --- | --- | --- |
| Reticulum messages, signed replies and history | Actual 819.1 exchanges with Android 9 and two native cost-8 replies passed. Complete interface suites cover signed replies and cold-start history. | Physical iPhone, prolonged outage and Wi-Fi/cellular handover. The device exchange did not establish a specific TCP or radio route. |
| Contacts, QR, discovery, profile and appearance | Native/backend tests cover imports, QR, saved profile/theme and drafts. The owner confirmed a clear physical iPad QR. | Current camera/image selection and phone-specific controls. |
| Attachments, photos and voice notes | Limits, signed recovery, native preparation and encrypted Files backup/restore have complete simulator checks. Earlier physical transfers retain their recorded build scope. | Current physical Photos/Files/camera, microphone recording and disposable-profile restore. |
| Conversations and blocking | Organization, deletion/restart/fresh reply and blocking passed runtime and complete interface journeys. | Current physical editor gestures and optional transport-level blocking controls. |
| TCP peers and announces | Individual peer controls, saved settings and startup/hourly announces are implemented and tested. | Real handover, extended outages and provider failover. |
| RNode and MeshCore | Both Bluetooth bridges, battery reads, messaging and multipart receipts are implemented. Earlier physical and locked-radio results retain their exact build scopes. | Current power-cycle reconnect, notification opening, radio delivery and physical iPhone. |
| Calls | SIP/Reticulum calling, routing, call controls and CallKit are implemented. Actual 819.1 private Reticulum calls passed native capture/playback counters, four profiles and hangup. | Two-device speech/echo, headset/interruption and locked incoming calls. Counters do not establish subjective audio quality. |
| Maps and private location | Offline regions, downloads/imports, point age, recipient controls, expiry and Stop are implemented. | Current locked delivery, expiry silence, import/export controls and handover. |
| Relay Chat and Nomad | Relay joins/rejoins, private round trips, page/file loading, hosting, cache and crawler controls have runtime checks. | Current physical controls, long outages and slow-radio transfers. |
| RNCP, RNSh and diagnostics | File transfer, authenticated remote terminal and local/remote read-only diagnostics are integrated. | Current physical controls, interruption recovery and slow links. |
| RNX client | Standard authenticated command/result exchange, bounded output, cancellation, history and no replay passed local checks. No local shell listener is offered on iOS. | Complete candidate qualification, preserving upgrade and actual RNX controls. |
| RNS FileSync | The unchanged pinned upstream protocol passed exact-byte segmented exchanges in both directions. Protected-server checks cover capability, CSRF, origin, path confinement, 64 MiB streaming and failed replacement. Related backend and JavaScript checks passed. | Complete current native suites and physical Start/Stop, file selection and export. |
| Repository | Explicit Start/Stop and chosen-file sharing are wired into the real app server. Local checks passed 256 MiB streaming, exact failed-replacement preservation, access controls, shutdown and repeated requests without descriptor growth. The listener starts off. | Fresh archives, the new complete native journey and actual iPad controls. No device install is claimed. |
| Message forwarder | Saved rules, sender filters, verified alias replies, ordinary inbox preservation, signed restart recovery, files/photos and committed interface saves passed local checks. A real protected-server crash/restart test verified both signatures and exact bytes; disabling its rule closes the alias links and preserves ordinary messaging. | Fresh archives, complete native interface suites, physical controls and radio/background forwarding. |
| Mailbox and alerts | Offline recovery, signed hints/routes, provider mocks and native enrollment/cancellation are implemented. | Real APNs/PushKit tokens, deployed provider, suspended retrieval and alert taps. Personal signing and mocks do not establish Apple push delivery. |
| Permissions and recovery | First-run/checkup, encrypted backup and native Files cancellation/restore have complete simulator checks. The owner saved an actual iPad backup. | Remaining OS prompts, disposable-profile restore and physical iPhone. |

Bots still lack dedicated iOS runtime support. Full desktop parity and public
Apple readiness are not claimed.

## Release requirements

Apple enrollment stays on hold. Neither iOS app is publicly released. Physical
iPhone qualification, production signing, deployed push, TestFlight and App
Store review remain required. Fully suspended SIP incoming calls also need a
verified compatible provider wake path; Reticulum call alerts do not wake SIP.

See [release readiness](../docs/RELEASE_READINESS.md) and
[iPhone/iPad setup and recovery](../docs/IOS_SETUP_AND_RECOVERY.md).
