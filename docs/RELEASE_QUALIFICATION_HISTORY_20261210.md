# Archived release qualification through December 10, 2026

This file preserves the dated investigation and its original build scopes.
See [current public-launch readiness](RELEASE_READINESS.md) for the active status.
Older pending statements below are historical, not current release claims.

---

# Public-launch readiness

## Current status — December 10, 2026

The public GitHub releases are **neXt 0.1.44** and **Family 0.6.35**.
Family's regular updater was independently checked using its actual Java URL
generator and a fresh download of the exact signed APK. The old preview
transfer feed remains frozen at its original migration release.

| Product | Available build | Current status |
| --- | --- | --- |
| neXt Android, Windows, macOS and Linux | 0.1.44; Android code 49 | Published on GitHub; matching desktop versions and updater selections verified; Play internal and closed testing active |
| Family Android | 0.6.35; code 49 | Published on GitHub and available to Play internal testers; the same bundle is published to closed testers |
| neXt iPhone/iPad | Separate development install 654.1 / 0.1.44 | Existing personal signing renewed without changing saved data; the replacement's full verification is pending |
| Family iPhone/iPad | Separate Mailbox Test 777.1 / 0.6.35 | All 212 normal and 312 Store records verified; six original listing images visually reviewed; preserving upgrade and actual iPad attachment controls passed |

[neXt downloads](https://github.com/HK1200/Meshchat-neXt/releases/tag/v0.1.44)
· [Family downloads](https://github.com/HK1200/Meshchat-neXt-Family/releases/tag/v0.6.35)

Neither app has Play production approval. The December 10 live dashboards still require
another fourteen days of closed testing from the December 8 review; both show
twelve testers opted in for one day and a disabled production application. Apple enrollment
and public Apple distribution remain on hold.

## Android and desktop qualification

The exact signed neXt Play APK completed eight hours on the OnePlus 9:
97 bidirectional private Relay Chat rounds, all expected Android notification
records and four saved-password rejoins after private-server restarts passed.
The test used screen-off traffic through ADB reverse. Eight hours of radio
operation, incoming delivery during deep idle and physical network handover
remain separate checks.

The same APK passed three final visible cold starts and its actual notification
opened the correct private room and message. Populated GitHub → Play → GitHub
upgrades preserved settings, identity, contacts, messages, attachments,
interfaces and Android UID. Regular Family was preserved.

The published neXt packages include DOMPurify 3.5.0 and Vue I18n 11.4.25.
All 25 original packages, 22 provenance subjects, packaged source/native
libraries and updater selections verified. Windows, macOS ARM/Intel and Ubuntu
26.04 runtime and visual checks passed. The documented Ubuntu AppImage setup
retains Chromium sandboxing. Windows Authenticode and macOS Developer ID
signing/notarization remain unavailable and are disclosed in the setup guides.

Family **0.6.35 / code 49** uses the existing package ID and signing key.
Its exact signed GitHub → Play → GitHub upgrades preserved all eleven checked
groups, including identity, contacts, messages, settings, SIP secrets, boot
choice and Android UID. The actual ARM64 XML parser executed and the real main
page rendered in every variant. These were populated disposable profiles on
an offline Android 16 emulator, without an owner profile.

The appearance and keyboard changes also passed on the OnePlus 9 in a separate
temporary test app: both themes, portrait and landscape, and five cold starts
retained readable text and the selected appearance. The temporary app was
removed and the original navigation and rotation settings restored. This phone
trial used the source-equivalent isolated debug package; the exact signed
candidate's startup and upgrades were verified on the emulator. A resource
overlay did not visibly display three-button navigation on this OnePlus, so
that trial does not qualify actual three-button navigation.

The local Family backend suite passed 1,228 tests, nine platform skips and six
passing subtests. Current CI, Security and Scorecard passed before publication.
GitHub editions retain guardian-approved rooms and Relay Chat; store editions
exclude them. The Play bundle has its matching native debug symbols. Play
reported no newly excluded devices; its remaining R8 mapping warning applies
to obfuscation, which this Family build does not enable.

## Native control qualification

Family's separate **777.1** test app has passed its preserving upgrade and
actual iPad attachment controls. The current normal verification at `7fb1296`
passed **212 actual records**, including all live and sample-interface checks
on iPhone and iPad. The Store suites at `f645c26` passed **312 actual records**
across compact iPhone, large iPhone and iPad. All six original, unedited listing
screenshots passed visual review. Every whole workflow succeeded; the earlier
iPad runner-capacity cancellation remains a separate failed attempt. Exact
comparison binds the unchanged live/Store application and test inputs between
these sources. Both normal and Store archives retain their passed package,
runtime, native-seal, privacy and tamper checks.

neXt's earlier normal, inspection and Store **782.1** archives passed all five
integrity stages at application source `faa43f0`. The `584989f` diagnostic passed
all ten native text-entry cases, but its full iPad run failed the first identity
settings entry after passing all 445 native cases. The original recording and
result bundle remain failed evidence, and no replacement was installed.

The native toolbar correction makes each complete 44-point label an explicit
touch target. It keeps the same single-tap interface tests. This changes the
application, so new normal, inspection and Store archives, all **445 native +
21 interface cases on each of three displays** and current main checks are
required before installation. Earlier archive integrity and partial native
passes cannot substitute for that qualification. Regular Family remains intact;
Apple enrollment remains on hold.

## Current iPhone/iPad qualification

Regular Family **47.6** and neXt **654.1** remain unchanged. The separate
Family Mailbox Test is now **777.1 / 0.6.35**, upgraded through normal iLoader
with the same account, team and certificate. All **2,556 checked saved files**
were byte-identical after the preserving upgrade.

On the actual iPad, selecting a received text file prepared only that attachment.
Its Share control opened the native share sheet; Save to Files opened the normal
picker, which was cancelled. The received photo opened independently while the
PDF remained unopened. The actual Photos picker selected only Family's public
icon. High quality produced a 1024-square JPEG without GPS metadata. A private
cost-8-stamped exchange verified the signed photo, exact attachment bytes and
both delivery receipts. The returned colour photo preview and native image
share sheet worked. The message field and Send remained visible above the
software keyboard.

Cleanup removed only the temporary approval and imported public icon, preserved
the original three Safari tabs, left Recently Deleted untouched and stopped the
private receiver and test process. All **2,536 checked regular Family and neXt
saved files** remained byte-identical. The test app retained its original seven
contacts, 42 messages, identity and saved radio, TCP and location settings; two
new labelled private messages remain in unapproved history. Only its message
list and notification ledger gained those records. The prior test-only night
appearance was unchanged; this trial does not claim restoration of system
appearance. No saved device data was restored or overwritten. These attachment
checks do not qualify fresh radio delivery, SIP speech or suspended Apple push
on 777.1.

### Earlier 743.1 composer and private TCP checks

The earlier **743.1** trial retained the saved photo, seven contacts, forty
messages and identity. Day and night typing stayed readable above the keyboard
with Send visible. An unsent draft survived loss and automatic reconnection of
the existing private TCP peer. No message was sent. The draft was cleared, the
original automatic device-theme setting was restored and verified after a cold
start, and the test app and private endpoints were stopped. The final snapshot
retained every regular Family and neXt saved file byte-for-byte and all test-app
state and preferences; only five test transport-cache paths differed. Existing
radio profiles and pairings were unchanged. This earlier trial does not qualify
fresh radio delivery, SIP speech or suspended Apple push on 777.1.

The earlier preserving-upgrade and radio records below retain their original
build scope.

Regular Family **47.6** and the separate neXt **654.1** remain intact.
Family Mailbox Test was upgraded from **637.1 to 693.1 / 0.6.35** through normal
iLoader signing with the existing account, team and certificate. All **1,658
checked saved files** across the three apps were byte-identical before the
first launch. After the real-device QR check, the test app still had the same
seven contacts, 38 messages, identity and preferences; every checked saved file
in regular Family and neXt was unchanged. Guardian settings were closed and
only the test app was stopped afterward.

The subsequent 693.1 hardware check confirmed an outgoing private MeshCore
receipt and one incoming signature-verified LoRa message with TCP offline. The
native notification callback completed while the iPad was awake. All seven
original contacts, 38 original messages, saved choices and identity remained
intact; two labeled private test messages were added. The temporary radio
contact was removed through Guardian settings, the test app was closed and
both original test-phone apps resumed. Regular Family remained unchanged.

The separate neXt 654.1 also created an encrypted backup and saved it through
the actual local Files picker. Its identity, contacts, messages and user
preferences were retained. The temporary export and its empty test folder were
removed; the owner's earlier iCloud backup was preserved. Import and cold
restore remain part of the replacement build's full simulator qualification.

A Family chat-layout repair keeps typing and Send above the keyboard regardless
of history length, with attachments in a separate panel and calling in the chat
toolbar. The same candidate fixes distinct text-field focus in native account
and push-route forms. The earlier normal and App Store **743.1** unsigned
archives both use source `1bdcbfd` and passed their original-package, runtime,
native-seal, privacy and tamper checks. All **208 actual full-suite records** passed and were verified from the
original iPhone/iPad result bundles. The three Store screenshot suites separately
passed **102 compiled cases each**, and all six original images passed visual
review. Their two normal-only journeys remain required in the full suite. No replacement is signed or installed on the
strength of a device build or native-only pass.

Family's QR-lifecycle repair now has **208 verified actual case records**:
103 live and one preview case per device across iPhone and iPad. The original
failed iPad result is retained. The successful iPad retry used source `6541752`;
the other three successful jobs and the two archives used `de289c3`. Exact
source comparison verifies that Family's app, tests, staged runtime, build
commands and explicitly shared native sources are unchanged between them.
Both **693.1 / 0.6.35** unsigned archives passed runtime/resource verification,
91 native framework seals, four privacy manifests and five tamper controls.
The actual iPad displayed its own contact QR, which was decoded locally and
verified against its preserved Reticulum identity and public key. The main
screen retained the saved contacts and photo. This verifies the upgrade and
contact-card repair; current-build radio, call and background trials remain
separate requirements.

neXt's earlier **743.1** normal and inspection device packages and unsigned
App Store archive passed all five independent integrity stages from source
`1bdcbfd`. They do not qualify the later SIP draft-availability repair. The
replacement **782.1** archives passed independently from application source
`faa43f0`; the full simulator requirement above remains pending.
The earlier complete interface runs failed an incidental new-folder setup.
A separate native export-picker diagnostic now passes on iOS 18.6 and 26.5
using the actual local Files destination. The full backup test now uses that
destination too. Every one of its 43 encrypted backup journey assertions is
unchanged. The synthetic diagnostic alone does not qualify encrypted export or
restore, and no application or archive inputs changed.

The compact-phone `917a6b8` trial passed all 445 native cases and the full
encrypted backup round trip, contact import, conversation deletion and signed
messaging. Its fifth journey failed while dismissing the identity-export
confirmation. Original failed evidence is retained. The test repair targets the
system dismissal surface; the complete qualification gate remains unchanged.

The iPad reached ten passing interface journeys and all 445 native checks,
then failed the optional SIP form: its isolated account service disabled
management and the view hid the fields the draft test needs. The repaired form
keeps drafts visible while Save and connection/account actions require the
account service. A complete dummy draft must stay unsavable in the isolated
profile. This changes the application and requires fresh archive checks.

The complete qualification still requires **445 native + 21 interface cases
on each of three displays: 1,398 actual passing records**. Earlier native
phases passed all 445 cases, but their Files export/restore journeys did not
finish and remain failed results. The test now selects the real local Files
destination without requiring a new folder. Every export, import, decryption,
cold-restore and identity assertion remains mandatory. All three full runs
must pass from the same source before a replacement iPad install. Testing uses
a private signed-message receiver with cost-8 stamps and reply tickets;
native-only passes and incomplete journeys do not qualify the interface.

The remaining physical matrix includes an iPhone, Wi-Fi/cellular changes,
long idle and reconnects, calls and acoustic levels, headset/interruption
handling, file/photo boundaries and pickers, location movement/expiry/Stop,
and recovery. Earlier real-device radio, location and notification results
retain their original build and scope in the detailed audits.

A fresh locked-screen notification trial must verify the saved message, visible
alert, correct conversation and responsive page after the preserving upgrade.
Real Apple push and incoming calls while fully suspended still require matching
Apple entitlements, a configured provider and live-device verification. Current
personal-signing identifiers differ from the unsigned store identifiers; their
preserving transition must be tested after signing is available. Keep existing
apps and private backups until that path is proven.

## Distribution gates

Family 0.6.35 / code 49 was published to the closed Alpha track on December 8
at 3:20 PM Pacific, with full rollout. The same bundle is available to internal
testers. This is test-track publication, not production approval.

Both Play dashboards were reloaded on December 8 and now say more testing is
required before production access. Both mark at least twelve opted-in testers
complete and require another fourteen days of closed testing from the review
date. Apply for production is disabled. Existing internal and closed tests stay
available; neither production track is published. The [closed-testing guide](CLOSED_TESTING.md)
contains the join links, practical checks and private feedback instructions.
The original applications were submitted December 6 at 10:14 PM Pacific for
neXt and 10:17 PM for Family. Keep real tester feedback and fix/retest records
for the next application; automated qualification alone does not prove engagement.

For Apple, reliable suspended internet message/call alerts still require
Apple-enabled APNs/PushKit signing, a configured provider and real-device
verification. The opt-in controls and mock-provider results are development
evidence. A connected TCP socket or personal development IPA does not establish
always-available incoming TCP or SIP calls.

After the software and hardware gates pass, Apple enrollment, distribution
signing, TestFlight, final listing captures and App Store review remain. Keep
existing setup intact during test upgrades, and keep Apple enrollment on hold
until the owner changes that instruction.

## Release and recovery

1. Pin the source and exact packages; verify actual executed cases, original
   artifact digests, packaged modules and native signatures/seals.
2. Verify the exact signed upgrades and built-in updater paths over populated
   installs. Preserve identities and settings; keep every stable neXt platform
   on the same version.
3. Publish only qualified versioned packages and feeds, then independently
   download and verify their hashes, versions and signatures.
4. Check post-release workflows and store reviews. Complete each store's
   distribution gates separately; personal development installs are not public
   Apple releases.

Setup and recovery: [iPhone/iPad](IOS_SETUP_AND_RECOVERY.md),
[Family initial setup](INITIAL_SETUP.md), [building](BUILDING.md).
Detailed evidence and remaining checks: [Family audit](../ios/FEATURE-PARITY.md)
and [neXt audit](../ios/NEXT_FEATURE_PARITY.md).

<details>
<summary>Retained earlier qualification records — original dates and scopes</summary>

The records below are preserved in full. Their older installed versions,
pending checks and release statements are historical; the current status above
supersedes them. Failed, canceled or unavailable runs are not passing evidence.

# Public-launch readiness

## Earlier status — December 8, 2026 (UTC)

Public GitHub releases are now **neXt 0.1.44** and **Family 0.6.34**. The
unchanged signed candidates and updater feeds are published and their real
public downloads verified. Google Play has approved both updates for the active
closed Alpha tests. Both production-access applications are now under Google
review; the iPhone/iPad builds remain development installs.

| Product | Prepared version | Publication status |
| --- | --- | --- |
| neXt Android, Windows, macOS and Linux | 0.1.44; Android code 49 | Published; all public updater selections verified |
| Family Android | 0.6.34; code 48 | Published; regular and legacy feeds verified |
| neXt iPhone/iPad development app | 654.1 / 0.1.44 installed separately | All 1,314 native/UI records, three archives, signatures, preserving upgrade and normal restart verified; physical alert qualification pending |
| Family iPhone/iPad development app | 637.1 / 0.6.34 | Separate test app; approved incoming MeshCore save/notification ledger verified; remaining hardware matrix pending; regular Family 47.6 untouched |

### Native chat navigation follow-up

Both simulators reproduced blocked interaction after a native fragment route
and draft loss when the same chat was reopened. The focused repair preserves
the existing page for authenticated same-document links and retains a genuine
reload for explicit Retry or recovery. Original failures and regression checks
are retained. The repair passed all 427 actual native cases on each simulator;
full interface qualification remains required. The initial full run stopped in
normal-launch/cleanup commands before UI journeys, and one large-iPhone job was
not allocated an ARM runner. Original failures and GitHub capacity annotations
are retained. The bounded controller repair keeps the original 180-second
startup requirement and mandatory successful cleanup; all 15 UI journeys per
display remain required. Three 658.1 archives passed binary/runtime checks, but
are not installed. 654.1 remains the last installed candidate. This is not yet
evidence of timely physical notification display or successful notification tapping.

The later Intel iPad run also found a contact-paste timeout. A bounded fallback
uses another text representation from that same explicitly pasted item and
cancels both reads on completion or cancellation. It preserves the default
15-second and 16 KiB bounds. Four added native checks bring the required full
suite to 446 cases per display; Xcode qualification remains pending. No failed
or canceled job is counted as a pass, and no replacement is installed yet.

### Android and desktop evidence

The neXt candidate is immutable source
`e009accb38bd4308fac27d4927a4b3d9d5a09cff`. All desktop platforms share
0.1.44. Both Android editions retain the existing signing key, and the updater
manifests retain the existing trusted signing identity.

- DOMPurify **3.5.0**, Vue I18n **11.4.25**, packaged source and native libraries,
  all 25 original packages and 22 provenance subjects verified.
- The **exact signed Play APK** completed eight real hours on the 9: all **97
  bidirectional private Relay Chat rounds**, every expected Android notification
  record and four automatic saved-password rejoins after server restarts passed.
  Original settings, identity, contacts, messages and interfaces were restored.
  This covers screen-off private traffic over ADB reverse; it does not qualify
  eight hours of radio operation or physical network handover.
- Startup plus two real hourly messaging/voice announces passed on an isolated
  Android 16 emulator without manual announces or clock edits. A separate
  three-minute forced-deep-idle trial retained the process without a battery
  exemption, then delivered messages and a notification after waking. It does
  not establish incoming internet delivery during deep idle.
- Populated GitHub → Play → GitHub upgrades preserved settings, identity,
  contacts, history, attachments and Android UID. Fresh interface, notification
  opening and Android 16 service-recovery checks passed. The exact signed Play
  APK also passed three final visible cold starts on the 9. Tapping the actual
  Android notification opened the correct private room and message. Original
  data, all interfaces and regular Family were preserved after cleanup.
- Windows, macOS ARM/Intel and Ubuntu 26.04 runtime and visual checks passed.
  Ubuntu AppImage qualification uses the documented scoped setup with Chromium
  sandboxing enabled. Windows lacks Authenticode; macOS lacks Developer ID
  signing/notarization. These limitations remain in the installation guides.
- CI, Security, Scorecard, Android/native builds and exact-source mutation checks
  passed. Release qualification measured backend **59.84%** and frontend **52%**;
  both exceed the unchanged **50% minimum**. These measured scores are not the
  thresholds. The subsequent main-branch [scheduled mutation run](https://github.com/HK1200/Meshchat-neXt/actions/runs/47664072971)
  also passed all five backend shards, frontend mutation and the combined check;
  its backend score was **57.7%**, above the same 50% minimum.
  Both private and real public updater checks selected eight platform/architecture
  combinations and downloaded, verified and staged ten unique payloads. Public
  transport checks used unchanged updater code and disposable profiles; they
  did not launch installers over owner apps.

Family candidate source is
`f153f987ba41d8875095b63c13935a4f0d6f6ea2`. Its same-key Android packages,
packaged runtime and populated cross-edition upgrades passed. All existing
settings, contacts, messages, Reticulum identity, SIP credentials and boot
choices were preserved. GitHub builds retain guardian-approved rooms and Relay
Chat; store builds continue to exclude them. The old preview transfer feed
remains frozen at its original migration release. The real Java URL generator,
regular stable feed, production metadata, frozen preview feed and exact
81,083,410-byte signed APK download all verified.

### iPhone and iPad evidence

### Current iOS notification qualification

The new candidate **654.1 / 0.1.44**, source
`7b31256aeaece5affaef2b88bb1b61e042bc243c`, passed the complete
[iPad](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47958255481),
[compact iPhone/archive](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47962999386)
and [large iPhone](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47963022948)
runs. The original artifacts, 59 exact compiled test sources, **423 native and
fifteen actual UI cases per display**, complete UI plans and mandatory standard
cost-8/reply-ticket policy were independently checked: **1,314 passing records**.
The first compact attempt's upstream download failure remains retained; only its
successful attempt-2 native job counts. Original successful archive jobs remain
bound to attempt 1. No failed attempt has been relabeled as passing.

Normal, inspection and unsigned App Store archives passed separate integrity
checks. The same-key personal preview is signed and all **92 executables and
5,669 ordinary sealed resources** verified; its temporary key file is removed.
The same-key **639.1 → 654.1** upgrade is now installed separately. All **6,878
saved files** were byte-identical before first launch. The visible WebKit
conversation/composer and a fresh normal restart passed. All thirteen original
Reticulum messages, two contacts, identity, native/web preferences and map
remained intact; only the expected automatic-announce timestamp advanced. Both
Family apps' checked state, identities and preferences remained byte-identical.
The initial unavailable-local-API attempt stopped before installation and remains
retained; a normal foreground activation recovered that same process before
the successful retry. Physical locked-screen alert timing and a responsive
notification tap still require their own new device trial. The 639.1 failures
below retain their scope; this is not a public Apple release qualification.

The separately installed neXt app is **639.1 / 0.1.44**, source
`5f3c2d15d8360fa0917e11cda776719c194d5753`. Its **420 native and fifteen UI
cases on each of three displays** passed. All **1,305 actual records**, exact
compiled sources, original artifact digests and all UI plan entries were
independently verified with no failures or skips. The standard cost-8 and
reply-ticket policy remains mandatory. CI, Security and Scorecard passed; the
full host suite recorded 1,209 passes, eight platform skips and six subtests.
Normal, inspection and unsigned App Store archives passed their separate
integrity checks, including 91 framework seals, 10,269 native code pages, five
negative controls and four privacy manifests each. The Python runtime is
unchanged from 634.1.

The existing-key **634.1 → 639.1** upgrade preserved all **10,677 saved files**
before first launch. The actual conversation/composer and a fresh normal restart
passed. All thirteen original Reticulum messages, two contacts, identity,
native/web preferences and map remained intact; only the expected automatic
announce timestamp advanced. Both Family installs' checked state, identities and
preferences remained byte-identical. Regular Family **47.6** and Family Mailbox
Test **637.1** were not launched or updated during this qualification.

The previous 634.1 locked MeshCore trial remains a failure: its exact message
reached the actual inbox and OS-acceptance ledger, but the owner saw no alert or
Notification Center entry. Read-only inspection retained the same process and
did not launch or HTTP-wake neXt. A preference-file modification time is not a
delivery timestamp. The separate 628.1 tap crash was repaired by completing the
actual notification delegate callback on MainActor in both iOS apps.

Build 639.1 adds missing Notification Center retention for foreground alerts and
a bounded private report of OS policy, submission/completion timing, default
taps and inbox-refresh failures. It does not claim actual system display time.
Direct iPad readings confirm all basic notification switches enabled and
Scheduled Summary disabled. Fairside J initially failed to reconnect; a bounded
same-radio Android comparison succeeded, followed by recovery on the iPad.
Original settings were restored and no pairing changed. The reconnect cause is
not yet established. In the new physical trial, the owner observed the alert
and its correct Myelbowhertz chat, and exact inbox/response records were retained.
The native submission nevertheless occurred about twenty-six minutes after inbox
persistence, following repeated local-listener connection refusals. Captured
render/input and read-marker checks also remained incomplete. **Timely alerts and
fully responsive notification opening remain unqualified.** Source
`750d1422de63be5a6719b3e4bf50346330ee22dd` adds bounded listener recovery without
request replay. Both phone displays passed all 438 cases. The iPad's native
423 cases passed, but a UI journey completed after its four-minute budget and
failed the overall qualification. Test-only follow-up
`327e76adc4f1276f81701c017b1622fdc3b43430` preserves every assertion and gives that
journey the bounded ten-minute harness allowance. The later complete 654.1
qualification and preserving installation are recorded above.
See the [current audit](../ios/NEXT_FEATURE_PARITY.md) for the retained failed
intermediate runs and their scope.

The same actual **639.1** iPad completed a private real-GPS trial: one awake and
two fresh physically locked signed Reticulum updates, no iPad queries during the
locked observation, the original fifteen-minute expiry, a ninety-second quiet
post-expiry window, and explicit Stop followed by forty-five seconds of silence.
The host receiver stopped after its initial owner-confirmation timeout and
resumed later; this retained coverage gap prevents a claim of uninterrupted
fifteen-minute reception. The final native state, original contacts/four peers,
disabled source and background-sharing choice were verified restored. Both
Family installs' checked state, identities and preferences remained unchanged;
no radio settings or pairings changed. A separate awake MeshCore GPS delivery,
explicit Stop and forty-five-second silence also passed on 639.1, with the
original policy restored. Locked-screen MeshCore expiry, real network handover
and a physical iPhone remain separate gates.

Family's matching notification callback repair passed 102 live cases per
simulator plus two preview checks. Its same-key 588.1 → 637.1 upgrade preserved
all 41 saved test files. Its first awake approved private MeshCore reception
saved exactly once and entered the native notification ledger, preserving all
37 original messages, seven contacts, radio/location settings and identity.
Physical locked-screen display, LoRa and the rest of its new-build hardware
matrix remain unqualified. Apple enrollment stays on hold.

### Earlier 628.1 messaging qualification

The preceding separately installed neXt preview was **628.1 / 0.1.44**, source
`5de1cb9226d9ee7f837f53c4e3e05a0a0ad39029`. It includes three additional
messaging repairs:

- A queued message can be canceled durably, including across restart. Retrying
  a failed or canceled outgoing message preserves its text, attachments and
  quote, then replaces the old failed bubble after the new message is saved.
- Journaled replies attach a current LXMF reply-ticket stamp before submission.
  A private test reproduced a transport receipt without receiver acceptance on
  the old code, even over a direct local connection. The repair passed against
  a standard receiver enforcing stamp cost 8, including exact signed file,
  photo and quote preservation. This finding does not establish the cause of
  earlier public-peer connectivity problems.
- The neXt simulator peer enforces standard cost-8 stamps and offers reply
  tickets. Each of the compact iPhone, large iPhone and iPad passed all 410
  native and fifteen UI cases: **1,275 independently verified original test
  records**, with no skipped or failed cases. Earlier failed test taps and
  the cold system Files launch remain retained; the repairs kept every
  behavior assertion.

The [full phone/iPad and archive run](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47715149761)
and [large-phone run](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47715153367)
both passed, along with the ordinary, inspection and unsigned App Store
archives. The same-key 619.1 → 628.1 iPad upgrade preserved all **9,991 saved
files** before first launch. Native password-boundary and full-profile
backup checks passed on the new iPad build. Its visible messaging interface
and fresh normal restart passed; all thirteen messages, two contacts,
identity, preferences and the map remain intact afterward.

Actual iPad ↔ Android 9 messaging passed over the existing public peers,
including a second iPad reply. Acceptance was verified in each saved recipient
inbox as well as the sender receipt; the 9 retained its inbound stamp cost 8.
Only the labeled test messages were removed, and the original contacts,
conversations and peer settings were preserved.

Fairside J passed a fresh battery read and both explicit and enabled-profile
software reconnects on 628.1. Private MeshCore messages also reached both saved
inboxes between the iPad and the 9 with delivery receipts. The two labeled RF
messages were retained without altering existing history. These are awake-device
checks, not physical power-cycle qualification. RNode 2250 had not recovered
at that point; the subsequent LoRa round trips, locked-screen receipt and
owner-confirmed alert are recorded in the newer parity audit. No pairing or
radio parameters were changed.

Family's stricter [iPhone/iPad messaging run](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47723544795)
passed all **99 cases on each simulator**. Both original result packages were
independently checked against the exact test source and the embedded mandatory
cost-8/reply-ticket receiver policy; no cases failed or were skipped.

That earlier qualification preserved regular Family 47.6 and the then-installed
Family Mailbox Test 588.1 with byte-identical saved state, identity and preferences. Only the unused test process was closed to
avoid competing radio sessions; regular Family was not started or stopped.
Apple enrollment remains on hold.

The earlier iPad preview was **619.1 / 0.1.44**, source
`cf6bd6e40b4e003967c6040e49ed000dfeb0aab7`. The backup fixes handle an alternate
Foundation directory spelling, reject passwords outside AppleArchive's supported
encoded length before copying the profile, and end keyboard editing before file
actions. Descriptor-rooted traversal does not follow symlinks. The screen and
worker share the 20–256 UTF-8-byte password rule without changing the password or
archive format. A visible Done typing button clears both SwiftUI focus and UIKit
editing.

Native SDK round trips in
[47622653999](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47622653999)
verified the password boundaries. All **86 native backup cases on each
simulator** passed on the underlying password-fix source `f3c4484` in
[47622958668](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47622958668),
with original pass records and component hashes independently verified. The
preceding path-only fix passed all 80 cases on each simulator; it is historical
evidence, not a substitute for the expanded password checks.

The same-key **610.1 → 619.1** iPad upgrade preserved all **9,309 saved files**
byte-identically before launch, including Documents and retained recovery setups.
Five supported password shapes completed on-device encryption, both out-of-range
cases were rejected clearly, and a complete disposable encrypted profile export
succeeded. The app removed its new export without fetching its contents or
restoring anything. All thirteen messages, two contacts, identity, maps and
native/web preferences remained intact after both export and final normal
startup. Both Family apps' checked state, identities and preferences stayed
byte-identical. Only the expected automatic announce timestamp advanced. No owner
password was requested, recorded or uploaded.

The owner subsequently completed **Save backup to Files** in 619.1 and
confirmed that the file was saved and the backup screens closed. This verifies
the physical encrypted-file save interaction. Other share destinations and a
physical import/restore remain separate checks; no owner setup was restored.

The actual WebKit conversation and composer rendered readably. A second launch
without diagnostic or inspection flags produced fresh completed render records
with 42 visible controls after the old process stopped; its authenticated backend
was healthy. The owner-data capture remains private and is not a store image.
The earlier **607.1 → 610.1** upgrade's 4,574-file proof remains retained as
historical evidence. No owner profile has been restored as a test.

A separate same-build actual-iPad transport test interrupted a **2 MiB signed
attachment in both directions**, closing only its private TCP connection after
64 KiB. Each transfer recovered automatically and delivered the complete file
once with matching bytes, without another Send. The incomplete outgoing file
was never marked delivered; the incomplete incoming file did not enter the
inbox. Existing public peers remained enabled. The temporary contact,
conversation and peer were removed; original contacts, message content,
attachments and peer settings were preserved. Both Family apps and all checked
identities, preferences and maps remained byte-identical. This tests the app's
transport APIs, not physical Files gestures, a Wi-Fi handover or radio delivery.

The current backup keyboard repair, source
`cf6bd6e40b4e003967c6040e49ed000dfeb0aab7`, passed all **425 cases on each
of three displays**: compact iPhone, large iPhone and iPad. The complete
[phone/iPad and three-archive run](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47639022825)
and [large-phone run](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47639025534)
both finished successfully. Every original artifact digest, all 410 native and
fifteen UI case records per display, and each complete UI plan were independently
verified against the exact compiled source. Done typing must actually close the
keyboard; the real Files save, import, decryption and cold restore pass on all
three. The fix clears SwiftUI focus and UIKit editing, with a visible navigation
control as well as the keyboard accessory. No UI assertion was removed.

The preceding [complete run](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47630394420)
on source `00f5bf2405577c1b09fbae9fea37dd60b9e43364` passed all **425 cases on
each simulator**: 410 native checks and all fifteen UI journeys. The real Files
save/import/decryption/cold-restore flow passed on both devices. Both original
artifact digests, all 425 actual case records per device and the complete
fifteen-case UI plans were independently verified against the exact compiled
source. Earlier launch and missed-switch-tap failures remain
retained. The corrected gesture requires the actual switch state before editing
or hiding the synthetic password; no UI assertion was removed.
Physical Files/share gestures remain a separate gate; no owner profile has been
restored during these checks. The developer-only backup diagnostic hook is
excluded from production executables.

All nine current light-chat, dark-chat and contact-QR originals were exported
without rebuilding the app or editing the images. Exact hashes and native
1206×2622, 1320×2868 and 2064×2752 dimensions verified. All nine were visually
reviewed for readable text, complete composers and unobstructed QR codes. Eight
are listing candidates. The iPad dark capture shows the saved conversation with
“No path” immediately after restart; retain it as recovery evidence rather than
a primary connected-chat image. Earlier 414-case results, failed attempts and
older scenes remain retained; they do not replace this current qualification.

The earlier fully qualified 600.1 baseline is source
`816e51366a33ddb1fe85fbfb9de5a800e6ecbf82`.
[Fresh Xcode qualification](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47579040133)
passed **414 actual cases on each simulator**: 399 native checks and all fifteen
interface journeys, with no skips, omissions, failures or reused results.
The real encrypted Files save/import/decryption/cold-restore journey passed.
All three original archives and their reconstructed runtime/native payloads
verified; all 1,168 host tests passed with seven platform skips and six subtests.

The same-key iPad upgrade preserved all thirteen messages, two contacts, saved
settings, identity and non-cache files. Live announce and network-cache changes
were reconciled explicitly. Fresh WebKit captures showed the conversation and
readable composer; complete native-screen capture remains separately
unqualified. Compiled offline-map rendering passed 104 tile requests and exact
selected-map preservation after container relocation. Actual Add Hub, Join and
Send controls completed twelve private room round trips across eleven socket
outages, including thirty seconds offline, without manual rejoining or duplicates.

The 600.1 baseline passed a **two-hour actual background return**. All three
fresh WebKit captures showed the saved conversation and readable composer; all
original settings, identity, contacts and messages were preserved. This does
not qualify incoming traffic while fully suspended.

The actual composer and Send button completed a signed text round trip with a
16,384-byte file and a valid PNG. Both replies reopened with exact attachment
bytes and readable previews. The fixture selected synthetic files through the
real HTML file input; it did not operate the native Photos or Files picker.
Original messages, attachments, contacts, peers and preferences were restored.

Both directions of a private Reticulum call passed ten measured native audio
intervals, covering the four selectable profiles, remote profile changes and
remote hangup. Capture, receive and playback flowed, with no dropped playback
bytes in those intervals. This exercised the authenticated call API and native
audio bridge; it does not establish subjective speech quality, a locked-screen
call alert or the visible call controls. Real camera/Photos/Files picker,
speech-quality, headset, interruption, physical iPhone, radio and locked-screen
network tests remain separate gates.

Family's fresh shared-packaging qualification passed all four simulator suites
in [47630518464](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47630518464):
99 live and one preview case on each device, without failures or skips. All
original artifact digests and every expected passing case record were verified.
The Family app/runtime source remains unchanged from released source `f153f987`.
The earlier final-tag device **588.1** and unsigned App Store **589.1**
archives separately verified all 35 first-party modules and 90 framework seals. Six actual
final-tag listing captures passed visual review at three display sizes.
The same-key upgrade installed **588.1** over Family Mailbox Test **541.1**.
All sixteen saved files were byte-identical before first launch, including its
identity, seven contacts, thirty-one messages, connection profiles and native
preferences. The complete support folder and Documents were backed up first.
Regular Family **47.6** and neXt **600.1** retained their original state,
identity and preferences. The upgraded test process stayed running and every saved state field remained
unchanged. Apple's accessibility inspector read the actual home controls;
RNode subsequently reconnected and reported 100% battery. Current-build real
LoRa delivery passed both directions. A deliberate physical-lock trial waited
forty seconds with no iPad query, saved the signed private message exactly once
and added its native notification ID. The owner confirmed the actual generic
new-message alert before opening Family. All saved profiles, approvals, identity
and original history were preserved; regular Family and neXt remained unchanged.
MeshCore recovered on the unchanged saved profile and reported 4.20 V after a
competing Android client released the companion. A fresh approved incoming
MeshCore message was saved exactly once and added its notification record.
The separate physically locked MeshCore trial also passed with an actual alert
confirmed before opening Family; the actual iPad chat reply reached the Android
receiver once with a matching Delivered receipt. Both radio trials preserved all
original data and restored the Android receiver's original disconnected selection.

The guardian-started fifteen-minute location session delivered two fresh updates
while physically locked, at five-minute intervals at rest. No fresh fix arrived
for over two minutes after expiry. A subsequent saved-state read, still before
unlock, confirmed the backend had cleared the sharing deadline to zero. No
original message, contact, radio profile, approval or identity changed, and
telemetry created no chat message. The locked receiver observation made no iPad
queries. Native GPS capture stopping was not independently measured. These are
current 588.1 observations, rather than substituted historical results.
Whole-device capture timed out; native picker, remaining visual checks and
suspended internet delivery retain their separate gates.

### neXt app icon and runtime privacy follow-up

Inspection of the actual signed 610.1 app found no primary icon declaration or
compiled asset catalog. The added catalog reuses the unchanged released neXt
vector as an opaque 1024-pixel icon. Its source and output hashes are recorded.
The strengthened gate requires both iPhone and iPad icon declarations, their
referenced PNG resources and `Assets.car`. The normal, inspection and unsigned
App Store neXt archives passed in
[47625453783](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47625453783).
The three neXt archives and Family's unsigned App Store archive also passed
with the reviewed framework privacy metadata in
[47627321425](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47627321425).
That whole run failed during simulator builds because the new audit encountered
Apple's injected test frameworks; its archive successes do not qualify the
simulator tests.

The actual packaged runtime contains four frameworks that import covered file,
clock or disk-space APIs. Each now receives its own reviewed privacy declaration;
an app-level declaration alone does not cover those dynamic libraries. The
build audits the packaged C imports before any change, preserves sufficient
upstream metadata and notices, rejects unexplained imports and refreshes only
the affected signatures. The scope is these reviewed required-reason C APIs,
not a claim of a complete privacy or App Store approval audit.

The independent Apple-runner proof passed in
[47628430313](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47628430313).
It reproduced the missing declarations in the original unsigned archive,
added and verified all four manifests and signatures, and confirmed that every
other bundle file stayed byte-identical. It ran no application and used no
owner data or Apple credentials. Its seven simulator-only Apple test-framework
exceptions were checked against the active Xcode SDK's actual identifiers,
executables and versions; device/production builds reject those frameworks.
The immutable neXt and Family production downloads were also independently
verified: all 91 native-framework seals and 10,269 code-page digests passed in
each, including the newly sealed upstream Python framework. Five tamper controls
were rejected for each archive, and all four embedded privacy declarations
matched their reviewed policies exactly. Neither package was installed or
submitted to Apple. All 56 local archive and privacy checks passed. Full
current-source iPhone and iPad qualification remains tracked separately.

### Distribution gates

Freshly reloaded Play Console pages on December 6 show both Alpha tracks
active and **Available to selected testers**: neXt **49 (0.1.44)**, released
December 5 at 7:47 PM as displayed by the console, and Family **48 (0.6.34)**,
released at 7:45 PM. Both publishing pages had no unpublished changes. The
earlier check recorded 12 continuous opt-ins at 13 days. A later authenticated
check showed both minimum-12-tester and 14-day tasks completed and enabled both
production applications.

Both production-access applications were submitted and visibly acknowledged
by Google on **December 6 at 10:14 PM Pacific (neXt)** and **10:17 PM (Family)**,
December 7 UTC. Each dashboard states that Google has the application and is
reviewing it, usually within seven days, occasionally longer. The answers use
observed household feedback and verified Android evidence; they do not claim
per-tester analytics or that every tester exercised every feature. Neither
production track has been published yet. Production-access approval is still
required before preparing those rollouts.

The existing approved bundles were also reused for the internal
test tracks on December 6; both now show the same versions as available to
internal testers, with no additional device exclusions. These are actual
continuous opt-ins, not email-list sizes.

Apple enrollment remains on hold. Reliable suspended APNs/PushKit alerts require
Apple-enabled signing, an explicitly configured provider and real device tests.
A physical iPhone, remaining device feature checks, final listing captures,
TestFlight and App Store review remain Apple launch gates. An unsigned archive
or a connected TCP socket does not prove suspended incoming calls work.

Use the [iOS setup and recovery guide](IOS_SETUP_AND_RECOVERY.md),
[Family parity audit](../ios/FEATURE-PARITY.md) and
[neXt parity audit](../ios/NEXT_FEATURE_PARITY.md) for feature-specific evidence
and remaining work. Historical results below retain their original build and
scope; they never substitute for qualification of a replacement package.

<details>
<summary>Earlier build-by-build qualification records</summary>


## Archived coordinated qualification — December 5, 2026

These retained observations describe earlier candidates. The current status
above supersedes old pending-test and release statements in this section.

Public neXt remains **0.1.38** and public Family remains **0.6.33**. Pushed
source and staged installers are not yet public app updates.

The replacement neXt candidate is **0.1.44 / Android code 49**, immutable
source `e009accb38bd4308fac27d4927a4b3d9d5a09cff`. Android, Windows, macOS
and Linux share this version and retain the existing signing and updater
identities. It keeps DOMPurify **3.5.0**, Vue I18n **11.4.25**, the Android
startup/service and scheduled-announce repairs, and bounded Relay Chat reconnects.
All **501 local Relay Chat, actual transport and release-metadata checks** passed.
The six new message/action cases cover an active link with a pending room join,
a missing membership confirmation and a welcome that has not arrived. Formatting
and source-signature verification, including altered-message and wrong-signer
negative checks, passed. The source and immutable tag are pushed; builds remain
staged until the complete replacement qualification passes.

**0.1.42 and 0.1.43 are held and will not be published.** The 0.1.42 Play APK
exposed a real Android 16 failure: starting the connection foreground service
from `onStop` could raise `ForegroundServiceStartNotAllowedException`. The
service is now established while the activity is visible and retained through
screen-off and activity recreation; explicit Exit and restart still stop it.
Actual Android 16 Play-target-36 lifecycle trials passed before granting a
battery exemption, including destruction of the activity while backgrounded.
The replacement 0.1.44 Android 16 workflow also passed; the final signed APK
requires its own isolated and physical-device qualification.

The actual iPad then exposed a separate Relay Chat race after a ten-second TCP
interruption. The private reference peer received the post and sent its reply,
but neXt posted before its room rejoin finished and missed that reply. A new
regression failed on the old route. The 0.1.44 route checks room readiness before
the first send as well as any bounded reconnect wait. It does not replay commands
or uncertain sends. Family already requires its own identity in the room's
member set; all sixteen focused reconnect and approval-isolation checks passed
on its exact 0.6.34 source.

The superseded 0.1.43 phone diagnostic stopped deliberately after **15 successful
bidirectional rounds** when the replacement source was ready. Its original
settings, identity, contacts, messages and interfaces were verified preserved;
its private hub and device mappings were removed and regular Family was
unchanged. This is **not an eight-hour pass**. A separate read-only emulator
received both real scheduled text and voice announcements after one hour with
the screen off and no manual announces; that superseded diagnostic was also
stopped through its cleanup handler. It does not qualify two hourly cycles of
the replacement APK. The earlier 0.1.41 eight-hour result cannot qualify 0.1.44.

The 0.1.44 candidate has now verified all **25 original packages and 22 signed
provenance subjects**. The real private updater verified eight platform selections
and staged ten distinct payloads. Fresh startup and real notification opening,
populated GitHub → Play → GitHub upgrades, and the final signed Play build’s
screen-off/service-recovery checks passed. Original Windows, macOS ARM/Intel and
Ubuntu 26.04 desktop captures were inspected; their existing sandbox protections
remain enabled. The Ubuntu AppImage result uses the documented scoped setup.

The exact signed Play APK upgraded the 9 in place and passed three real cold
starts, preserving its complete saved setup and regular Family. Its new **full
eight-hour private screen-off Relay Chat test** started at **17:44 UTC on December
5** and cannot finish before **01:44 UTC on December 6**. It requires 97
bidirectional rounds, every matching Android notification and four automatic
server-restart recoveries. This does not qualify radios, forced Doze or network
handover. The exact signed Play APK also passed startup and **two actual hourly
text/voice announce cycles** on an isolated screen-off Android 16 emulator. Both aspects
arrived at approximately 3,600-second intervals, without manual announces, clock
edits or idle device probes; the owned receiver was stopped afterward. This
does not qualify forced Doze or radio delivery. Final visible phone
startup/notification opening and the repaired actual-iPad reconnect matrix remain
gates. Older positive reports do not replace these results.

The exact-source CI retry passed. Two later test-only repairs remove a one-second
call-duration assertion race and check the owned upload file object instead of
a descriptor number that another thread can reuse. App and build inputs remain
byte-identical. Main CI, Security, Scorecard, Android and native builds all passed.
One exact-release mutation shard hit the original descriptor assertion during
its clean baseline. Its bounded retry passed, and all five backend shards, the
combined score check and frontend mutation are now green. The backend score is
59.84% and frontend score 52%, above the unchanged 50% floor. No threshold was
lowered. The staged all-platform build is
[47541802294](https://github.com/HK1200/Meshchat-neXt/actions/runs/47541802294);
the passing Android 16 source check is
[47541816973](https://github.com/HK1200/Meshchat-neXt/actions/runs/47541816973).

The Family candidate is **0.6.34 / code 48**, source
`f153f987ba41d8875095b63c13935a4f0d6f6ea2`. Same-key Android packages passed
populated GitHub → Play → GitHub emulator upgrades with identity, settings,
contacts and history preserved. Its iOS runtime passed 99 live and one preview
case per simulator at `21d49c7`; the final tag changes only an Android
optional-description fallback and release notes. Exact final-tag unsigned
588.1 device and 589.1 App Store archives verified all 35 first-party modules
and 90 native-framework seals, including negative controls. The actual App
Store compile configuration excludes rooms and Relay Chat; GitHub builds keep
them. Six final-tag store screenshots passed visual review at all three display
sizes, without keyboards or notifications obscuring the content.

The separate neXt iOS qualification is **593.1 / 0.1.42**, source
`076eae746122f62f071dbe8a6aee2a4dec6e5c48`. Both Apple Silicon simulators
passed **393 native and 15 UI cases each**; all **408 actual passing records**
per simulator and original artifact digests verified. Signed replies and the
offline-page save/cancel/restart checks remain intact. All three unsigned
device, inspection and App Store archives verified 607 adapted frontend files,
424 backend files, 57 additional source modules and 90 native seals, with
negative controls. The separate iPad preview was upgraded in place to 593.1: all 149 saved files,
13 messages and two contacts were preserved, and both Family snapshots remained
byte-identical. Real-iPad reconnect verification found the room-rejoin race described above; the repaired build needs a fresh device run. The personal
inspection build is separate from Release/App Store builds.

The new **594.1 / 0.1.44** iOS candidate uses source
`c870dc76c7931de3ef643e5dba2775b537fbea90` and the exact verified neXt 0.1.44
wheel/frontend inputs. Its complete host suite passed **1,153 tests**, seven
platform-dependent skips and six subtests. All 67 frontend/archive fixture checks
passed. The authenticated original input-collector artifact was verified before
[Xcode run 47551269787](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47551269787)
requested both full simulator suites and the device, inspection and unsigned App
Store archives. The three archive jobs passed. The iPad's 393 native checks and
eight earlier UI journeys passed, but its encrypted-backup UI journey failed:
the saved file remained in Apple's picker after a tap. This is not a complete
native qualification, and 594.1 was not installed.

The follow-up **595.1 / 0.1.44**, source
`426bb5c01ebcee4e76baaf9f0ef4e8de64f44768`, changes only test/report code. It
waits for Files' actual navigation state, taps the visible document icon and
retains the real import, decryption and cold-restore assertions. The diagnostic
collector now accepts the native producer's bounded optional timestamp while
still rejecting unknown/private fields and invalid times. Three positive
regressions fail before that repair and pass afterward; all 33 focused report
and UI-harness checks passed, with five subtests. New original results from
[both simulators and all three archives](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47555887104)
were collected again. The iPhone passed and all three archives built, but the
iPad still failed the actual file-acceptance assertion. That failed result is
retained; 595.1 was not installed and is not a complete native qualification.

The new **596.1 / 0.1.44**, source `82b8c97`, replaces the SwiftUI backup importer
with Apple's native document picker while retaining single-selection,
security-scoped reads, size/path validation, authenticated decryption and the
explicit cold-restore confirmation. The complete real export → Files → import
→ decrypt → restart journey remains required on both simulators. Two additional
native cases cover completion once, cancellation and invalid selections.

The actual iPad also confirmed an offline-map session fault: the same bundled
tile returned **403** when credentials were omitted and **200 / valid PNG** with
the local session. The native repair carries that session only on GET requests
for the exact local map-tile endpoint. External tile services, other ports,
other APIs and mutation requests retain their caller's policy. Fifteen checks
exercise the production script; the baseline fails and the repair passes.
Temporary application of that exact script drew real map geography on the iPad;
all temporary changes, map settings and both Family snapshots were restored.
This is a causality check, not qualification of the newly compiled build.

All **1,168 host checks** passed on the clean 596.1 source, with seven platform
skips and six subtests. Its [fresh Xcode run](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47561798513)
built the device, inspection and unsigned App Store archives. Both simulators
passed all **397 native checks**. The iPhone failed the real Files import with a
retained provider permission error; the iPad passed the backup/restore journey
but failed to locate the visible Done control after its location permission
prompt. This is not a complete qualification and 596.1 was not installed.

The following **597.1** failed a premature display-option assertion before the
picker was presented; its actual copy-import UI was never exercised. That check
was moved into the real displayed Files journey, and the location test now
scopes Done to its actual navigation bar without removing any GPS, signed-reply
or Stop-sharing checks. **598.1**, source `39168f1`, passed the iPhone's 398 native
checks but stopped before import on a visibly blank system share sheet. Its
original recording and accessibility tree show no Save to Files activity. The
iPad passed all **413 actual case records**—398 native and all 15 UI journeys,
including the real backup restore and location Stop control. Its original
artifact digest and expected source cases verified independently; the overall
598.1 candidate remains held because the iPhone failed. The underlying reason
Apple's remote share sheet stayed blank has not been established.

The new **599.1 / 0.1.44**, source
`0877235ee0771cb145ff9414e2d273bcb6fd458c`, adds an explicit **Save backup to
Files** action using the native copy-export picker. The encrypted original stays
in private staging and the separate sharing action remains available. The real
system save → file selection → authenticated decryption → cold restore journey
remains required; no test-only import or direct profile write replaces it.
All **1,168 host checks**, seven platform skips and six subtests passed on the
clean source, after 50 focused checks.
[The new Xcode run](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47575201402)
requires every **399 native and 15 UI case record** on each simulator plus all
three original unsigned archives. Both simulators passed all 399 native checks
and all three archives built, but the backup UI case failed later: iPhone Files
was already displaying the saved archive in the correct local root, and the
iPad had restored successfully and visibly showed the retained original setup.
The helper did not recognize the first root title and a global button query
timed out in the second case. The original recordings and checksums are retained;
599.1 was not installed or treated as a complete pass.

**600.1**, source `816e51366a33ddb1fe85fbfb9de5a800e6ecbf82`, changes only the
UI test: recognize the existing Files root and scope controls and short gestures
to the actual native backup Form. No timeout was increased and every save,
import, decryption, cold-restore and retained-setup assertion remains. All
1,168 host checks and 50 focused checks passed again.
[The fresh full Xcode run](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47579040133)
passed all **414 actual cases on each simulator**: 399 native checks and all
15 UI journeys, without failures, skips or reused results. All three original
archives, reconstructed runtime payloads and native framework seals verified.
The same-key personal test package passed all 92 Mach-O signature checks and
5,662 resource digests before upgrading only the separate neXt preview.

Build **600.1** is now installed on the actual iPad. Every saved message, contact,
identity, preference and non-cache file was preserved. The original byte-only
comparison correctly reported differences from live network activity during
installation; a full column-by-column check verified all 13 messages, two
contacts, read state, voice settings and call history. The differences were the
automatic announce timestamp, public announce/stamp-cost caches and validated
peer ratchets. No owner data was overwritten to make the comparison pass.
Both Family apps' saved state, identity and preferences remain byte-identical.

Fresh captures at 15, 45 and 90 seconds show the original conversation and
unobscured composer. These are actual WebKit viewport captures, not full-device
screenshots; Apple's stalled screenshot service remains unqualified. The
compiled map passed **104 successful local tile requests**, with visible
coastline pixels and the exact original selected-map bytes. The only map-setting
difference was Apple's data-container relocation; its new path matches the
actual installed container and all other map settings remain identical.

The actual iPad **Add Hub → Join password room → Send** interface passed twelve
posts and twelve replies across eleven real private-socket outages, including
30 seconds offline. Every post reached the standard private hub exactly once,
its reply appeared once, and the saved room key rejoined without manual action.
The test removed its temporary room and peer and verified original messages,
contacts, both Family apps' saved data and all native identity/preferences.

A controlled **two-hour background-return** observation started at
00:26:58 UTC on December 6. It remains in progress and does not qualify fully
suspended incoming calls or APNs. The final current-build composer/file/photo
round trip is prepared to follow it. Regular Family **47.6** and Family Mailbox
Test **541.1** are unchanged.

A separate [read-only result export](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47588572908)
recovered unedited full-display captures from the exact passing 600.1 simulator
results. Both original artifact digests and the retained screenshot hashes
verified. iPhone 6.3-inch and iPad 13-inch layouts show an unobscured composer,
without keyboard or notification overlays. Empty test conversations are retained
as layout evidence, not treated as final populated marketing screenshots.

Both verified release drafts are staged privately: neXt has all 29 assets and
Family has all four. Every uploaded size and GitHub digest matches the staged
original; public latest releases and updater feeds remain unchanged. Family's
actual Java-generated `family-stable` update path and the frozen old-package
transfer manifest passed the existing preflight check; the regular-app pointer
will advance separately from the preserved legacy feed at publication. The Play
bundles and matching diagnostic symbols are saved as closed-test drafts, not
submitted. Publication still requires the remaining exact-build checks above.

Native tests use authenticated, read-only collection of the exact staged
inputs, so they can run before public URLs exist. Main still integrates the
last public neXt runtime. It must move to verified **0.1.44** inputs before
publishing the coordinated integration; held 0.1.42/0.1.43 URLs must never become its
default.

Regular Family and saved device setup remain protected. Apple enrollment stays
on hold. Fully suspended push/call alerts and a physical iPhone remain
unqualified; simulator and foreground results do not replace those checks.
See the [current iOS audit](../ios/NEXT_FEATURE_PARITY.md) and
[setup/recovery guide](IOS_SETUP_AND_RECOVERY.md). Older entries below retain
historical results and failed attempts.

Last reconciled: December 5, 2026 (UTC). This is the current gate list; older
entries in the iOS audits retain historical results and failed attempts.

## December 4–5 qualification update

Both Apple Silicon simulator suites passed **388 native and fourteen UI cases
each**, without failures or skips, on source `1afb1f8`. Both original artifact
digests and all **402** actual passing case records per simulator verified. The
same-source unsigned device and App Store archives are **583.1 / 0.1.38**,
with 56 packaged first-party modules and 90 native-framework seals verified.
The Files export/import/cold-restore journey and private-peer isolation pass on
both simulators. Earlier failed attempts remain retained.

The separate physical neXt preview is now **583.1** on the iPad. Its same-key
upgrade preserved all **267 saved files**, thirteen messages, two contacts,
identity, preferences and four peers. Cold startup rendered the saved conversation
and readable composer at fifteen, forty-five and ninety seconds. Both Family
apps retained byte-identical state, identity and preferences.

The preceding **582.1** build passed a twenty-minute background return and
twelve signed private exchanges across eleven controlled TCP outages, including
exact file/PNG bytes and complete original-data restoration. Its later **two-hour
return failed visually**: the backend and saved data were intact, but the web
interface was blank. The original failure is retained. Build 583.1 adds bounded
recovery for a genuinely blank foreground page while preserving healthy forms
and drafts. Its fresh two-hour physical repeat passed: the saved conversation
and readable composer remained visible at fifteen, forty-five and ninety seconds.
Fresh diagnostics, every saved peer field, RNode settings, identity and both
Family snapshots independently verified. This is controlled background return,
not a fully suspended or physical-lock delivery claim. The older short pass was
not reused as this result.

Two read-only native UI cases passed on the actual iPad, including opening and
closing TCP settings without saving. The temporary runner was replaced with the
identical Family Mailbox Test package and every original test file verified.
These checks do not prove the web conversation, radio, calls or suspended alerts.
The seven-case panel attempt reached Apple's on-device passcode prompt; no case
ran before authorization expired. The exact test app and every original file
were restored. Those native UI cases remain unqualified. Independently, current
583.1 passed twelve signed private round trips across eleven TCP outages,
including exact file/PNG bytes and complete original-data restoration. Physical
picker/restore, real network handover, current hardware and physical iPhone
checks remain. Apple enrollment
stays on hold. See the [current iOS audit](../ios/NEXT_FEATURE_PARITY.md).

The coordinated neXt **0.1.38 / code 43** release is public, with DOMPurify
**3.5.0**, immutable tag `v0.1.38` at `b492884`. All sixteen pre-publication gates
passed. The exact official signed APK completed eight real hours and 97
bidirectional private Relay Chat rounds with every expected incoming Android
notification and four automatic server-restart recoveries. Final visible
startup and the actual notification tap passed on the OnePlus 9. Its original
setup and both Family installs were preserved. This is private, screen-off
Relay Chat qualification; the radio and network-change matrix is separate.

All 25 original build assets and three signed-provenance groups verified. The
public release contains those original files plus four signed updater/checksum
assets. Both public signed feeds offer 0.1.38, and the real updater downloaded,
verified and staged ten unique payloads for eight platform/architecture
selections. Disposable test profiles were removed; original packages and
installed app data were preserved. Populated in-place edition-upgrade tests
separately passed. The original failed upload and private draft-tag repair
records remain retained; neither required rebuilding the tested APK.

Play internal testers can obtain **43 (0.1.38)**. Its closed Alpha rollout is
approved and available to the selected testers, with the same bundle, accepted diagnostic symbols and
zero newly excluded devices. A closed-test submission is separate from
production access. The iOS 0.1.38 integration passed both native suites and
archives, and the separate iPad upgrade; see the
[current iOS audit](../ios/NEXT_FEATURE_PARITY.md).

The next coordinated Android/desktop candidate is **0.1.41 / code 46**, source
`5f54e1f`, with Vue I18n **11.4.25** and DOMPurify **3.5.0**. All original
platform packages, existing signing key, frozen dependency notices, provenance,
private updater selections, populated upgrades and exact-source mutation tests
passed. The actual Play APK also sent text and voice announces automatically at
two successive hourly intervals with the screen off; no manual announces or
clock edits were used. The final exact-APK eight-hour private Relay Chat run is
in progress. Final physical startup/notification-tap and actual desktop-window
checks remain publication gates. Later desktop verification commits change only
CI and tests, not the qualified application source or original package bytes.

The unpublished 0.1.39 notice-inventory failure and 0.1.40 Android startup
attempts are retained; neither replaced public downloads or updater feeds.
The current candidate retries a retiring TCP listener's temporary port conflict
before applying recovery for a persistent interface failure.

## Released Android and desktop builds

| Product | Current public version                                                                         | Verified release gates                                                                                                                                                                         | Distribution status                                                                                  |
| ------- | ---------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| neXt    | [0.1.38](https://github.com/HK1200/Meshchat-neXt/releases/tag/v0.1.38), Android code 43        | Sixteen release gates; matching platform versions; real signed public updater downloads; eight-hour exact-APK private Relay Chat run; final phone startup/notification tap and preserved setup | GitHub release and internal Play update available; closed Alpha update available to selected testers |
| Family  | [0.6.33](https://github.com/HK1200/Meshchat-neXt-Family/releases/tag/v0.6.33), Android code 47 | Existing signing key; public APK/feed hashes; GitHub → Play → GitHub in-place upgrades on the OnePlus 9 preserved settings, contacts, history and identity                                     | GitHub release and internal/closed Play tests available                                              |

The exact neXt 0.1.34 GitHub and Play APKs passed a populated physical
OnePlus 9 upgrade from 0.1.33, followed by same-version edition changes. Two real
signed messages, a valid PNG and file, all original message fields, contacts,
settings, interfaces, identity and Android UID survived. The disposable
conversation, contact and interface were removed afterward. All 400 packaged
Python modules agree semantically between the GitHub and Play builds, and all
464 nested native libraries match byte for byte. Both retain the existing
Android signing key and have debugging disabled.

Signed public manifests selected the correct artifacts for eight platform and
architecture combinations, and all ten unique payloads were downloaded,
verified and staged. The installed 9 also accepted the actual public updater
manifest and correctly reported that 0.1.34 was current. The full mutation run
on `17144c5` passed all five shards, the combined 58.1% backend threshold and
the frontend job. The mutation target, existing tests, workflow and dependency
resolution are unchanged on release source `c157abb`; this is scoped reuse,
not a claim that the mutation run executed on the later commit.

Ubuntu 26.04 installed-DEB and scoped-AppImage candidate checks passed with
Chromium sandboxing retained. The raw AppImage policy limitation remains in
the Linux setup guide. Android API-30/API-36 recovery passed with the existing
Background battery access granted. The exact signed target-36 Play APK also
passed fresh Android 16/16-KB startup and background recovery. Android 11
recovery with default battery policy remains unqualified: Android can restart
the process and then stop the service as idle. The failed default-policy and
unsuccessful startup-only experiment remain retained; the experiment was not
shipped. Disposable fixtures restored their battery policy and stopped.

At the refreshed December 5 observation, neXt **43 (0.1.38)** and Family
**47 (0.6.33)** are available to their internal and closed testers. Both live
Play dashboards show **twelve testers opted in continuously for eleven days**;
**Apply for production** remains disabled. Recheck before applying. The earlier
unpublished tags and original failed build/test records remain retained.

Family's GitHub edition retains approved rooms and Relay Chat. Its Play and
App Store editions exclude those features. The current-package updater offers
0.6.33; the frozen legacy feed still offers only the temporary 0.6.21 transfer
build. Neither app's public Android release is an Apple release.

## iPhone and iPad: development qualification

Keep regular Family intact and hold Apple enrollment. Use only the separate
test install.

| Area                        | Evidence already obtained                                                                                                                                                                                                                                            | Remaining launch gate                                                                                                                                                                              |
| --------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Family Bluetooth messaging  | 516.1 passed both radios and owner-confirmed locked-screen banners. 541.1 preserved the profiles and outgoing MeshCore receipt; fresh signed LoRa reception and the native notification ledger passed after isolating radio ownership                                | Current-source incoming MeshCore and locked/long-idle matrix; physical iPhone. A radio receipt alone does not prove reception on the 9                                                             |
| Family location             | Locked-screen updates and the Stop control passed on the separate iPad app                                                                                                                                                                                           | Current-source expiry/movement and actual map/picker gestures; keep sharing off outside an explicit test                                                                                           |
| Family calls                | Private SIP speech passed both directions with the 9; Reticulum and native call controls have simulator/device evidence                                                                                                                                              | Acoustic level, headset/interruption and locked incoming-call matrix on current source                                                                                                             |
| neXt interface and messages | Current 583.1 preserves thirteen messages, two contacts, four peers and identity; actual cold and two-hour return screenshots and both 402-case simulator suites pass. Its twelve signed private round trips, eleven outages and exact file/PNG transfer also passed | Finish longer idle, memory-pressure, real network changes and physical iPhone checks. The earlier 582.1 blank two-hour return remains retained; native panel tests await on-device authorization   |
| neXt radios and tools       | Native controls and private transport/runtime checks exist                                                                                                                                                                                                           | Family's hardware results do not qualify neXt's radio controls. Finish its actual-device radio, picker, interruption and recovery matrix                                                           |
| Suspended alerts            | Paired-radio wakeups and mock signed push hints passed separate tests                                                                                                                                                                                                | Real APNs/PushKit, deployed provider, entitlements and suspended-call tests remain; do not promise always-on TCP or SIP availability                                                               |
| Recovery                    | Encrypted settings/history/identity snapshots and staged restore are implemented; both current 402-case suites passed the actual Files export/import/cold-restore journey and private-peer restoration regressions                                                   | Physical Files/export/restore gestures remain; no owner profile was exported or restored as a test                                                                                                 |
| Wider desktop parity        | Nomad client, files, terminal, network diagnostics and rooms have native/runtime tests                                                                                                                                                                               | Static Nomad page/file hosting passed private protocol and Linux WebKit controls; finish native integration and remaining crawling/platform-specific tools. Menus alone do not prove functionality |
| Apple distribution          | Unsigned device/App Store archives and personal test signing are available                                                                                                                                                                                           | Apple enrollment, distribution signing, TestFlight and submission remain on hold                                                                                                                   |

## December 3 physical Apple verification

Regular Family is **47.6**, unchanged. Family Mailbox Test is **541.1 / 0.6.33**.
Its same-key upgrade preserved seven contacts, thirty messages, identity,
preferences and saved radio/location policies. A fresh private LoRa message then
arrived exactly once with a verified signature and an entry in the native
notification ledger. Both radios reported connected without changing profiles.
The controlled comparison paused only the 9's Family app for 97.3 seconds and
restored it afterward; regular iPad Family stayed byte-identical. This was an
awake-app check, not a new physical lock-screen-banner test. The unsuccessful
first LoRa attempt and second MeshCore receiver attempt are retained.

The separate neXt iPad preview is now **542.1 / 0.1.34**, with thirteen
messages, two contacts and four peers intact. Source `51a1e06` passed all
**305 actual cases on each Apple Silicon simulator**: 292 native cases and
thirteen UI journeys, without failures or skips. The original Intel
accessibility/boot failures and hosted-runner capacity cancellations remain
retained; they were not accepted as passing tests.

The same-source device and unsigned App Store archives passed, matching all
**416 backend files**, 55 first-party iOS runtime modules and 90 native
framework/resource checks. The same-account personal-signing upgrade preserved
all 259 existing saved files before launch. Cold startup returned a working
backend and visible conversation, with both Family apps unchanged. These checks
do not qualify fully suspended notifications or physical iPhone behavior.

The separate iPad preview also passed twelve signed message/reply round trips
across eleven controlled TCP outages of three, ten and thirty seconds, followed
by exact file and valid PNG delivery. Each original outgoing hash arrived once.
This was an authenticated API test with the app running, not a physical Wi-Fi
switch or locked-screen delivery test. The receiving fixture used the same
existing reconnect recovery as the application. Earlier bare-SDK receiver
stalls remain retained; the captured pending reply recovered when that existing
recovery hook was applied. All original neXt history/attachment fields,
contacts, identity and peer settings were restored, and both Family apps'
saved state, identity and preferences remained byte-identical.

Full encrypted-profile backup and cold recovery are integrated in development
source. All four ARM/Intel simulator configurations passed the 75-case component
suite, including committed SQLite snapshots, authenticated encryption, safe
paths, interrupted restores and old-notification baselines. The new complete
iPhone suite passed 371 native and fourteen interface cases on `f467968`;
the iPad's then-pending system-alert query repair has since passed the complete
385-case suite, as recorded in the December 4 update. Device and unsigned App
Store archives passed. Actual Files/share
and restoration on a physical device remain unverified; no owner profile has
been exported or restored as a test. The later 557.1 upgrade is recorded above.

The earlier 0.1.36 desktop/Android draft was superseded before publication by
0.1.38 with DOMPurify 3.5.0. Its original platform, provenance, updater and
populated-upgrade records remain retained. The completed mutation run passed;
the later official 0.1.38 APK passed its final startup and complete eight-hour
checks. Public feeds now offer 0.1.38, as recorded above.

## Release procedure

1. Resolve applicable software and device gates above. Do not reuse a Family
   result as proof of a neXt feature or an awake result as a locked-screen test.
2. Pin the source commit and verify actual executed cases, original CI artifact
   digests, packaged first-party modules and native signatures/seals.
3. Sign Android updates with each app's existing key. Qualify exact artifacts
   and updater paths over existing installs, preserving identities and settings.
   Keep every stable neXt platform on the same version.
4. Publish versioned downloads and verified feeds, then independently download
   the public artifacts and verify hashes/version/signature. Check post-release
   workflows and Play review status.
5. Complete separate Play production and Apple distribution gates when eligible
   and authorized. Never substitute a personal development IPA for a public iOS
   release.

Setup/recovery: [Family on iPhone/iPad](IOS_SETUP_AND_RECOVERY.md),
[Family initial setup](INITIAL_SETUP.md), [build instructions](BUILDING.md).
Detailed evidence: [Family iOS audit](../ios/FEATURE-PARITY.md) and
[neXt iOS audit](../ios/NEXT_FEATURE_PARITY.md).

</details>

</details>
