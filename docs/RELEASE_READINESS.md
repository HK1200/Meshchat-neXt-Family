# Public-launch readiness

## Superseding coordinated candidate — December 5, 2026

The unpublished 0.1.41 APK completed its eight-hour private screen-off run,
including all 97 bidirectional rounds and four server restarts. It is still
held: an actual iPad Relay Chat test then reproduced HTTP 400 "not connected"
after a short TCP outage while the interface showed Connected. The failed
original trial is retained, and every owner app/profile was restored.

The replacement is **neXt 0.1.42 / Android code 47**, immutable source
`e86335a79a492a9d00557a40aa18bd1cf8304bf2`. It ignores packets from retired
room links and lets an explicitly unsent ordinary room post wait at most
30 seconds for an already joined session to recover. Commands and uncertain
sends are not replayed. All 460 regular room checks and nine opt-in private
live transport cases passed, plus seven release-version checks. All platform
packages built, and all 25 original files and three signed provenance groups
verified. The real private updater exercised eight platform selections and
all ten distinct offered payloads. Fresh exact-APK visible startup and a real
Android notification tap passed on an isolated Android 16 emulator.

These are 0.1.42's own results. Its physical upgrade, new eight-hour trial,
remaining release gates and public updater checks are still required; the
0.1.41 eight-hour result is not a substitute. Public neXt remains **0.1.38**.
The matching Family candidate is **0.6.34 / code 48**, with the same room
ownership protection and responsive, bounded Android/iOS retry interfaces.
Its 1,118 pinned host tests passed; its new native checks and archives await
Xcode. Store builds continue to omit rooms and Relay Chat.

The pending neXt iOS integration now pins the original 0.1.42 wheel and
frontend digests locally. The default main-branch integration remains held
until those release URLs exist. A separate immutable CI qualification tag can
now test the same original files before publication: a repository-scoped
read-only token collected the exact staged artifacts, and the native build
checks their committed source, archive and payload digests before use. No new
credentials or public release are needed for those simulator/archive checks.
The combined host/native qualification is separate from the earlier 0.1.38
results. Regular Family, identities and saved setup remain protected. Apple
enrollment stays on hold.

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

The most recent fully qualified Release preview is **583.1** on the iPad. Its same-key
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
clock edits were used. The final exact-APK private Relay Chat run passed eight actual hours and
all 97 bidirectional rounds, with every expected incoming Android notification
and four automatic recoveries after private server restarts. Original settings,
identity, contacts, history and interfaces were restored. Native Windows,
Intel/Apple Silicon macOS and sandboxed Ubuntu desktop-window checks also
passed. Final physical startup/notification-tap checks remain publication gates;
public downloads and feeds still offer 0.1.38 until those checks pass. Later desktop verification commits change only
CI and tests, not the qualified application source or original package bytes.

The unpublished 0.1.39 notice-inventory failure and 0.1.40 Android startup
attempts are retained; neither replaced public downloads or updater feeds.
The current candidate retries a retiring TCP listener's temporary port conflict
before applying recovery for a persistent interface failure.

## Additional iPad interface verification — December 5

The separately signed development inspection build **584.1 / 0.1.38** preserves
thirteen messages, two contacts, all saved peers and the existing identity.
Its application, native build and test sources match the qualified 583.1
baseline; the intervening changes affect documentation and a separate test
runner. The inspection archive was freshly built on Xcode and verified before
same-key installation. The previous 402-case simulator results are reused only
for those unchanged application sources, not presented as a new simulator run.

With the owner's Web Inspector opt-in, the actual iPad sent a private message
through the real composer and Send control and displayed the signed reply.
The conversation remained readable after a controlled process restart. The real
message menu and Reply control also preserved the exact quoted-message hash and
text at both ends and after restarting. Dark-theme drafts and Send controls
were visually inspected within the device viewport. No message-send HTTP call
or internal Vue state mutation substituted for those interactions.

A synthetic binary file and valid PNG passed the real HTML file-input,
preview and Send paths, with exact signed bytes returned by the private peer.
Native Photos/Files picker gestures remain separate and unqualified. The
actual Nomad navigation and Go control also fetched and visibly rendered a
private standard-node page over an encrypted Reticulum link. The node received
no client identity, and the existing archiving setting was left off. All
original contact/message fields, peer settings, identity and preferences were
restored; regular Family and Family Mailbox Test retained their original state,
identities and preferences. No owner photograph or document was used.

A controlled remote-launch comparison retained a black frame when the
already-foreground app was killed and relaunched through the development tool.
Returning an existing background instance and restarting after switching away
rendered normally, with both standard launch services. The interface tests now
use that background-before-restart sequence. This is not a qualification of
physical app-switcher gestures, and the original failed captures are retained.
Apple enrollment and real Apple push delivery remain on hold.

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
