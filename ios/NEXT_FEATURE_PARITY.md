# neXt iOS verification status

Updated December 14, 2026. Implemented features, passing checks and remaining
release requirements are distinguished below. Earlier exact build results are
preserved in [the verification history](NEXT_FEATURE_PARITY-HISTORY-20261210.md).

## Current candidate and device coverage

The 0.1.46 frontend passed local staging for the development preview and
the App Store configuration. On private loopback connections, the iOS File
Sync adapter exchanged segmented files in both directions with the staged
0.1.46 and public 0.1.44 backends. The received bytes matched the originals.
The tests also checked access controls, stopping and reopening File Sync.
Simulator and device results for this version are pending. No physical iPhone
was available.

The separate iPad preview reached **997.1 / 0.1.44**. Four short private calls
used both call directions and each starting order after a cold launch.
Playback counters recorded zero drops and zero underruns. Speech quality,
headset interruptions and locked incoming calls remain unverified.

On 991.1 a tap on a local alert after locking the iPad opened the intended
private conversation. The earlier 985.1 alert did not appear. The local alert
check does not establish APNs, PushKit or fully suspended delivery. MeshCore
reception on 997.1 remains unresolved after a restart. The Android one-hop
RNode exchange used a different radio.

## Earlier iPad build 977.1

The separate iPad preview was **977.1 / 0.1.44**. Its upgrade preserved
all 8,365 checked files. Normal launch, Home and return, and three cold
starts retained two contacts, 15 messages, four peers and the same identity.
The corresponding iOS source passed 1,431 simulator cases across two iPhone
sizes and iPad. Both unsigned archives passed independent verification.

The iPad displayed a fixed RNX reply, imported and read a local File Sync
file, served five bundled files over loopback, added and removed a disabled
forwarding rule and displayed five bot templates. Live forwarding, bot
recovery and interrupted transfers still need device tests.

## Earlier iPad build 948.1

The previous separate iPad preview was **948.1 / 0.1.44**. All **1,425 actual cases**
passed: 449 native and all 26 interface cases on each of compact iPhone, large
iPhone and iPad. The three normal, inspection and unsigned App Store archives
passed integrity verification. Archive source `5dfb000` and qualifying source
`28cfefa` have identical application inputs; only test/host files differ.
Earlier failed attempts and their originals remain retained.

The same-account 819.1 → 948.1 upgrade preserved all **3,805 checked saved
files across all three apps**, with the same signing team/certificate.
Regular Family **47.6** and Family Mailbox Test **920.1** remain intact.
Normal startup and three cold restarts on the actual iPad retained the visible
interface, identity, two contacts, 13 original messages and four saved peers.

A private LAN Reticulum exchange verified signed outgoing/incoming messages,
delivery receipts and exact **256 KiB file/PNG** bytes. Both labelled messages
survived all restarts. The received photo rendered in the actual conversation
and the received file opened in the native attachment preview. The temporary
runtime connection was removed and native saved peer settings stayed unchanged.
This is an awake private TCP test, not a locked/suspended or radio delivery test.

The qualified build includes RNX, RNS FileSync, repository sharing, forwarding
and native bundled bots. Their complete native interface journeys have now
passed. See the 977.1 device results above.
Neither iOS app is publicly released.

[948.1 archives](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48912151776)
· [Compact phone](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48957037520)
· [iPad](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48957040604)
· [Large phone](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48957043266)

## Feature coverage

| Area | Implemented and verified | Remaining physical or integration checks |
| --- | --- | --- |
| Reticulum messages, signed replies and history | Actual 948.1 private LAN signed file/photo/reply exchange, preserved history and three cold restarts passed. Complete interface suites retain standard cost-8 signed replies. | Prolonged outage and Wi-Fi/cellular handover. The 948.1 exchange establishes a private LAN TCP route; radio attribution still needs its own test. |
| Contacts, QR, discovery, profile and appearance | Native/backend tests cover imports, QR, saved profile/theme and drafts. The owner confirmed a clear physical iPad QR. | Current camera/image selection on iPad and phone layouts in the simulator. |
| Attachments, photos and voice notes | Limits, signed recovery, native preparation and encrypted Files backup/restore have complete simulator checks. Actual 948.1 received file/photo bytes, rendered photo and native attachment preview passed. | Current physical Photos/Files/camera, microphone recording and disposable-profile restore. |
| Conversations and blocking | Organization, deletion/restart/fresh reply and blocking passed runtime and complete interface journeys. | Current physical editor gestures and optional transport-level blocking controls. |
| TCP peers and announces | Individual peer controls, saved settings and startup/hourly announces are implemented and tested. | Real handover, extended outages and provider failover. |
| RNode and MeshCore | Both Bluetooth bridges, battery reads, messaging and multipart receipts are implemented. Earlier physical and locked-radio results retain their exact build scopes. | Current power-cycle reconnect, notification opening and radio delivery. |
| Calls | SIP/Reticulum calling, routing, call controls and CallKit are implemented. Actual 819.1 private Reticulum calls passed native capture/playback counters, four profiles and hangup. | Two-device speech/echo, headset/interruption and locked incoming calls. Counters do not establish subjective audio quality. |
| Maps and private location | Offline regions, downloads/imports, point age, recipient controls, expiry and Stop are implemented. | Current locked delivery, expiry silence, import/export controls and handover. |
| Relay Chat and Nomad | Relay joins/rejoins, private round trips, page/file loading, hosting, cache and crawler controls have runtime checks. | Current physical controls, long outages and slow-radio transfers. |
| RNCP, RNSh and diagnostics | File transfer, authenticated remote terminal and local/remote read-only diagnostics are integrated. | Current physical controls, interruption recovery and slow links. |
| RNX client | Standard authenticated command/result exchange, bounded output, cancellation, history and no replay passed local checks. No local shell listener is offered on iOS. | Live exchange and interruption recovery on iPad. |
| RNS FileSync | The unchanged pinned upstream protocol passed exact-byte segmented exchanges in both directions. Protected-server checks cover capability, CSRF, origin, path confinement, 64 MiB streaming and failed replacement. Related backend and JavaScript checks passed. | Physical Start/Stop, file selection and export. |
| Repository | Explicit Start/Stop and chosen-file sharing are wired into the real app server. Local checks passed 256 MiB streaming, exact failed-replacement preservation, access controls, shutdown and repeated requests without descriptor growth. The listener starts off. | Chosen-file sharing and interruption recovery on iPad. |
| Message forwarder | Saved rules, sender filters, verified alias replies, ordinary inbox preservation, signed restart recovery, files/photos and committed interface saves passed local checks. A real protected-server crash/restart test verified both signatures and exact bytes; disabling its rule closes the alias links and preserves ordinary messaging. | Physical controls and radio/background forwarding. |
| Native bots | Bundled Echo/Notes/Reminders/custom templates, independent identities, protected lifecycle APIs and mailbox inheritance are integrated. Actual signed template replies, two identified Relay Chat round trips, twelve clean stop/start cycles, ordinary inbox preservation and both browser viewports passed. Upstream notices are retained; desktop cogs are not downloaded. | Physical controls and pause/recovery behavior. iOS may pause bot hosting and reminders while suspended. |
| Mailbox and alerts | Offline recovery, signed hints/routes, provider mocks and native enrollment/cancellation are implemented. | Real APNs/PushKit tokens, deployed provider, suspended retrieval and remote alert taps. Personal signing and mocks do not establish Apple push delivery. |
| Permissions and recovery | First-run/checkup, encrypted backup and native Files cancellation/restore have complete simulator checks. The owner saved an actual iPad backup. | Remaining OS prompts and disposable-profile restore. |

Full desktop parity and public Apple readiness are not claimed. Native bot
hosting and complete native UI qualification have passed; physical qualification
remains required.

## Release requirements

Apple enrollment stays on hold. Neither iOS app is publicly released. iPhone
coverage is simulator-only. Physical iPhone testing is optional for release.
Identify the physical iPad and simulator results separately in release notes.
Production signing, deployed push, TestFlight and App Store review remain
required. Fully suspended SIP incoming calls also need a
verified compatible provider wake path; Reticulum call alerts do not wake SIP.

See [release readiness](../docs/RELEASE_READINESS.md) and
[iPhone/iPad setup and recovery](../docs/IOS_SETUP_AND_RECOVERY.md).
