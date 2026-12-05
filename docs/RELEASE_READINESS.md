# Public-launch readiness

Last reconciled: December 5, 2026 (UTC). This is the current gate list; older
entries in the iOS audits retain historical results and failed attempts.

## December 4–5 qualification update

Both Apple Silicon simulator suites passed **381 native and fourteen UI cases
each**, without failures or skips, on source `31c47a9`. Both original artifact
digests and all **395** actual passing case records per simulator verified. The
same-source unsigned device and App Store archives are **582.1 / 0.1.38**,
with 56 packaged first-party modules and 90 native-framework seals verified.
The real Files export/import/cold-restore journey and private-peer isolation
pass on both simulators. Earlier failed attempts remain retained.

The separate physical neXt preview is now **582.1** on the iPad. Its same-key
upgrade preserved all **256 saved files**, thirteen messages, two contacts,
identity, preferences and four peers. Cold startup rendered the saved conversation
and composer at fifteen, forty-five and ninety seconds. Both Family apps retained
byte-identical state, identity and preferences. The current twenty-minute
background return passed with the same saved data and visible composer. Twelve
signed private exchanges then passed across eleven controlled TCP outages,
including exact file/PNG bytes and complete original-data restoration. Both
Family apps remained unchanged. Physical picker/restore, real network handover,
current hardware and suspended-alert checks remain. Apple enrollment stays on hold. See the
[current iOS audit](../ios/NEXT_FEATURE_PARITY.md).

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
submitted for review, with the same bundle, accepted diagnostic symbols and
zero newly excluded devices. A closed-test submission is separate from
production access. The iOS 0.1.38 integration passed both native suites and
archives, and the separate iPad upgrade; see the
[current iOS audit](../ios/NEXT_FEATURE_PARITY.md).

The next coordinated Android/desktop candidate is **0.1.40 / code 45**, source
`08a3580`, with Vue I18n **11.4.25** and DOMPurify **3.5.0**. Android, Security,
Scorecard and Benchmarks passed. The release build and its own exact-signed
qualification, including eight fresh hours, remain required. The unpublished
0.1.39 candidate failed the bundled-notice inventory check; the permanent build
repair refreshes that inventory and retains all upstream/native notices.
Neither candidate has replaced public downloads or updater feeds.

## Released Android and desktop builds

| Product | Current public version                                                                         | Verified release gates                                                                                                                                                                         | Distribution status                                                                         |
| ------- | ---------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| neXt    | [0.1.38](https://github.com/HK1200/Meshchat-neXt/releases/tag/v0.1.38), Android code 43        | Sixteen release gates; matching platform versions; real signed public updater downloads; eight-hour exact-APK private Relay Chat run; final phone startup/notification tap and preserved setup | GitHub release and internal Play update available; closed Alpha update submitted for review |
| Family  | [0.6.33](https://github.com/HK1200/Meshchat-neXt-Family/releases/tag/v0.6.33), Android code 47 | Existing signing key; public APK/feed hashes; GitHub → Play → GitHub in-place upgrades on the OnePlus 9 preserved settings, contacts, history and identity                                     | GitHub release and internal/closed Play tests available                                     |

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

At the refreshed December 3 observation, neXt **39 (0.1.34)** was available
to both internal and closed testers. Family code 47 (0.6.33) is serving internal and closed testers. Both live Play
dashboards, checked December 3, show **twelve testers opted in continuously for
ten days**; **Apply for production** remains disabled. Recheck before applying.
The unpublished 0.1.33 tag and original failed Linux image-pull records remain
retained; that candidate was not released.

Family's GitHub edition retains approved rooms and Relay Chat. Its Play and
App Store editions exclude those features. The current-package updater offers
0.6.33; the frozen legacy feed still offers only the temporary 0.6.21 transfer
build. Neither app's public Android release is an Apple release.

## iPhone and iPad: development qualification

Keep regular Family intact and hold Apple enrollment. Use only the separate
test install.

| Area                        | Evidence already obtained                                                                                                                                                                                                                                                  | Remaining launch gate                                                                                                                                                                                                                                                                                               |
| --------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Family Bluetooth messaging  | 516.1 passed both radios and owner-confirmed locked-screen banners. 541.1 preserved the profiles and outgoing MeshCore receipt; fresh signed LoRa reception and the native notification ledger passed after isolating radio ownership                                      | Current-source incoming MeshCore and locked/long-idle matrix; physical iPhone. A radio receipt alone does not prove reception on the 9                                                                                                                                                                              |
| Family location             | Locked-screen updates and the Stop control passed on the separate iPad app                                                                                                                                                                                                 | Current-source expiry/movement and actual map/picker gestures; keep sharing off outside an explicit test                                                                                                                                                                                                            |
| Family calls                | Private SIP speech passed both directions with the 9; Reticulum and native call controls have simulator/device evidence                                                                                                                                                    | Acoustic level, headset/interruption and locked incoming-call matrix on current source                                                                                                                                                                                                                              |
| neXt interface and messages | Signed text, files/photos, history and identity survived actual iPad upgrades/restarts. 557.1 preserved thirteen messages, two contacts and four peers and returned normally after twenty minutes in the background; its runtime passed 385 actual cases on each simulator | The installed 0.1.34 pin passed cold startup, twelve private signed round trips across eleven outages, file/photo delivery and a twenty-minute return. Finish longer idle, memory-pressure and locked/suspended cases; the instrumented raw-receiver reply stall and original blank-screen attempts remain retained |
| neXt radios and tools       | Native controls and private transport/runtime checks exist                                                                                                                                                                                                                 | Family's hardware results do not qualify neXt's radio controls. Finish its actual-device radio, picker, interruption and recovery matrix                                                                                                                                                                            |
| Suspended alerts            | Paired-radio wakeups and mock signed push hints passed separate tests                                                                                                                                                                                                      | Real APNs/PushKit, deployed provider, entitlements and suspended-call tests remain; do not promise always-on TCP or SIP availability                                                                                                                                                                                |
| Recovery                    | Encrypted private settings/history/identity backups and staged restore are implemented; both 393-case suites passed the actual Files export/import/cold-restore journey and private-peer restoration regressions                                                           | Physical Files/export/restore checks and current 0.1.38 native qualification remain; no owner profile was exported or restored as a test                                                                                                                                                                            |
| Wider desktop parity        | Nomad client, files, terminal, network diagnostics and rooms have native/runtime tests                                                                                                                                                                                     | Static Nomad page/file hosting passed private protocol and Linux WebKit controls; finish native integration and remaining crawling/platform-specific tools. Menus alone do not prove functionality                                                                                                                  |
| Apple distribution          | Unsigned device/App Store archives and personal test signing are available                                                                                                                                                                                                 | Apple enrollment, distribution signing, TestFlight and submission remain on hold                                                                                                                                                                                                                                    |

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
