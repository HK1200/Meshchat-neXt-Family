# Public-launch readiness

## Current status — December 12, 2026

The public GitHub releases are **neXt 0.1.44** and **Family 0.6.35**.
Android and desktop releases are available; Apple builds remain development
previews. Neither app has Google Play production approval. Apple enrollment,
TestFlight and App Store submission remain on hold.

| Product | Available version | Verified status |
| --- | --- | --- |
| neXt Android, Windows, macOS and Linux | 0.1.44; Android code 49 | Matching GitHub releases and updater selections verified; Play internal and closed tests published |
| Family Android | 0.6.35; code 49 | GitHub release and regular updater verified; matching Play internal and closed tests published |
| neXt iPhone/iPad | Separate preview 977.1 / 0.1.44 | 1,431 simulator cases and both unsigned archives verified. The iPad upgrade preserved saved files and passed three cold restarts. |
| Family iPhone/iPad | Separate Mailbox Test 920.1 / 0.6.35 | All 622 current normal/Store cases and both archives verified; preserving upgrade, actual Guardian expiry and private LAN file/photo/reply checks passed; physical qualification remains incomplete |

[neXt downloads](https://github.com/HK1200/Meshchat-neXt/releases/tag/v0.1.44)
· [Family downloads](https://github.com/HK1200/Meshchat-neXt-Family/releases/tag/v0.6.35)

CI, Security and Scorecard passed for the tested application sources:
Family `28cfefa` and neXt `b4c86e1`. Passing those checks does not qualify an
incomplete native journey or complete the store-distribution requirements.

## Android and desktop evidence

- The exact signed neXt Play APK completed eight hours on the OnePlus 9:
  **97 bidirectional private Relay Chat rounds**, every expected Android
  notification record and four saved-password rejoins after server restarts.
  This used screen-off traffic over ADB reverse. It does not establish eight
  hours of LoRa operation, internet delivery during deep idle or physical
  network handover.
- The same APK passed three final visible cold starts. Its actual notification
  opened the correct private room and message. Populated GitHub → Play → GitHub
  upgrades preserved settings, identity, contacts, history, attachments,
  interfaces and Android UID. Regular Family remained intact.
- DOMPurify **3.5.0**, Vue I18n **11.4.25**, all 25 original packages, 22
  provenance subjects and the packaged source/native libraries verified.
  Public updater checks selected matching platform/architecture versions.
- Windows, macOS ARM/Intel and Ubuntu 26.04 runtime and visual checks passed.
  The documented AppImage setup retains Chromium sandboxing. Windows
  Authenticode and macOS Developer ID signing/notarization are unavailable;
  those installation limitations remain disclosed.
- Family's exact signed GitHub → Play → GitHub upgrades preserved all eleven
  checked data groups on populated disposable Android 16 profiles, including
  identity, contacts, messages, SIP secrets, boot choice and Android UID.
  Actual ARM64 parser execution and the main page passed in every variant.
- Family's separate OnePlus 9 appearance/keyboard test covered both themes,
  portrait and landscape, readable input, visible Send and five cold starts.
  It used a source-equivalent isolated debug package; it does not substitute
  for the exact signed emulator upgrade checks or qualify three-button
  navigation on this OnePlus.

Both apps retain their existing Android signing identities. Family's regular
updater was checked using its actual Java URL generator and a fresh download
of the signed APK. The old preview transfer feed remains frozen at its original
migration release. GitHub Family retains guardian-approved rooms and Relay
Chat; store editions exclude them.

## Current iPhone/iPad qualification

Both apps may ship without physical iPhone testing. For each release, list
the iPhone simulator models tested and the physical iPad build separately.
Disclose that iPhone hardware, audio routing and lock-screen behavior were
not tested on a physical iPhone.

The separate neXt iPad preview is **977.1 / 0.1.44**. The in-place upgrade
from 948.1 preserved all 8,365 checked files across the three apps before
launch. Startup, returning from Home and three cold starts preserved both
contacts, 15 messages, four saved peers, identity and settings. On the
corresponding iOS source, 450 native and 27 interface tests passed on each
of two iPhone simulators and an iPad simulator. Both unsigned archives
passed independent verification. The subsequent File Sync wording change
has its own qualification record.

## Earlier neXt build 948.1

The previous separate neXt preview was **948.1 / 0.1.44**. All three complete
display suites passed **1,425 actual records**: 449 native and all
26 interface cases on compact iPhone, large iPhone and iPad. The records were
verified against that build’s test sources and all 60 compiled Swift sources;
no earlier partial result was substituted for a complete current suite.

Fresh normal, inspection and unsigned App Store archives passed independent
integrity verification. Their application source is `5dfb000`; the qualifying
source `28cfefa` differs only in test/host repairs. This includes the WebKit
startup repair: native readiness waits for the current document to acknowledge
restored interaction. Earlier failures and their original reports remain
retained.

The same-account 819.1 → 948.1 upgrade retained its signing team and certificate.
All **3,805 checked saved files across all three iPad apps** were byte-identical
immediately after installation, before normal manual checks. Regular Family
**47.6** and Family Mailbox Test **920.1** kept their versions and saved data.
No restore or replacement of device files was used to make the upgrade pass.

On the actual 948.1 iPad app, normal startup and **three cold restarts** returned
a rendered, interactive interface and the same identity, two saved contacts,
all 13 original messages and four individual TCP peers. A private LAN-only
Reticulum endpoint verified the iPad's signed outgoing message with a
**256 KiB file and PNG**, returned a signed reply, and received its delivery
receipt. Both received attachments matched the original bytes. The received
photo and file were visible in the normal conversation, and the file opened
in the native attachment preview. The two labelled private test messages
survived all three cold restarts. USB was used for inspection, not to carry the
Reticulum message traffic. The temporary private peer was removed; all four
saved public peers and their on/off settings remained unchanged.

RNX, RNS FileSync, repository sharing, message forwarding and native bundled
bots now have complete native/interface qualification. Independent runtime
checks additionally cover standard RNX/RNSh exchanges, unchanged upstream
FileSync peers, exact repository streaming up to 256 MiB, access controls and
descriptor cleanup. A protected-server forwarder crash/restart test passed
signed replies, exact attachment bytes and durable work while ordinary
messaging stayed available. Bot checks passed signed private templates,
notes, clean stop/start cycles and identified Relay Chat round trips. These
checks do not substitute for each feature's remaining actual-device controls,
background behavior or a physical iPhone.

[948.1 archives](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48912151776)
· [Complete compact-phone checks](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48957037520)
· [Complete iPad checks](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48957040604)
· [Complete large-phone checks](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48957043266)

## Family on iPad

Family Mailbox Test **920.1 / 0.6.35** is installed separately. All **250 normal
and 372 Store cases** passed, both archives passed integrity checks and all six
original Store screenshots were visually reviewed. The same-account upgrade
preserved all 3,798 checked saved files byte-for-byte, including settings,
contacts, messages and identities. Its signing team and certificate match.
Regular Family **47.6** was unchanged by that upgrade. The subsequent separate
neXt preview upgrade is covered above.

On the actual 920.1 iPad app, the protected Location sharing page returned to
the password form after an ordinary 15-minute Guardian unlock, without a
blank page or a settings change. A private LAN-only exchange then verified a
signed incoming PNG and file byte-for-byte, the rendered photo, opening and
cancelling the native sharing sheet, and a signed reply sent from the actual
readable composer. All 47 existing messages, seven contacts and every other
saved state field remained unchanged; three labelled synthetic test messages
were added. Every checked regular Family/neXt file stayed byte-identical.
This does not qualify camera capture, Photos selection or saving to Files.

During a bounded current radio handoff, saved Fairside J reconnected on the
iPad, but RNode 2250 did not reconnect during the observation. That RNode check
remains unresolved. The 9's regular service was restored and the separate
iPad test app was closed; no radio profile or pairing was changed.

Earlier 830.1 results keep their own scope: both radios reconnected after a
competing connection was released. A signed private location update reached
Mint through the RNode route with the iPad locked and no device queries in
the measured window. No post-expiry fixes arrived during the following
90 seconds, and the saved background-sharing option was restored off. Those
results do not qualify current MeshCore location or suspended TCP delivery.

Current feature coverage and exact limitations are recorded in
[Family verification](../ios/FEATURE-PARITY.md) and
[neXt verification](../ios/NEXT_FEATURE_PARITY.md). The detailed investigation
records from [December 10](RELEASE_READINESS-HISTORY-20261210.md) and
[before this December 11 cleanup](RELEASE_READINESS-HISTORY-20261211.md)
remain unchanged. The [record before this December 12 qualification
update](RELEASE_READINESS-HISTORY-20261212.md) is also retained.
Regular Family has not been updated, removed or opened by these tests.

## Work still required for public Apple launch

1. Finish interrupted transfers, live forwarding and bot recovery on the
   current neXt iPad build. Preview 977.1 demonstrated RNX result display
   with a fixed reply, local File Sync import and readback, loopback
   repository downloads, a disabled rule and the bundled bot templates.
2. On available hardware, verify calls, headset routing, interruptions,
   notification taps, radios, reconnects, network handover, location expiry,
   attachments and upgrades. Preserve the scope of earlier iPad results.
3. Deploy and verify the opt-in Apple push provider with appropriate Apple
   signing, then test real locked/suspended delivery. Mock-provider and free
   personal-signing tests do not prove APNs or PushKit delivery. Enrollment
   alone does not create a deployed provider.

   Family development builds reject incoming SIP on Android and iOS until a
   trusted provider assertion or signed call intent verifies caller identity.
   Approved outgoing calls remain available. Test both directions on devices
   before release. A matching SIP address alone cannot authorize an incoming call.
4. Finish a compatible provider wake path for fully suspended **SIP** incoming
   calls. The existing signed Reticulum call-alert route explicitly rejects
   SIP; it does not carry SIP passwords or wake arbitrary SIP accounts. HOIP
   push compatibility has not been confirmed. Foreground SIP remains separate.
5. When the owner lifts the enrollment hold, finish Apple signing, TestFlight,
   physical-device qualification and final privacy/age-rating review before
   submitting either App Store listing. No enrollment or Apple submission has
   occurred.

For Play production, both refreshed December 12 dashboards report **12
continuously opted-in testers for four days** after the December 8 review.
Google still requires the full 14-day test period and both **Apply for
production** buttons remain disabled. Keep at least 12 testers continuously
opted in and verify eligibility in Play Console before applying. The displayed
progress does not guarantee an exact unlock or approval date.

## Setup, recovery and release procedure

Use [Family initial setup](INITIAL_SETUP.md),
[iPhone/iPad setup and recovery](IOS_SETUP_AND_RECOVERY.md), and the
[neXt setup documentation](https://github.com/HK1200/Meshchat-neXt#readme).
The Apple guide explains individual TCP peers, Bluetooth pairing, account and
contact setup, notification limits, location controls and private backups.

Preserve the regular Family install and existing settings. Qualify isolated
profiles first, upgrade over the existing package with the same signing
identity, and compare saved identity, contacts, messages and settings before
first launch. Do not uninstall the owner app to make an upgrade pass. Retain
failed originals, package checksums and reports; do not relabel a canceled or
partial run as a complete pass.

Publish matching neXt version numbers across supported platforms only after
the relevant release checks and updater verification pass. Platform signing
and distribution limits must remain explicit. A documentation update or iOS
diagnostic is not a reason to publish a new Android/desktop release.
