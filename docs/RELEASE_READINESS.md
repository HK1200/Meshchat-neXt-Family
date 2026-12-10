# Public-launch readiness

## Current status — December 10, 2026

The public GitHub releases are **neXt 0.1.44** and **Family 0.6.35**.
Android and desktop releases are available; Apple builds remain development
previews. Neither app has Google Play production approval. Apple enrollment,
TestFlight and App Store submission remain on hold.

| Product | Available version | Verified status |
| --- | --- | --- |
| neXt Android, Windows, macOS and Linux | 0.1.44; Android code 49 | Matching GitHub releases and updater selections verified; Play internal and closed tests published |
| Family Android | 0.6.35; code 49 | GitHub release and regular updater verified; matching Play internal and closed tests published |
| neXt iPhone/iPad | Separate preview 819.1 / 0.1.44 | All 1,398 actual cases and preserving upgrade passed; 823.1 RNX candidate qualification is running |
| Family iPhone/iPad | Separate Mailbox Test 777.1 / 0.6.35 | Normal and Store simulator suites, preserving upgrade and actual iPad attachment controls passed; remaining hardware and push checks below |

[neXt downloads](https://github.com/HK1200/Meshchat-neXt/releases/tag/v0.1.44)
· [Family downloads](https://github.com/HK1200/Meshchat-neXt-Family/releases/tag/v0.6.35)

CI, Security and Scorecard passed for the tested application sources:
Family `96f285a` and neXt `b4c86e1`. Passing those checks does not qualify an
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

The separate neXt iPad preview is **819.1 / 0.1.44**. All **1,398 actual cases**
on compact iPhone, large iPhone and iPad passed, its fresh archives passed
integrity checks, and the normal preserving upgrade kept all 6,313 checked
saved files. Actual signed messaging with the Android 9 and native private
Reticulum audio counters passed; this does not establish subjective speech,
radio attribution or suspended incoming calls.

The **823.1** RNX candidate's normal, inspection and Store archives passed
integrity checks. Complete replacement simulator runs at test source `5073b98`
require **1,401 actual cases** and remain in progress. Only the observed RNX
navigation test selector differs from archive source `a5f54a0`; all application
and archive inputs are byte-identical. It has not been installed.

Family Mailbox Test **777.1 / 0.6.35** passed its preserving upgrade, 212 normal
and 312 Store records, six reviewed original screenshots and actual attachment
controls. Current private LoRa delivery passed both directions; explicit Stop
and automatic 15-minute location expiry passed. No fresh location arrived in
that trial, so current locked-location delivery remains unqualified. Sharing
and background sharing were restored off, and the Android 9's regular Family
service was resumed.

Family **830.1** at `96f285a` adds clear acquisition status and a bounded
private connection/process diagnostic. Both fresh normal and App Store
archives compiled and passed native/resource integrity verification. Its 234
current-source live records and new Store verification remain outstanding.
It is not installed. Regular Family **47.6** remains intact.

Current feature coverage and exact limitations are recorded in
[Family verification](../ios/FEATURE-PARITY.md) and
[neXt verification](../ios/NEXT_FEATURE_PARITY.md). Their linked histories
retain the original failed investigations and earlier hardware build scopes.
The [earlier readiness record](RELEASE_READINESS-HISTORY-20261210.md) is retained
unchanged.

## Work still required for public Apple launch

1. Complete the RNX candidate’s 1,401 actual simulator records, then its guarded
   same-account upgrade and private device checks. Complete Family’s location
   investigation and current candidate verification. Bots,
   forwarder and repository-server support remain neXt iOS implementation gaps.
   The new FileSync integration has passing local protocol and protected-server
   checks and still requires native/archive/device qualification.
   Do not install on the strength of an archive or subset pass.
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

For Play production, both December 10 dashboards still require additional
closed testing after the December 8 review, and **Apply for production** is
disabled. Published closed-test builds are available; production access must
be verified in Play Console before applying.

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
