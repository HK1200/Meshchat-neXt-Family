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
| neXt iPhone/iPad | Separate preview 654.1 / 0.1.44 | Installed data preserved; replacement qualification has a reproducible settings-entry failure |
| Family iPhone/iPad | Separate Mailbox Test 777.1 / 0.6.35 | Normal and Store simulator suites, preserving upgrade and actual iPad attachment controls passed; remaining hardware and push checks below |

[neXt downloads](https://github.com/HK1200/Meshchat-neXt/releases/tag/v0.1.44)
· [Family downloads](https://github.com/HK1200/Meshchat-neXt-Family/releases/tag/v0.6.35)

The latest main-branch CI, Security and Scorecard checks passed in both
repositories. Passing those checks does not qualify a failed native journey
or complete the store-distribution requirements.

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

## iPhone and iPad evidence

### Family

All **212 actual normal records** passed: 105 live checks and one sample
interface check on each of iPhone and iPad. The three Store display suites
passed **312 actual records**, and all six original listing images passed visual
review without an obscuring keyboard or notification. Whole workflows passed;
original failed attempts retain their failed status. Exact source comparison
binds the unchanged application/archive inputs across these test-only changes.

The normal and Store 777.1 archives passed integrity, runtime, native-seal,
privacy and tamper checks. The same-account iLoader upgrade preserved all
**2,556 checked saved files** across the three iPad apps. Actual iPad Files,
Photos, independent attachment selection, previews, sharing and signed photo
exchange passed. All **2,536 checked regular Family and neXt saved files**
remained byte-identical after that trial. The test app retained its original
contacts, messages, identity and choices; two labelled private test messages
remain. These results do not extend older radio or suspended-delivery evidence
to 777.1.

### neXt

The installed separate preview remains **654.1**. Its identity, contacts,
messages, preferences and map are preserved. On December 10, one ordinary
physical iPad bell tap opened Message alerts and Done closed it; all nine
checked state, identity and preference files across the three apps stayed
byte-identical. This older-build observation does not qualify its replacement.

All three **814.1** archives passed integrity verification. The compact and
large iPhone runs nevertheless failed the first identity-settings entry after
all **445 native cases** passed. A larger touch target has not established a
fix. The original failed results, synthesized touch records and recordings
remain retained. No replacement was installed from those results.

The focused [toolbar diagnostic](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/48549892438)
runs only the unchanged original identity journey and records fixed simulator
panel events. It is explicitly incomplete and cannot qualify an installation
or release. The full requirement remains **445 native + 21 interface cases on
each of three displays: 1,398 actual passing records**, together with verified
archives, current CI and a preserving device upgrade.

Detailed dated evidence and earlier build scopes are preserved in
[the qualification history](RELEASE_QUALIFICATION_HISTORY_20261210.md),
[Family parity](../ios/FEATURE-PARITY.md) and
[neXt parity](../ios/NEXT_FEATURE_PARITY.md).

## Work still required for public Apple launch

1. Resolve the native neXt settings-entry failure, verify the complete current
   simulator suite, then perform the guarded same-account upgrade and private
   device checks. Do not install on the strength of an archive or subset pass.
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
