# Public-launch readiness

## Current status — December 11, 2026

The public GitHub releases are **neXt 0.1.44** and **Family 0.6.35**.
Android and desktop releases are available; Apple builds remain development
previews. Neither app has Google Play production approval. Apple enrollment,
TestFlight and App Store submission remain on hold.

| Product | Available version | Verified status |
| --- | --- | --- |
| neXt Android, Windows, macOS and Linux | 0.1.44; Android code 49 | Matching GitHub releases and updater selections verified; Play internal and closed tests published |
| Family Android | 0.6.35; code 49 | GitHub release and regular updater verified; matching Play internal and closed tests published |
| neXt iPhone/iPad | Separate preview 819.1 / 0.1.44 | All 1,398 actual cases and preserving upgrade passed; Startup repair and RNX/FileSync/repository/forwarder/bot native qualification remain pending |
| Family iPhone/iPad | Separate Mailbox Test 920.1 / 0.6.35 | All 622 current normal/Store cases and both archives verified; preserving upgrade, actual Guardian expiry and private LAN file/photo/reply checks passed; physical qualification remains incomplete |

[neXt downloads](https://github.com/HK1200/Meshchat-neXt/releases/tag/v0.1.44)
· [Family downloads](https://github.com/HK1200/Meshchat-neXt-Family/releases/tag/v0.6.35)

CI, Security and Scorecard passed for the tested application sources:
Family `c38fc96` and neXt `b4c86e1`. Passing those checks does not qualify an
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

The installed separate neXt preview remains **819.1 / 0.1.44**. Its three
complete display suites passed **1,398 actual cases**, its fresh archives
passed integrity checks, and the same-account upgrade preserved all 6,313
checked saved files. Actual signed messaging with the Android 9 and native
private Reticulum capture/playback counters passed. Those counters do not
establish subjective speech quality, radio attribution or suspended calls.

The development candidate adds RNX, RNS FileSync, repository sharing,
message forwarding and native hosting for Echo, Notes, Reminders, custom
replies and Relay Chat bots. The three original **910.1** archives passed
independent integrity checks, including framework seals, resource pins and all
**1,278 packaged Python sources**. Those archives precede the current application
startup repair and cannot qualify it.

The failed large-iPhone run retained a rendered document that remained inert
and hidden by the startup bridge while the observer reported ready. Two local
regressions reproduce that readiness defect. The new ordering waits for
WebKit's acknowledgment before publishing native readiness and exposing its
remote tree; a changed modal or navigation cannot reuse a stale acknowledgment.
This is a demonstrated ordering defect, not proof of the sole cause of the
hosted accessibility stall.

Fresh normal, inspection and unsigned App Store archives are required, together
with **1,425 actual passing records**: 449 native and all 26 interface cases on
each of compact iPhone, large iPhone and iPad. The three additional native cases
exercise real WebKit. Earlier failed runs, logs, original digests and available
recordings remain retained. No earlier partial result counts as current full
qualification; no case deadline or SIP behavior was changed.

Independent runtime checks passed standard RNX/RNSh command exchanges,
FileSync with unchanged upstream peers, exact repository streaming up to
256 MiB, access controls and descriptor cleanup. A real protected-server
forwarder crash/restart test passed signed replies, exact attachment bytes,
durable pending work and clean link removal while ordinary messaging stayed
available. Native bot checks passed four actual signed private template
replies, saved notes, twelve clean stop/start cycles and two identified Relay
Chat round trips. Both browser viewport variants passed; native bot UI and
physical-device checks are still required. Bots retain the bundled upstream
license notice and do not download desktop cogs.

[Installed-preview checks](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48555217569)
· [Previous verified 910.1 archives](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48819952774)
· [Current compact tests](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48878215812)
· [Current iPad tests](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48878222825)
· [Current large-phone tests](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48878230251)

Family Mailbox Test **920.1 / 0.6.35** is installed separately. All **250 normal
and 372 Store cases** passed, both archives passed integrity checks and all six
original Store screenshots were visually reviewed. The same-account upgrade
preserved all 3,798 checked saved files byte-for-byte, including settings,
contacts, messages and identities. Its signing team and certificate match.
Regular Family **47.6** and neXt **819.1** remain unchanged.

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
remain unchanged. No new candidate has been installed over either owner app.

## Work still required for public Apple launch

1. Finish all 1,425 current native/interface records and fresh archives, then perform the
   preserving neXt preview upgrade and physical RNX/FileSync/repository/
   forwarder/bot checks. The previous 910.1 archives remain verified only for their original source.
   Family's complete normal/Store suites, preserving upgrade and actual
   Guardian relock passed. A development test installation does not establish
   public-launch qualification.
2. Complete current-build physical checks for calls, notification tapping,
   radios, reconnects, network handover, location expiry, attachments and
   upgrades, including a real iPhone and headset/interruption cases. Earlier
   iPad passes keep their original build and test scope.
3. Deploy and verify the opt-in Apple push provider with appropriate Apple
   signing, then test real locked/suspended delivery. Mock-provider and free
   personal-signing tests do not prove APNs or PushKit delivery. Enrollment
   alone does not create a deployed provider.
4. Finish a compatible provider wake path for fully suspended **SIP** incoming
   calls. The existing signed Reticulum call-alert route explicitly rejects
   SIP; it does not carry SIP passwords or wake arbitrary SIP accounts. HOIP
   push compatibility has not been confirmed. Foreground SIP remains separate.
5. When the owner lifts the enrollment hold, finish Apple signing, TestFlight,
   physical-device qualification and final privacy/age-rating review before
   submitting either App Store listing. No enrollment or Apple submission has
   occurred.

For Play production, both refreshed December 11 dashboards report **12
continuously opted-in testers for three days** after the December 8 review.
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
