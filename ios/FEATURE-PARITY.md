# Family iOS / Android verification status

Updated December 11, 2026. Earlier dated results and build scopes are preserved
in [the verification history](FEATURE-PARITY-HISTORY-20261210.md).

## Current builds

Public Android is **0.6.35 / code 49**. GitHub/Play closed-test packages and the
regular updater are verified. Play production access remains pending.

The separate iPad **Family Mailbox Test 864.1 / 0.6.35** is installed alongside
regular Family **47.6** and neXt **819.1**. Its normal and Store archives passed
integrity checks. All **234 normal and 348 Store native/interface records**
passed against source-equivalent archives, and all six original Store images
were visually reviewed. Those results qualify a separate development upgrade;
remaining physical checks and Apple distribution are still outstanding.

The same-account 830.1 → 864.1 upgrade retained its signing team/certificate,
settings, contacts, messages and identities. Of **3,798 checked saved files**,
**3,797 were byte-identical**; the only change was one new startup entry in the
test app's independently verified rolling diagnostic log. Regular Family and
neXt kept their versions and data. Earlier hardware results retain their own
build scopes and do not replace current physical qualification.

[864 archives](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48672845909)
· [complete normal checks](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48679211763)
· [complete Store checks](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48679216199)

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

The Guardian navigation repair returns an expired unlock to the password form
instead of leaving an empty protected page. Its 864.1 archives and complete
normal/Store checks passed; the protected navigation still needs confirmation
on the actual iPad. The temporary background-sharing option is saved off and
the separate test app is closed.

## Feature coverage

| Area | Present and tested | Remaining verification |
| --- | --- | --- |
| Guardian setup and contacts | Password controls, nickname, service addresses, QR import, discovery and photos have native/backend checks. Actual iPad photo persistence passed. | Remaining physical prompt, camera and contact-editor matrix. |
| Messages and attachments | Automatic/manual routes, fallback, signed Reticulum delivery, MeshCore, files/photos and native export are integrated. Physical attachment tests passed on 777.1; current awake incoming LoRa passed on 830.1. | Current reverse/incoming MeshCore, interruption/fallback and Wi-Fi handover. |
| Radios | Selection, pairing help, reconnect lifecycle, batteries and private delivery are implemented. Current reconnection and incoming LoRa passed after releasing the competing phone. | Current power-cycle reconnect, locked alerts/taps, both message directions and physical iPhone. |
| Calls | Approved callers, Automatic/manual routes, native controls, audio routes and signalling tests exist. Earlier iPad/9 SIP speech passed both ways. | Current speech/echo, headset/interruption, reconnect and locked incoming. |
| Maps and location | Offline regions/downloads/imports, point ages, approved recipients, optional background sharing, expiry and Stop are implemented. Current locked LoRa sharing, 15-minute expiry, post-expiry silence and restored preferences passed. | MeshCore location, current map import/export controls, handover and physical iPhone. |
| Rooms and Relay Chat | GitHub builds retain approved rooms, discovery/QR and participant labels. Store editions exclude rooms and Relay Chat as directed. | Current GitHub physical-room controls and each new Store restriction check. |
| Mailbox and push | Reconnect, inbox signals, opt-in enrollment, signed hints/routes and mock-provider checks are implemented. | Real Apple tokens, deployed provider and reliable suspended notifications. |
| Recovery and distribution | Preserving upgrades, setup/recovery guidance and unsigned Store archives exist. | Physical iPhone, current reliability matrix, production signing, TestFlight and App Store review. |

The app-private recovery log retains at most 32 typed changes/64 KiB. It cannot
contain message bodies, coordinates, names, keys or arbitrary error text and
is not uploaded automatically.

Regular Family remains intact. Apple enrollment stays on hold. See the
[iPhone/iPad guide](../docs/IOS_SETUP_AND_RECOVERY.md) and
[release readiness](../docs/RELEASE_READINESS.md).
