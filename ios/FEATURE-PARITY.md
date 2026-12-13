# Family iOS / Android verification status

Updated December 12, 2026. Earlier dated results and build scopes are preserved
in [the verification history](FEATURE-PARITY-HISTORY-20261210.md).

## Current builds

Public Android is **0.6.35 / code 49**. GitHub/Play closed-test packages and the
regular updater are verified. Play production access remains pending.

The separate iPad **Family Mailbox Test 920.1 / 0.6.35** is installed alongside
regular Family **47.6** and neXt **977.1**. Both 920.1 normal and Store archives
passed independent integrity verification. All **622 actual records** passed:
125 normal native/interface cases on each of iPhone and iPad, plus 124 Store
cases on each of compact iPhone, large iPhone and iPad. All six original Store
images were visually reviewed. Hosted jobs that never acquired a runner were
retried; their original attempt records are retained.

The same-account 864.1 → 920.1 upgrade retained its signing team/certificate and
all **3,798 checked saved files byte-for-byte** before the manual app checks.
Regular Family and neXt kept their versions and data during that upgrade. A
subsequent neXt-only upgrade from 948.1 to 977.1 preserved all 8,365
checked files across all three apps. See [neXt verification](NEXT_FEATURE_PARITY.md). Remaining physical
checks and Apple distribution are still outstanding; older hardware results
retain their recorded build scopes.

[920 archives](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48847780334)
· [complete normal checks](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48847798843)
· [complete Store checks](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48847804187)

## Current physical checks

On 830.1, the 9's regular Family was found holding Fairside J. Briefly releasing
that connection let both saved iPad radios reconnect automatically, without
pairing or profile changes. The 9's regular foreground service was restored;
both iPad connections remained up afterward.

A labelled private message then reached the iPad over the isolated LoRa route,
returned a delivery receipt and appeared in its inbox with the exact hash and
verified-signature status. Seven contacts, identity and saved radio/TCP profiles
were preserved. Regular Family and neXt's six checked critical files remained
byte-identical. This was an awake test, not a locked-screen delivery test.

On 830.1, a fresh, signed private location update reached Mint over the isolated
LoRa route while the iPad was securely locked. No iPad queries occurred during
the measurement. The 15-minute session expired, followed by 90 seconds without
fixes sampled after expiry. Saved policy readback then confirmed expiry and
background sharing restored off. All seven contacts, 47 pre-test messages,
identity and radio/TCP profiles were preserved. The separate test app was
closed afterward to release its radios; regular Family was not launched.
This does not qualify MeshCore location or a physical iPhone.

On 920.1, an ordinary password unlock and the actual 15-minute Guardian
session were tested on the iPad. While the protected Location sharing page
remained open, expiry returned it to the password form with the unlock-again
explanation, without leaving a blank page. Only the static page title was
tapped to keep the display awake; no settings or sharing session were changed.

The post-test comparison checked the same 3,798 saved files. All settings,
contacts, messages, identities, radio profiles, and every checked regular
Family/neXt file remained byte-identical. Only the test app's bounded runtime
diagnostics and one existing destination-cache timestamp changed during normal
operation. Sharing and background sharing remain off. The separate test app
was closed afterward to release its radios; regular Family was not launched.

On 920.1, an isolated private LAN peer using an existing approved contact sent
a signed synthetic PNG and file. Their received bytes matched exactly, the
photo rendered in the chat, and its native sharing sheet opened and cancelled.
A reply sent through the normal visible composer arrived with a verified
signature. All 47 previous messages, seven contacts and every other saved state
field remained unchanged; three labelled test messages were added. Every
checked regular Family/neXt file remained byte-identical.

A second ordinary-interface check saved the synthetic 1 KiB attachment through
**Save to Files → On My iPad**, selected it again through Family's actual Files
picker and sent it with **Send**. The private receiver verified its signature
and exact bytes. The temporary exported copy was deleted through Files; the
50 previous messages, seven contacts and every other saved state field stayed
unchanged. One additional labelled outgoing attachment message was added.
Every checked regular Family/neXt file remained byte-identical. Camera capture,
Photos selection and a locked TCP notification are not qualified by these LAN
checks.

A bounded saved-radio handoff on 920.1 reconnected Fairside J automatically.
During a further isolation with the 9's Bluetooth confirmed off, the iPad
reported **Peer removed pairing information** for RNode 2250. No pairing or
radio profile was changed; recovery of that bond and a current RNode reconnect
check remain outstanding. The 9's original Bluetooth state and normal foreground
service were restored, and the iPad test app was closed.

## Feature coverage

| Area | Present and tested | Remaining verification |
| --- | --- | --- |
| Guardian setup and contacts | Password controls, nickname, service addresses, QR import, discovery and photos have native/backend checks. Actual iPad photo persistence passed. | Remaining physical prompt, camera and contact-editor matrix. |
| Messages and attachments | Automatic/manual routes, fallback, signed Reticulum delivery, MeshCore, files/photos and native export are integrated. Physical attachment tests passed on 777.1; awake incoming LoRa passed on 830.1; current private LAN exact bytes, photo preview, signed reply and actual Files export/import/send passed on 920.1. | Current reverse/incoming MeshCore, interruption/fallback and Wi-Fi handover. |
| Radios | Selection, pairing help, reconnect lifecycle, batteries and private delivery are implemented. Earlier reconnection and incoming LoRa passed on 830.1. Current 920.1 Fairside J reconnect passed; RNode reconnect remains unresolved. | Current power-cycle reconnect, locked alerts/taps, both message directions. |
| Calls | Approved callers, Automatic/manual routes, native controls, audio routes and signalling tests exist. Earlier iPad/9 SIP speech passed both ways. | Current speech/echo, headset/interruption, reconnect and locked incoming. |
| Maps and location | Offline regions/downloads/imports, point ages, approved recipients, optional background sharing, expiry and Stop are implemented. Current locked LoRa sharing, 15-minute expiry, post-expiry silence and restored preferences passed. | MeshCore location, current map import/export controls, handover. |
| Rooms and Relay Chat | GitHub builds retain approved rooms, discovery/QR and participant labels. Store editions exclude rooms and Relay Chat as directed. | Current GitHub physical-room controls and each new Store restriction check. |
| Mailbox and push | Reconnect, inbox signals, opt-in enrollment, signed hints/routes and mock-provider checks are implemented. | Real Apple tokens, deployed provider and reliable suspended notifications. |
| Recovery and distribution | Preserving upgrades, setup/recovery guidance and unsigned Store archives exist. | Current reliability matrix, production signing, TestFlight and App Store review. |

The app-private recovery log retains at most 32 typed changes/64 KiB. It cannot
contain message bodies, coordinates, names, keys or arbitrary error text and
is not uploaded automatically.

Physical iPhone testing is optional for release. Report iPhone simulator
coverage and physical iPad results separately in release notes.

Regular Family remains intact. Apple enrollment stays on hold. See the
[iPhone/iPad guide](../docs/IOS_SETUP_AND_RECOVERY.md) and
[release readiness](../docs/RELEASE_READINESS.md).
