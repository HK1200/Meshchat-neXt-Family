# neXt iOS completion status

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

## Current qualification — December 4–5, 2026 (UTC)

Development source `1afb1f84af52f33c061c5b50d7ec9a80621f0dc2` passed
**402 actual cases on each Apple Silicon simulator**: 388 native cases and all
fourteen interface journeys, without failures or skips. Both original result
artifact digests and every passing case record verified. The
[complete qualification run](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47475196132)
also passed both unsigned archives. Seven additional native checks cover bounded
foreground recovery and fresh page diagnostics. Earlier failed attempts remain
retained and are not counted as passes.

The same-source unsigned device and App Store archives are **583.1 / 0.1.38**
and support iPhone and iPad. The 56 first-party runtime modules match the
immutable source; all 90 nested native-framework resource seals and their
negative controls verified in each package. The production archive declares
production push configuration and excludes personal profiles, simulator
fixtures and developer Web Inspector access. It remains unsigned and has not
been submitted to Apple.

The separately signed neXt **583.1** was installed over **582.1** on the actual
iPad using the same existing personal signing key and valid profile. All **267
saved files** were byte-identical before first launch; thirteen messages, two
contacts, identity, preferences and four TCP peers survived. The complete signed
package verified all 92 native binaries and 5,658 ordinary resource digests.
Cold-start screenshots at fifteen, forty-five and ninety seconds showed the
saved conversation and readable composer. Regular Family **47.6** and Family
Mailbox Test **541.1** retained byte-identical state, identity and preferences.

The preceding 582.1 build passed a twenty-minute background return and twelve
signed private round trips across eleven controlled TCP outages. Messages kept
their original hashes and arrived once; a file and valid PNG returned with exact
bytes. Complete original-data restoration passed. Its subsequent **two-hour
return failed visually**, despite a healthy backend and intact data: only the
native header rendered. The actual blank screenshots and the rejected older
structural-only report are retained. A historical ready record cannot mask a
fresh blank page in the revised observer.

Build 583.1 recovers a genuinely blank foreground page after bounded repeated
observations; it leaves healthy pages, composer drafts and open native forms
alone. Its fresh two-hour physical background-return check passed. The actual
saved conversation and readable composer remained visible at fifteen, forty-five
and ninety seconds; the web content matched across those captures. Fresh
timestamped diagnostics, all original message hashes, contacts, every saved peer
field, RNode settings, identity/preferences and both Family snapshots verified.
These are controlled background-return checks, not fully suspended
internet-delivery or physical lock-screen qualification.

Two original read-only native UI cases passed on the actual iPad, including
opening and closing TCP settings without saving. The exact Family Mailbox Test
package was restored afterward, with every original file and both other apps'
identity/preferences verified. The seven-case native panel attempt then reached
Apple's on-device passcode prompt. Authorization expired before any case ran;
the exact 541.1 test package and every original file were restored, with zero
added test files and both other apps' identity/preferences unchanged. This is an
authorization blocker, not a passing panel suite. The development web inspector
also requires its separate device opt-in; normal noninspectable launch was
restored after that probe. Neither OS setting was bypassed.

Independently, current 583.1 passed twelve signed private message/reply exchanges
across eleven deliberate TCP outages, including a file and valid PNG with exact
returned bytes. Every original outgoing hash arrived once. The original contacts,
message contents and attachment fields, peers, identity and preferences were
restored; both Family state/identity/preferences snapshots stayed byte-identical.
This is authenticated API testing, not a claim of actual composer interaction,
physical Wi-Fi switching or locked-screen delivery. The failed earlier receiver
attempts remain retained. No owner profile was exported or restored as a test.
Apple enrollment remains on hold.

The actual Files export, import, review and cold-restore journey now passes on
both simulators. The restored conversation and identity return without creating
public peers in the isolated test profile. Eight native regressions cover private
fixture restoration, saved edits, production defaults and rejection of external
simulator peers. The earlier failure reached the restored launch but incorrectly
inserted production peers into the private fixture; the original recording and
failed result are retained. The repair preserves production defaults and the
network-isolation assertion. No owner profile was exported or restored as a test.

The coordinated Android/desktop release is now
[**0.1.38 / code 43**](https://github.com/HK1200/Meshchat-neXt/releases/tag/v0.1.38),
with DOMPurify **3.5.0**, immutable tag `v0.1.38` at `b492884`. All 25 original
build assets and three signed-provenance groups verified before publication;
the complete public release contains those original files and four signed
updater/checksum assets. The official CI-signed APK has SHA-256
`ceacfec791e23a0fb1425fe63835039dbca688e05dfcc0e3d57a4a63f5ce4f9c`.
All 330 first-party compiled modules, 464 native payloads, the existing signing
key, actual DOMPurify code and notice verified. The matching Play package
retains the same key and semantically identical packaged Python modules.

That exact APK passed **eight actual hours** of screen-off private Relay Chat:
**97 bidirectional rounds**, every expected incoming Android notification and
four automatic saved-key rejoins after private server restarts. Original
settings, identity, contacts, messages and interfaces were restored. Final
physical startup and a real notification tap opened the correct private room
on the 9; the disposable fixture was removed and Messages restored. This
qualifies that private Relay Chat path. Radio, public-network handover and
forced-Doze qualification retain their separate scope.

The release and both signed feeds are public. The real updater verified eight
platform/architecture selections and downloaded, verified and staged all ten
unique offered payloads in disposable profiles. Existing installed apps were
not updated as part of those download tests. The separate populated GitHub →
Play → GitHub upgrade tests preserved identity, history, settings and exact
attachment bytes. Google Play **43 (0.1.38)** is available to internal testers;
the closed Alpha update is approved and available to selected testers. Production access remains
subject to Google's closed-test requirement. Family remains **0.6.33**.

The iOS integration pins the actual public 0.1.38 backend and frontend bytes.
Their download digests, both complete native suites and both archives verified
before the separate iPad preview was updated. The next Android/desktop candidate
is **0.1.41 / code 46**, source `5f54e1f`, with Vue I18n **11.4.25** and
DOMPurify **3.5.0**. Its immutable original packages, provenance, populated
upgrades, exact-source mutation checks and private updater downloads passed.
Real screen-off Play testing received text and voice announces at two successive
hourly intervals without manual announces or clock edits. The exact-APK eight-hour private Relay Chat run passed all 97 rounds,
every expected incoming Android notification and four server-restart recoveries,
with complete owner-data restoration. Desktop-window checks also passed; final
visible phone startup and notification opening remain publication gates. Later desktop verification commits affect only CI and
tests. The failed unpublished notice/startup candidates remain retained. Public
downloads and signed feeds still offer 0.1.38; the earlier eight-hour result is
not counted as a pass for this new candidate.

Physical iPhone verification, current-source radio/audio/picker/recovery tests,
real APNs/PushKit delivery and Apple distribution remain launch gates. A
successful unsigned archive does not establish App Store readiness.

## Additional physical interface checks — December 5

Development inspection build **584.1 / 0.1.38**, source `e8e8c23`, is installed
only over the separate neXt preview. Its freshly built Xcode archive passed
package and signature verification; the same-key upgrade preserved every
current saved file before launch. Application/native/test sources are unchanged
from qualified `1afb1f8`, so the earlier 402-case suites are scoped baseline
reuse rather than newly executed results. Both Family installations are intact.

The actual iPad's real conversation controls passed private text sending,
verified signed replies and readable history after a process restart. Quoted
replies used the actual message context menu and Reply action; the receiver
validated the original-message hash and quoted content, and both directions
rendered the quote after restarting. The actual dark composer and Send control
were inspected. No backend message-send request or Vue model mutation replaced
those actions.

Synthetic file/photo selection through the real HTML input also reached the
standard signed transport and returned exact binary/PNG bytes. This is frontend
pipeline verification, not native Photos, camera or Files picker qualification.
The original owner's contact/history fields, peers, identity and preferences
were restored, and both Family state/identity/preferences fingerprints matched.
No public message or owner file/photo was used.

The actual Nomad navigation and Go control subsequently loaded a standard
private node page on the iPad. The complete rendered content was inspected; the
private node recorded the expected page request without a client identity. The
existing archive setting remained off, no saved pages were displaced and all
original app/Family state and preferences were restored. This is a real
interface check, not an HTTP or WebSocket request substituted for Go.

The remote development launcher produced a retained black frame when killing
an already-foreground process. The unchanged app rendered normally on a
background return and when restarted after switching away, using both standard
launch services. The test driver uses this sequence. Physical app-switcher
behavior, native system-picker gestures and the seven native panel cases still
need their own verification. Real Apple push and physical iPhone qualification
remain outstanding; Apple enrollment is still on hold.

## Prior qualification — December 3, 2026 (UTC)

The separate physical neXt iPad preview is **542.1 / 0.1.34**, source
`51a1e06870f57a7c72426e37317d8da3bd50fb11`. Its exact-source
[simulator run](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47119323661)
passed **305 actual cases on each simulator**: 292 native cases and thirteen
interface journeys, without failures or skips. The matching device and unsigned
App Store archives passed. This is a development preview, not an App Store release.

The same-key upgrade from 538.1 preserved all 259 saved files before launch,
including thirteen messages, two contacts, Reticulum identity, preferences and
all four saved TCP peers. The authenticated backend and visible conversation,
navigation and composer returned normally at fifteen and ninety seconds.
Both Family apps' data, identities and preferences remained byte-identical.
A subsequent private test passed four signed round trips, including a valid
PNG and file, across three server outages without a resend or peer edit. A
separate twenty-minute background return preserved all original data; its saved
screenshot shows the conversation and readable composer. These were awake or
background-return checks, not fully suspended delivery qualification.

The longer repeat exposed a stalled reply at the owned raw LXMF receiver: all
five signed outgoing messages reached that receiver, but only four replies
returned within the bound. A further trace captured SENDING with no delivery
destination despite an active backchannel. Applying the existing reconnect
recovery to that synthetic receiver released the unchanged reply and its
receipt. This does not establish the cause of every earlier timeout, or qualify
an unmodified third-party client. Every interrupted or failed attempt remains
retained, and restoration verified the original messages, contacts, peers,
identity and both Family apps unchanged.

Regular Family remains **47.6**, unchanged. Family Mailbox Test is **541.1 /
0.6.33** with its existing seven contacts and radio profiles preserved. Its
[Family audit](FEATURE-PARITY.md) records the separate radio and location results;
they do not qualify neXt's radio controls. Apple enrollment remains on hold.

Stable desktop/Android neXt **0.1.34 / code 39** and Family **0.6.33 / code 47**
are public and available to their Google Play closed and internal testers.
At the December 3 observation, both Play dashboards showed **12 testers opted
in continuously for ten days**; production access was still disabled. Those
figures describe the continuous cohort, not the total number of opted-in accounts.

The next coordinated neXt candidate is **0.1.36 / code 41**, source
`dca2a0114bd0f901dfb3c0617f1a12f30e2cf3ed`, still an unpublished draft.
Its [platform build](https://github.com/HK1200/Meshchat-neXt/actions/runs/47217582668),
all seven main gates, Android API-30/API-36 smoke tests and Ubuntu 26.04
candidate checks passed. Actual bytes of all 25 original build assets and all
three signed provenance groups verified. Private updater checks staged ten
payloads for eight platform selections; public feeds are unchanged. Exact
same-key GitHub → Play → GitHub emulator upgrades preserved populated history,
file/photo bytes, settings, interfaces, identity and Android UID.

Publication is held while tracing a fresh Android startup/notification-open
failure and completing the physical upgrade gate. The original optional
mutation run failed its statistics baseline because a globally mocked finite
clock ran out of values; the tested module-local clock repair is on main and a
new full run is in progress. The earlier **0.1.35** private draft was superseded
before publication to include DOMPurify 3.4.18. Neither candidate is a public
release. The ongoing eight-hour private 9 test still uses public **0.1.34**;
it is not a test of the later candidate or of RNode/forced Doze reliability.

### New iOS development source — not installed on the owner's apps

Encrypted private app backups and staged cold-start recovery now have **75
component checks on each iPhone/iPad simulator under both ARM and Intel**.
They cover authenticated encryption, live SQLite snapshots, safe package paths,
interrupted-swap rollback and retained originals. Full simulator integration and
actual Files/share/restore interaction remain unqualified; the component runs
are not a substitute for those checks.

Static Nomad page/file hosting now uses the released protocol and authenticated
local controls. Private standard-peer requests and a Linux WebKit interface
journey verified editing, explicit start, rendered page/name and stop, including
file confinement and socket-bound inline-image access. Executable pages remain
unsupported; restored scripts stay disabled and are never executed or exposed
as raw page source. Repeated private file transfers passed without descriptor
growth beyond the bounded allowance. Device and unsigned App Store archives
passed after the SwiftUI compiler repair.

The [full iPhone run on `f467968`](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/47217477153)
passed **385 actual cases**: 371 native cases and all fourteen interface
journeys, without skips. Its original artifact digest and exact selected cases
were verified. The same source's device and unsigned App Store archives passed.
The iPad passed all **371 native cases**, then its contact-import test stalled
while querying permission alerts through the app's covered WebView. A test-only
repair queries those system prompts through SpringBoard instead and retains all
import, paste, address and camera-permission assertions. Both simulator suites
are running again; the earlier failed/canceled attempts remain retained.
No development source replaces the installed preview until both suites qualify.

Reliable real APNs/suspended SIP delivery, a physical iPhone, acoustic hardware
audio and remaining radio, route, picker and recovery checks still prevent
public iOS launch. Apple signing, TestFlight and App Store submission also require
the enrollment that remains on hold. Keep regular Family installed and preserve
its setup while using the separately signed previews.

## Historical device qualification — December 2, 2026 (UTC)

The separate physical iPad neXt preview is now the full-source Xcode build
**517.1 / 0.1.31**, source `24e3256`. Its same-key upgrade from 506.1 preserved
all **1,172 current non-cache files**, thirteen messages, two contacts, Reticulum
identity and native preferences. Signed Unicode text, a 75,000-byte file and a
67-byte synthetic photo then passed in both directions, survived a complete
process restart and were followed by a fresh signed exchange. The original
conversation and visible composer rendered normally after restoration.
Both Family installations remain intact:
regular Family **47.6**, and Family Mailbox Test **526.1 / 0.6.32**. The later
Family test-only upgrade preserved its seven contacts, 24 messages and
all sixteen saved files. The [Family qualification follow-up](FEATURE-PARITY.md)
records the current radio and routing evidence. Its separate Unicode startup check also restored every
original saved field and left regular Family unchanged. Personal signing
expires December 8. Apple enrollment stays on hold.

The separate **Family Mailbox Test 516.1** later connected RNode 2250 and
Fairside J together and passed private text in both radio directions. After
seventy seconds physically locked, its paired Bluetooth radios delivered a
MeshCore message in 1.872 seconds and signed LoRa text in 4.575 seconds. Both
senders recorded receipts; both message IDs entered the native notification
ledger and the owner saw both lock-screen alerts. Original data was preserved.
A preceding MeshCore return message took about fifty seconds and missed its
iPad receipt deadline; that negative and its unresolved cause remain recorded.
The 9's original radio selection and Family service were restored afterward.
These are Family results; they do not qualify neXt's radio controls or its
current locked-screen radio messaging.

On the preceding 506.1 build, a six-cycle test stopped the real private TCP
server for thirty seconds per cycle. Every queued text/file/photo exchange completed after automatic
reconnection, without restarting the app or editing the saved connection.
Measured reconnects ranged from **0.255 to 5.214 seconds**. Original messages,
contacts, identity and saved peers were restored after each check. These were
awake-app tests, not locked-screen or fully suspended delivery qualification. A
further physical test interrupted a synthetic **1,048,576-byte file** after
201,880 bytes had crossed a throttled private connection, held the outage for
fifteen seconds and restored it. The same original message retried and received
its signed receipt and exact file/photo echo without a manual resend, duplicate
file or app restart. The fixture's first run was rejected by its undersized
receiver limit; that original negative and the corrected receiver configuration
are retained separately. No product change was needed for that fixture error.

In the subsequent bounded public-provider checks, **Chicago 4242** delivered
signed text and an exact **8,192-byte file** in both directions. RMAP 4343 and
WashMesh 7242 did not qualify in that window. An isolated single-provider
comparison also found the owned Mint receivers offline for those providers;
the current evidence does not establish an iPad-only defect. The negative
results remain retained. All four saved iPad peers were restored. Earlier
successful RMAP/WashMesh exchanges below remain historical observations,
rather than proof of continuing availability.

The preceding 506.1 candidate passed all **291 cases each** on both simulators,
without failures or skips, in
[run 46829978385](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/46829978385).
The same-source unsigned neXt device and App Store archives both passed.
All 54 shared runtime modules and 90 native framework/resource checks matched;
the installed iPad uses the complete Xcode binary. Both archives use Xcode
26.6, the iOS 26.5 SDK and an iOS 17 deployment minimum. These recorded build
inputs are separate from signing, hardware qualification and App Store approval;
recheck Apple's submission SDK requirement when preparing the actual submission.

The newer UTF-8 runtime passed all **292 cases** on the ARM iPad simulator in
[run 46870833406](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/46870833406).
Its iPhone and device-archive jobs were not acquired by hosted runners; no
application cases ran in those canceled jobs. Exact-source host checks verify
both native C entrypoints under an ASCII process locale with Unicode state.
The same repair passed a real cold start in the separate Family iPad app.

A subsequent interface repair accepts a constant, isolated-world readiness
hint only from the exact local main frame and rechecks the rendered page. It
lets a late-completing page clear the native fallback without reloading its
draft. All **281 native iPhone cases** passed in
[run 46877171750](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/46877171750),
including actual WebKit late-render/draft preservation and exact-origin/main-frame
policy checks. Its Intel iPad job was canceled; it does not qualify that device.
Both complete ARM simulator messaging journeys passed all **294 cases each**,
without failures or skips, in
[run 46874795531](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/46874795531).
Every expected case was matched to its actual result. The matching unsigned
device and App Store archives **517.1** passed;
all 55 packaged runtime modules match source `24e3256`, and both archives pass
90 native framework/resource-seal checks and tamper controls. The personal
preview was signed with its existing key and profile; all **92 native binaries**
and **5,657 ordinary resource digests** verified before its data-preserving
installation. Neither Family app was updated or reconfigured.

Simulator OS startup is now independently bounded to eight minutes, with a
fresh, test-owned native simulator and a retained per-attempt boot report.
The Intel iPhone boot completed in **348.292 seconds** and all **281 native
cases** passed in
[run 46886617379](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/46886617379).
The Intel iPad's OS boot also completed within its bound (**317.816 seconds**);
a later private WebKit HTTP fixture timed out before its late-render assertions.
Its other 280 native cases passed. The failed-only, unchanged iPad retry then
passed all **281 cases**, with no failures or skips. The original timeout log
and result bundle are retained separately. Both Intel native suites and both
complete ARM suites now have verified passing results.

Both directions of private Reticulum calls between full-source iPad **517.1**
and the exact signed Android **0.1.31** connected and ended remotely. Each
direction passed twelve five-second steady ultra-low-bandwidth samples with
zero playback drops and underruns. Four live profile changes between 16 and 64
matched at both ends and audio frames continued. The original contacts, peers,
calling preference and quality settings were restored, and the configured
public TCP peers remained enabled throughout. Both Family apps' state,
identity and native preferences remained byte-identical afterward. These
results qualify queue continuity on this source, not acoustic speech, echo,
headset, interruption or locked-call behavior. Profile changes can discard
old-format queued bytes. No speech recording was retained.

[neXt **0.1.32**](https://github.com/HK1200/Meshchat-neXt/releases/tag/v0.1.32)
is current on every supported stable platform. The later
[Family **0.6.33**](https://github.com/HK1200/Meshchat-neXt-Family/releases/tag/v0.6.33)
is public on GitHub; its current and frozen legacy updater feeds passed. Its
exact signed GitHub and Play APKs passed in-place upgrades on the OnePlus 9,
retaining all saved state, identity and credentials. Active sharing resumed with
one Family status card. On December 3, Play Console confirmed Family code 47
(0.6.33) and neXt code 37 (0.1.32) available to closed testers. The same already
approved bundles were promoted to internal testing, so both testing tracks now
match for each app. Both dashboards showed **12 testers opted in continuously
for ten days** at that observation. Production access remains disabled until the
fourteen-day gate is complete. Current CI, Security, Scorecard, updater verification and neXt native
build checks passed; no dependency advisories are open.

Ubuntu 26.04 installed DEB and scoped AppImage launches retain Chromium seccomp.
Raw stock AppImage startup remains blocked by Ubuntu's sandbox-startup policy;
the Linux setup guide explains the verified installation paths. The current
dependency audit has no open advisories. Full mutation qualification passed on
the preceding source; 610 scoped targets, existing tests, harness and threshold
files are unchanged. This is scoped result reuse, not a new full .31 mutation run.

### Remote RNS tools follow-up — development source

The remaining remote-status/path gap is now wired to the released interface's
management identity picker and standard authenticated Reticulum management
protocol. Management keys are private, bounded, durable, separate from the
messaging key and cannot overwrite existing keys. Read-only status, paths and
announce rates use two bounded request slots and close links on timeout,
cancellation, blocking or shutdown. Local diagnostic refreshes remain passive.
Host checks pass against Reticulum's unmodified server with an explicit identity
allowlist, including rejection of an unapproved identity. The bundled iOS
identity-store check passed in the complete iPad suite and the newer iPhone
native suite. The unsafe-path CodeQL alert is fixed by selecting an actual
entry from the private key directory before opening it. Both updated unsigned
archives are verified, and the same-source follow-up is now included in physical
preview 517.1. On the actual iPad, authenticated remote status, path-table and
announce-rate requests passed against an owned, unmodified standard Reticulum
server. An unapproved management identity was rejected; the next approved
request still succeeded. Private keys never crossed the API. Only the two
newly created synthetic keys and temporary peer were removed afterward,
preserving existing keys, peers and regular Family. This qualifies the actual
device backend and key store; physical picker/button interaction still needs
verification.

Reliable real APNs/suspended SIP delivery, a physical iPhone, acoustic hardware
audio and remaining radio/route/picker/recovery checks still prevent public iOS
launch. Apple enrollment and uploads remain on hold. Earlier sections below
retain historical implementation evidence.

## Historical device baseline — November 28, 2026

neXt for iPhone and iPad remains a development preview. The latest separate
physical iPad preview is **466.1 / 0.1.29**, source `3325196`. Its same-key
upgrade preserved all 3,304 current non-cache support files, thirteen messages,
two contacts, identity and native preferences. Signed text, a 75,000-byte file
and a synthetic photo passed in both directions, remained byte-exact after a
full process restart, and were followed by a fresh signed exchange. The ordinary
conversation and composer rendered normally afterward. Both Family installs
and their settings remained unchanged.

On November 27, the preceding **461.1** iPad preview passed signed text and an 8,192-byte file
round trip separately through **RMAP 4343, WashMesh 7242 and Chicago 4242**.
Recorded iPad routes matched each tested provider; the owned receiver used only
that provider. All saved peer controls stayed enabled and unchanged. This is a
bounded live delivery test, not a promise of continuing provider availability.
RMAP 4242 was offline in the separate passive observation.

Private Reticulum calls connected in both directions on **465.1** and
**466.1**, with all twelve low/ultra-low/medium transitions and remote hangup.
The 465.1 baseline discarded **53,360 playback PCM bytes** during quality
changes. Bounded catch-up drains in 466.1 reduced that portion to **21,390
bytes**, but its longer run also discarded **15,360 bytes** during steady
playback and **5,650 bytes** after switching. It is not clean audio qualification.
All temporary contacts, private connections and original call preferences were
restored. Neither run records speech or establishes acoustic quality.

An earlier **461.1** private-LAN run discarded 503,040 playback PCM bytes in
thirty seconds. The development follow-up now refills free native playback
slots when the audio player consumes a buffer, rather than waiting only for
the next timer. The existing three-buffer, 60 ms native limit stays intact;
only the timer consumes microphone PCM. Unique completion leases reject late
and duplicate callbacks after stopping. Five new native clock cases await
Xcode, and another physical comparison remains required.

Exact-source Xcode qualification for `3325196` passed both unsigned archives
and **243 native plus 13 interface cases on each simulator** (`46107091889`).
The complete pinned-dependency regression passed **967 tests**, eight skips
and three subtests; CI, Security and Scorecard passed. The actual signed
466.1 upgrade then passed file/photo/text delivery, full process restart and
data preservation. Desktop/Android neXt **0.1.29** and Family **0.6.31** are
available to Play closed testers. Production access still requires the remaining
continuous test period.

Native **Identity backup** is present in the qualified **466.1** preview. It exports
Reticulum's standard private-key file and stages a confirmed restore for the
next cold start, preserving the preceding key. Fourteen native recovery cases
and its confirmation/cancellation interface check passed on both simulators.
The actual iPad upgrade preserved the current key and conversations; a physical
Files export/import check remains pending. The file contains no messages,
settings, SIP passwords or radio pairing. Full portable settings/history
backup remains separate work.

Regular Family **47.6** and Family Mailbox Test **453.1** remain intact. Apple
enrollment stays on hold. Real APNs and suspended SIP wake, a physical iPhone,
remaining device/radio/picker tests, full recovery and unported desktop services
still prevent calling the iOS port release-ready. Earlier checkpoints below are
historical; implementation is distinct from physical-device qualification.

## Historical qualification — November 24, 2026

The desktop/Android release is now **0.1.28** across all supported platforms.
Its full build, CI, security, Scorecard and complete mutation run passed. All
29 public release assets and all signed updater feeds were verified. The exact
signed GitHub and Play APKs upgraded the OnePlus 9 in both directions without
changing settings, identities, contacts or existing message history. The Play
closed-test update is approved and available to selected testers. Play Console
currently shows 12 testers continuously opted in for one day; its 14-day
production-access requirement is not yet complete. The same 0.1.28 build is
available to internal testers. This does not grant production access.

The next iOS integration pins that release's frontend and backend by checksum.
It preserves native SIP, call-ID binding, audio previews, GPS sessions, RNCP,
terminal guidance, archive exports and accessible Nomad links. RNCP's new
managed-import controls use the released private import manager, separate from
remotely fetchable shared files. A transfer holds a deletion lease from selection
through completion or cancellation. Focused qualification passed 93 actual
runtime/messaging tests, 116 native-adapter/file tests and 15 JavaScript tests.
The updated complete regression suite and Xcode qualification are separate gates.
The separate physical iPad preview is now **450.1**, source `56ae5ad`, with
0.1.28. Its same-key upgrade preserved all 1,249 current non-cache support files,
twelve messages, two contacts, identity and native preferences before first
launch. Both Family apps were unchanged. The actual iPad then sent and received
signed private text, a 75,000-byte file and a synthetic photo with exact bytes,
restarted its process, retained the received content and completed a fresh
signed round trip. Original conversations and contacts were unchanged, and the
temporary contact, synthetic history and private peer were removed. A screenshot
confirmed the ordinary conversation and composer rendered after restoration.
These are actual private LAN/API and restart checks, not physical radio,
camera/share-sheet or suspended-delivery qualification.

Both current neXt simulator suites passed all **229 native and 12 interface
cases per device** (`45492517177`, source `1a7acbe`). The iPhone needed one
unchanged failed-job retry after an app-launch timeout; the original failure is
retained. The iPad passed its original job. Detailed logs confirm all 241
expected cases passed exactly once on each successful job. The actual iPad
also passed read-only native header and TCP-panel automation, and the owner
confirmed its contact QR opens and displays clearly. These results do not
qualify suspended internet calls or a physical iPhone.

Regular Family remains **47.6**, intact. USB trust is working and the separate
Family Mailbox Test has upgraded to **453.1**, preserving all fourteen saved
files before launch and its seven contacts and identity afterward. Apple
enrollment remains on hold. Real APNs delivery, suspended SIP wake, physical
iPhone checks and the remaining real-device reliability matrix still prevent
calling the iOS port release-ready.

## neXt 0.1.29 integration qualification

The next native build pins the verified, published **0.1.29** frontend and Python
wheel from release source `0f8265e`, including the negotiated call-quality status
repair. The complete desktop/Android build, mutation score, Android emulator and
signed package upgrade checks passed. Both signed Android package variants
preserved the OnePlus 9's existing configuration, identity, contacts and messages.

Local hash-pinned qualification passed **943 tests and three subtests**, with
seven skips, plus **209 staged-runtime tests**. Private protocol fixtures passed
file send/fetch/reverse reception, terminal and probe exchanges, offline-map
imports with no descriptor growth across 300 tile reads, Relay Chat, silent
signed telemetry and twelve settled audio-signal checks. A silence-only control
was correctly rejected. These host tests do not qualify physical iOS gestures,
suspended internet alerts or an iPhone. Xcode and both complete simulator suites
then passed, followed by the verified 461.1 in-place upgrade described above.
Neither Family install was targeted, and Apple enrollment stays on hold.

### Frontend staging repair — November 27, 2026

The first 0.1.29 native run stopped during frontend staging: its generated
JavaScript filenames had changed, while the mobile adapters still named the
0.1.28 chunks. The corrected adapters pin the actual 0.1.29 entrypoints and
checksums. All existing transformation and call-ID guards are retained. The
unchanged Micron renderer remains pinned to its original verified bytes.

The complete eight-adapter chain now passes against the actual release ZIP,
and all **40 focused frontend checks** pass, including the native location,
call-context, audio, file-transfer and terminal protections. The new CI check
uses that same release archive before Xcode qualification. The original failing
run and logs are retained. Both complete simulator suites and the device and
production archives subsequently passed before the separate iPad upgrade.

## Physical call qualification — November 26, 2026

The separate neXt iPad preview **450.1** and OnePlus 9 neXt **0.1.28**
completed private Reticulum calls in both directions. Native microphone capture
and transmitted/received audio-frame counters continued on both calls; ending
each call also ended it at the other endpoint. Six live quality changes—low,
ultra-low and medium, initiated from each endpoint—preserved two-way frame
flow. The receiving endpoint followed each negotiated profile, including the
expected 200 ms, 400 ms and 60 ms Android codec frame durations. These are
instrumented media-continuity results, not a subjective speech-quality test.

The test exposed a shared neXt status-report bug: Codec2 quality appeared blank
and Opus reported a codec-internal preset instead of the negotiated LXST quality.
The repair uses the active call's negotiated profile. Regressions exercised all
eight real codec profiles, failing before the repair and passing afterward.
The **0.1.29** release candidate contains that repair; its cross-platform build,
signatures, upgrades and publication remain separate release gates. Family and
the native iOS voice adapter already read the canonical active-call profile.

The call harness opened the Android dialer before each call to attach its native
audio client. An earlier reverse-call attempt connected but timed out waiting
for that client; its failure is retained. Temporary contacts and LAN peers were
removed, original quality preferences and TCP settings were restored, and
regular Family remained unchanged. No speech recording or public message was
made. These results do not qualify suspended internet call alerts, physical
Wi-Fi switching, headset interruptions or a physical iPhone.

## Current-build TCP recovery qualification — November 26, 2026

The same physical neXt iPad preview **450.1** also completed a clean private
TCP recovery run: one baseline exchange followed by twelve controlled socket
outages. Each outage queued a new Unicode message before the connection was
restored. All thirteen original message identifiers reached the private receiver
exactly once and received verified signed echoes. The slowest exchange took
22.31 seconds. The receiver used the released reconnect recovery from the start;
no receiver intervention or peer edit was made during the run.

The app's identity remained unchanged, and the original contacts and all saved
TCP peer values were restored. Only the newly created synthetic conversation
was removed. Regular Family was not addressed. This proves socket-loss recovery
in the current build while its authenticated backend is running; it does not
prove physical Wi-Fi switching, long idle delivery or fully suspended alerts.

## Current call-alert integration

Development source now wires the native PushKit registry, explicit caller
selection, private enrollment, CallKit report/handoff, replay protection,
identity checks and signed cancellation reconciliation. The sending side is
also integrated in neXt's Android/desktop backend and iOS runtime: a saved,
identity-bound recipient route sends a signed wake intent before path lookup
and an ordered cancellation when the call ends. Provider failure does not
prevent an ordinary Reticulum call.

A private HTTPS test has exercised the real shared sender through the actual
provider, encrypted callback and native-compatible payload validation. It also
checks cancellation after a lost HTTP acknowledgment. This proves protocol
interoperability with the mock delivery callback, not delivery through Apple.
The full current-source Xcode/UI qualification remains a release gate.

Personal-signed previews keep Apple push enrollment disabled. Neither installed
iPad app has qualified suspended internet call delivery. Real APNs credentials,
a deployed provider, appropriate signing and locked-device tests, including an
iPhone, are still required. SIP requires its own compatible provider wake path.
Family development source now also has its own native call-alert owner and
Guardian screen. It reuses the one embedded Family runtime, checks cold-start
approvals and current identity, and arms a native caller-bound one-use window
before Python starts. Its selected callers and consent are separate from mailbox
alerts. The new owner and app wiring still require Xcode qualification; they
have not been installed or verified with live Apple delivery.

Earlier sections below record historical implementation checkpoints; their
“not yet integrated” statements describe those earlier sources. This section
and the installed-build baseline above state the current qualification level.

## Features and remaining work

| Feature                           | Current implementation and verification                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | Remaining work                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| --------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Reticulum direct messages         | Real signed exchanges on the iPad and both simulators; conversations survive closing and reopening. Earlier build 582.1 passed twelve signed round trips and eleven controlled TCP outages. Current 583.1 cold and two-hour background return, twelve private signed round trips and eleven outages pass; original data is preserved                                                                                                                                                                                                    | Physical Wi-Fi handover, extended idle and physical iPhone matrix                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Quoted replies                    | Signed replies preserve their referenced message; verified through the physical iPad backend                                                                                                                                                                                                                                                                                                                                                                                                                                            | Repeat ordinary UI interaction on a physical iPhone                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| Files and photos                  | The physical iPad received and returned signed file/photo payloads with matching bytes; simulator file export passes                                                                                                                                                                                                                                                                                                                                                                                                                    | Actual iPad signed near-budget 9.9 MB round trip passed with exact bytes; byte-budget and 32-item limits were rejected before queuing. Real camera/Photos/Files picker and share-sheet checks, interrupted transfers and long-radio delivery remain                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| Voice notes                       | Development source now streams recorded PCM through the upstream Opus/Ogg writer, preserves standard Codec2/Opus LXMF fields, and serves bounded WAV previews for iOS versions without Ogg playback. Private host tests verify signed audio-only delivery, playback, byte limits, duration, tone energy and corrupt-input handling. Inline WAV previews have an 8 MB decoded-PCM bound; original encoded bytes remain available from the authenticated raw attachment endpoint                                                          | Bundled Ogg/Opus encode/decode assertions passed in 83 native tests on both simulators. The actual iPad encoded and decoded a signed synthetic tone; physical microphone recording, audible playback controls and export remain required                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| Contacts and conversation history | Saved contacts, rename/removal, local conversation labels, new incoming conversations and unread state are integrated; in-place iPad upgrade preserved existing data                                                                                                                                                                                                                                                                                                                                                                    | Development source adds native camera/QR-image/paste review and explicit Reticulum contact saving. Key-binding, atomic-failure, duplicate, blocked-identity and real private HTTP tests pass; native paste/review passed on both simulators; physical camera/editor/discovery checks remain                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| Local Reticulum peer bans         | Development source wires the released Blocked destinations API to durable verified-identity aliases, clears only the banished contact/history, rejects messages before alerts, cancels private sharing and blocks calls. Private signed-packet tests prove blocking, cold restart and unblocking; a pathfinding race test proves a pending message cannot escape after the ban                                                                                                                                                          | Both complete simulator runs passed. On the actual iPad, a private signed packet received a transport receipt while blocked but never entered the inbox; after unblocking, a fresh signed message arrived without replaying the blocked packet. The original contacts, peer settings and block list were restored. Physical button interaction and optional transport-level blackhole management remain                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| Conversation organization         | Durable folders, pinning, moving, folder import/export, Unicode names and name/unread/failed/attachment filters are wired to the real interface in development source. Private HTTP tests prove restart and identity preservation, atomic failed imports and idempotent reimports. The archived interface passed create/pin/move/reload at desktop and phone browser sizes                                                                                                                                                              | Both full simulator UI runs passed; the actual iPad backend passed pin/move/export/import and process restart. Physical editor gestures still need review                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| Local conversation deletion       | Individual and selected-history removal now fence late delivery callbacks, clear pins/folder assignments atomically and preserve contacts and identity. A real private signed exchange passes before deletion and a new signed message reopens the chat afterward; browser confirmation/removal passes at both sizes                                                                                                                                                                                                                    | Both full simulator deletion/reply cases passed. Actual iPad backend deletion preserved the contact, fenced old messages and received a fresh signed reply; physical confirmation gestures still need review                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| Own contact QR                    | Native scannable LXMF card and sharing; simulator decodes the displayed QR. Development source also adds a Family-compatible public card with nickname and optional voice address                                                                                                                                                                                                                                                                                                                                                       | Both simulator QR checks pass. Actual iPad build 337.1 card was parsed with Family's importer and its identity/LXMF bindings verified; physical camera sharing between apps remains                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| Client discovery                  | Signed messaging-client announces, name/address filtering and bounded local cache are integrated                                                                                                                                                                                                                                                                                                                                                                                                                                        | Physical discovery picker and additional service identities                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| Nomad browser                     | Development source uses the released NomadNet request handlers over the existing Reticulum identity and connections, with signed discovery, bookmarks, manual/private browsing and bounded local page archives. Private real-link tests verify page and 1 MiB file reception, explicit identification consent and private browsing without identification or automatic archiving. Archive exports preserve selected pages, cancel cleanly and do not accumulate file descriptors                                                        | The native frame allow rule and public-static CORS/CSP repair retain private API isolation. Full simulator qualification exposed a second WebKit cache bug: shared modules loaded by the shell were reused without opaque-origin CORS headers. Public static responses now vary by Origin, including initial and cache-validated 304 responses. A local WebKit run reproduces the failure before the fix and passes visible signed page loading, exact file download and warm reload afterward. Both complete simulator suites for source `79a5623` also passed the native signed-page and file-export case. Real private peer disable/re-enable also passes after retiring only that interface’s service links and paths. Physical browser, picker/export gestures, interruptions and long-radio transfers remain. Development source now includes explicit static page hosting; native management still needs qualification. Development source now adds optional anonymous offline indexing, off by default: durable node opt-outs and request budgets, bounded same-node static pages, cancellation, and protection for existing archives. Private standard-peer delivery/restart and host policy checks pass. Native settings and opt-in/restart UI cases await Xcode; physical controls remain unqualified |
| Individual TCP peers              | Four editable peers, independent toggles and saved settings; native controls/restart tests and physical saved-state checks pass. Physical iPad build 461.1 completed signed text and exact 8,192-byte file exchanges separately through RMAP 4343, WashMesh 7242 and Chicago 4242, with each route verified                                                                                                                                                                                                                             | Repeat real Wi-Fi changes, extended offline recovery and route failover; the bounded provider exchanges do not prove continuing availability                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| RNode                             | Native editor, shared Bluetooth transport, saved settings, batteries and bounded radio wake handling are integrated                                                                                                                                                                                                                                                                                                                                                                                                                     | Actual neXt pairing, LoRa exchange, locked delivery and radio power-cycle checks                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| MeshCore                          | Released service/fleet routes, Bluetooth bridge, own-app Keychain passwords and native DM alert routing are integrated                                                                                                                                                                                                                                                                                                                                                                                                                  | Physical neXt DMs, channels, rooms, node administration, reconnect and repeat reporting                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| Profile and appearance            | Saved display name/theme, private web preferences and native theme propagation are implemented                                                                                                                                                                                                                                                                                                                                                                                                                                          | Both simulator profile-edit/restart regressions pass; verify physical editing and all saved web choices                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| Message notifications             | Generic private notifications and native permission controls are integrated                                                                                                                                                                                                                                                                                                                                                                                                                                                             | Physical neXt notification delivery/navigation; fully suspended internet delivery needs the mailbox/push integration                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| Permission checkup                | Setup and Settings paths are implemented; iPhone full flow and iPad setup flow pass without requesting optional access                                                                                                                                                                                                                                                                                                                                                                                                                  | Continue coverage as calling/location are wired; physical OS permission prompts                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| SIP                               | Native Keychain accounts, registration, CallKit and audio controls are integrated. Both native simulator suites passed; physical iPad foreground calls, answering, test-tone output, bidirectional RTP and clean ending/logout passed                                                                                                                                                                                                                                                                                                   | Actual iPad authenticated registration, clean logout and reconnect from Keychain passed on the new build. Locked incoming alert previously failed. Complete VoIP push/wake integration and physical phone, speech, route and interruption tests                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| Reticulum voice                   | Native CallKit controls, AVAudioEngine PCM, existing neXt telephone actions, contact identities, profiles and duplex/PTT are integrated; codec round trips pass on both simulators                                                                                                                                                                                                                                                                                                                                                      | Both simulators and strict encrypted-media tests pass. On the actual iPad, both call directions connect, native capture/receive frames flow and remote profile changes negotiate 16/32/48/64 without stopping frame flow. Physical speech quality, interruptions, echo and locked incoming calls remain unqualified                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| Maps                              | The released map backend is integrated: offline tiles, validated imports, selection/removal, drawings, overlays and map-data catalogs. Private HTTP tests prove signed discovery/catalog transfer, exact file hashes, imports above the message-size limit and preservation across invalid uploads and restarts                                                                                                                                                                                                                         | Actual iPad backend import, 50 exact tile reads, malformed-input rejection and restoration passed. Visual rendering, download/share pickers and regional downloads remain unqualified                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| Location and telemetry            | Actual released telemetry routes, signed location exchange, Family frames, silent map updates, saved location-source settings and fresh outgoing fixes are integrated. Private tests prove both message directions, restart persistence, sender attribution and cancellation when sharing is disabled during pathfinding                                                                                                                                                                                                                | Both simulators passed actual native GPS → signed private LXMF → verified receipt → chat Stop. Physical permission, lock/expiry and MeshCore background sharing remain unqualified                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| Relay Chat                        | Actual released RRC services, signed discovery, public/password rooms, hub receipts and automatic rejoining are integrated. Private real-link tests pass both directions against the unmodified desktop hub; keys remain encrypted and rooms/history survive restart                                                                                                                                                                                                                                                                    | Actual iPad backend passed bidirectional open/password-room messages, hub receipts and saved-key rejoin against the standard desktop hub. Native room UI, mentions and prolonged network-loss recovery remain                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| RNCP file transfers               | Development source connects the released RNCP send/fetch/listener contracts, streaming Files imports and native Share/Save exports. Private standard-engine tests prove send, fetch and approved reverse receive with exact bytes. Sender identities, path confinement, size/disk bounds, cancellation before saving and shutdown are tested. Chat attachment limits are unchanged                                                                                                                                                      | A physical 2 MiB send exposed premature completion after the first resource segment. The development repair now waits for the standard final callback, passes a paced real three-segment exchange and preserves cancellation. The pinned iOS backport passed actual iPad send/fetch/approved reverse-receive checks with 2 MiB files and exact-byte downloads on builds 383.1 and 384.1. The separate receiver repair also prevents later segments from reserving the same file repeatedly; cancellation and link closure release the reservation. Native export-policy checks, picker/share gestures, long-radio transfers and suspension/reconnect remain unqualified. The listener is off at startup and remote fetching exposes only explicitly imported shared files                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| RNSh remote terminals             | The released controls use standard encrypted RNSh with the app identity and interfaces. On November 27, the actual iPad backend authenticated to the standard private listener, exchanged 622 bytes of ordered Unicode across packets, resized, received the reported exit status, stopped a second session and preserved stopped history after process restart without replaying commands. Temporary sessions and peer settings were restored. Local subprocesses and command listeners are unavailable on iOS; the page explains this | Physical native-page interaction and fully suspended sessions remain unqualified. The unmodified upstream listener reported exit 0 for a worker asked to exit 7; the client preserves the status actually received                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| Reticulum diagnostics             | Local RNStatus, RNPath tables/rates, interface statistics and saved interface metadata are wired to the actual desktop handlers. Conversation path snapshots and explicit path request/drop controls use the released HTTP contracts. Fifty-three tests against the checksum-pinned iOS backend verify filtering, bounds, blocked requests, read-only GETs, cancellation, truthful radio battery state and the conversation header’s explicit path request/drop/wait actions                                                            | Both simulators passed all 98 native/UI checks. Actual iPad build 358.1 passed read-only status/path/interface checks, local zero-hop lookup and rejection of five invalid or transmitting GETs. Development source now also returns read-only route traces with unknown intermediate hops explicitly labelled; it does not broadcast when the page refreshes. Development source also connects RNProbe to standard bounded encrypted packets and receipt proofs, with Stop cancellation and contact-block checks; two private loopback probes passed real standard-RNS delivery proofs. The local transport-blackhole snapshot now uses the standard Reticulum getter through the released read-only endpoint; the diagnostics suite passed 54 private HTTP checks, including this snapshot without transmissions, list fetching or settings changes. Remote management is now integrated and has passed standard-server, authenticated rejection and native identity-store checks. Physical remote-query UI and any remaining tool services still need qualification; bundled menus alone do not qualify them                                                                                                                                                                                                  |
| Offline mailbox and push          | Optional native relay-address editor and periodic receiving while running are integrated. Real encrypted relay tests prove failed writes retain messages and recovery saves once. Explicitly opted-in manual/Automatic outbound propagation now passes a real offline-recipient/file test; relay acceptance is shown as Sent                                                                                                                                                                                                            | Both complete simulator suites passed the native mailbox and recipient-route editors. Repeat actual-device outbound propagation, inbox recovery and signed-hint delivery after network changes. Native receiving-side enrollment, token rotation, explicit sender approvals and alert-tap components passed in both current 402-case simulator suites, including the actual recipient-route editor. Physical enrollment and alert-tap retrieval still need verification. Personal-signed previews leave Apple enrollment disabled. Real suspended APNs delivery needs Apple signing entitlements, a deployed provider and device tests                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| Recovery and distribution         | Password-encrypted full-profile snapshots, reviewed Files import/export, retained originals and cold restoration are integrated. Both current 402-case simulator suites passed the real Files export/import/cold-restore journey and all eight private-peer restoration regressions. Same-account personal upgrades preserve the separate preview                                                                                                                                                                                       | Physical Files/share-sheet/restore gestures, production signing, TestFlight and store listing/review remain. No owner profile was exported or restored as a test                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |

## Native location follow-up under qualification

The separate native Location sharing panel adds explicit Reticulum recipients,
15-minute/one-hour/until-stopped sessions, and a locked-screen option off by
default. It uses When In Use permission and the visible iOS location indicator;
no Always permission is requested. Foreground-only sessions pause when locked.
Fixed-duration sessions retain their original deadline through delayed requests
and restarts. Cold starts do not activate GPS; Resume must occur in the foreground.
Independent native consent revisions prevent a failed backend settings write
from restoring a stopped session. Removing a recipient or disabling Browser GPS
revokes its session, including a send still finding a path. Live updates use
standard private LXMF telemetry without an offline-mailbox copy. They send no
more often than once a minute while moving and every five minutes when still.
The released chat controls now follow the native Reticulum sessions, including
Stop all and reopening the page. Ordinary chat starts remain foreground-only;
locked-screen sharing needs an explicit setting for that recipient. Manual coordinates and the existing MeshCore foreground controls remain intact.
Development source also offers saved MeshCore users with existing private-share
permission in the native panel. Each session binds the full companion identity,
full user key and current policy revision. Original SDK policy checks remain,
with additional native consent checks after the Bluetooth write lock and in
its final native-send thread. Stops, expiry, native permission loss and changed
radio identity cannot be bypassed by a delayed write. Turning private sharing
off and back on requires a fresh native Start. The existing chat/global Stop
controls follow these native sessions. Xcode and real-radio locked sharing for
this extension remain required; these are not yet completed device results.
Host regressions and both full simulator runs pass. Each simulator executed all
98 required cases (92 native and six interface tests), including real native GPS,
signed telemetry receipt, chat Stop and contact-code paste/review. The unsigned
device archive passed in the same exact-source run, `45006778485`, at `33f1e81`.
Physical GPS/lock/expiry verification remains required; this is not a public
release or a completed physical location test.

## Verified checkpoints

On November 21, 2026, the separate physical neXt preview upgraded from build
299.1 to diagnostic build **331.1**, using its existing signing key and device
profile. Before first launch, all **2,861 non-cache support files**, native
preferences, all 12 messages, both contacts and the Reticulum identity were
byte-identical. The four saved TCP peers were retained.

The actual iPad then exchanged signed text, file, photo and synthetic Opus voice
content with a private LAN receiver. File and photo bytes matched exactly; the
native codec produced standard Ogg/Opus and decoded it to the expected waveform.
After terminating and relaunching the app, the records and attachment bytes
remained intact. Folder creation, pin/move, export/import and deletion were
exercised through the authenticated backend. Deleting only the synthetic chat
preserved its contact, rejected its old records and allowed a fresh signed reply.
Temporary contacts, folders and peers were removed afterward. These are actual
device/backend checks, not manual camera, microphone or share-sheet UI checks.

An early test retry timed out because its API-added LAN peer was temporary;
relaunch correctly restored the four native saved peers. Reattaching the private
fixture allowed the complete test to pass. No app routing change was made for
that fixture issue.

Build 331.1 is **not public-release qualified**. Its runtime-identical test source initially
encountered an XCTest iPad relaunch failure without a retained app crash report. An unchanged fresh-runner retry passed all 86 required cases on both
simulators in run `44986353408`. The Family-compatible contact-card follow-up is undergoing its own
native checks and is not installed on the iPad yet.

Regular Family 47.6 and Family Mailbox Test 218.1 were not replaced. Family's
successful locked-screen radio and location tests do not qualify neXt's separate
service integrations.

The [743e8aa native run](https://github.com/HK1200/Meshchat-neXt-Family/actions/runs/44954351406)
passed on both iPhone and iPad: 66 native cases and two real Messages UI cases
per simulator. The unsigned device archive also passed. The harness checks
executed cases against the current source and rejects missing, failed or skipped
required tests. Native and UI phases run separately with a clean simulator
restart between them; the signed-reply, peer-edit and persistence assertions
remain required. This archive has not yet replaced the physical preview.

The Reticulum voice integration uses the existing app identity, real LXST links,
CallKit and AVAudioEngine. Its private CI fixture rejects an unapproved caller,
then completes calls in both directions after explicit approval. It checks
settled audio through medium, ultra-low, very-low and low profiles, confirms the
actual negotiated profile at both ends, changes quality during the call and
hangs up cleanly. Twelve bidirectional media checks pass. A silent negative
control must fail the same proof, so comfort noise cannot qualify audio.

The native codec test covers three Opus profiles and all seven bundled Codec2
modes. The bridge includes echo-processing status, bounded audio queues, immediate
mute, call ownership and speaker/headset routing. These automated results do
not establish real microphone quality, delay, echo or locked-screen call alerts;
those require device tests.

## Known limitations before public release

- Fully suspended internet delivery is not reliable yet. A connected socket or
  declared background mode does not make ordinary TCP/SIP traffic wake iPadOS.
  The physical incoming SIP test produced no locked-screen alert; the same
  private peer rang and passed audio while neXt was open. Genuine push wake and
  its signing/provider configuration remain work, not a passing result.
- Native Reticulum calls need actual iPad/phone speech tests in both directions,
  including headset changes, interruptions, quality switching and locked alerts.
- neXt radio tests must cover both Bluetooth radios, approved incoming messages,
  power cycles and network transitions. Existing Family results remain separate.
- The map backend is wired and privately tested; its native UI/download checks
  remain pending. Location sharing and Relay Chat
  now have real backend integrations but need native/device qualification. The standard remote-query and transfer tools have private protocol and native
  component evidence; their physical controls and interruption behavior still
  need qualification. Static Nomad hosting controls also need a native UI check.
  Bundled menus do not qualify those services.
- Native recipient alert routes, signed hints and full-profile recovery passed
  the complete simulator suites, including the route editor and Files restore.
  Real suspended mailbox alerts and physical recovery gestures remain
  unqualified. No owner profile was used for a restore test.
- A physical iPhone is still needed for the final phone-specific reliability
  matrix. Simulator success does not replace this.
- Release signing, TestFlight, listing/review and production qualification remain
  distribution gates. Development personal signing is not App Store signing.

Use the [iOS setup and recovery guide](../docs/IOS_SETUP_AND_RECOVERY.md) for
current setup and troubleshooting. The Family-specific audit is
[FEATURE-PARITY.md](FEATURE-PARITY.md).

The mobile runtimes use checksum-pinned pure-Python CBOR2 5.9.0. RRC decoding
has an explicit nesting bound and independent-message state; required tests
reject pathological nesting and cross-message shared references while preserving
canonical desktop interoperability. This replaces the older iOS-only dependency
affected by GHSA-3c37-wwvx-h642 and GHSA-wcj4-jw5j-44wh. Android retains its
existing pinned CBORx implementation.

## Verified separate iPad preview: 337.1

The same-key upgrade from 331.1 preserved all 1,840 current non-cache support
files, twelve messages, two contacts, identity and preferences before first
launch. Regular Family 47.6 and Family Mailbox Test 218.1 remained byte-identical.
The matching runtime passed both full simulator runs (89 required checks each,
GitHub run 44996038061; subsequent differences were validation, test and provider
changes). The actual iPad's Family-compatible contact card passed public-key and
address validation. Two private Reticulum calls, one in each direction, passed
native capture/receive frame checks and reported current microphone flow
correctly. These checks did not record speech or establish subjective audio
quality, locked internet ringing, or physical iPhone compatibility.

## Verified separate iPad preview: 348.1

Exact source `33f1e81` passed all 98 required checks on each simulator (92
native and six Messages UI cases) in run `45006778485`. The same-key upgrade
from 337.1 preserved all 2,355 current non-cache support files, twelve messages,
two contacts, the Reticulum identity and native preferences before first launch.
Regular Family 47.6 and Family Mailbox Test 218.1 remained byte-identical.

The actual iPad backend passed a private signed exchange with exact file/photo
bytes and synthetic native Opus encode/decode, a cold process restart,
conversation pin/move/export/import, and deletion followed by a fresh signed
reply. Contact import preview did not save or approve the contact; explicit
saving, blocking, rejection of a blocked code and cleanup were verified. The
visible conversation and composer rendered normally after the upgrade. These
checks do not qualify physical camera/picker gestures or recorded speech.

A private reconnect experiment captured an upstream LXMF direct message stuck
in Sending after losing its assigned link, despite a fresh active replacement.
The recovery passed three signed round trips across two connection retirements
on the receiving test peer. Both negative and positive local TCP regressions
passed in neXt CI. This is not proof of independent public-provider failover,
Wi-Fi/cellular transitions, persistence of an unsent queue across termination,
or fully suspended iPad delivery. The following app archives remain separately
subject to their complete native test gates before installation.

## Verified separate iPad preview: 358.1

Exact source `cae043c` passed all 98 required checks on each simulator (92
native and six Messages UI cases) in run `45027761400`. The bundled desktop
backend and frontend are checksum-pinned to the public neXt 0.1.23 release.
The same-key upgrade from 350.1 preserved all 3,261 current non-cache support
files, twelve messages, two contacts, Reticulum identity and native preferences
before first launch. Regular Family 47.6 and Family Mailbox Test 353.1 remained
byte-identical in their state, identity and preferences.

On the actual iPad, three private signed message/echo round trips passed,
including exchanges after two complete TCP connection retirements. The test
restored the four original peers and both contacts and removed its synthetic
history. This was a private LAN reconnect test, not an independent public
provider, operating-system Wi-Fi change or prolonged suspension test.

The running app's RNStatus, RNPath tables/rates, interface statistics and saved
peer metadata returned the expected released contracts. Its local destination
reported zero hops, and five malformed, remote or transmitting GET requests
were rejected. These backend checks do not qualify radio reception, physical
camera/picker gestures, subjective call quality or suspended internet alerts.

The same 358.1 device build also passed two private Reticulum calls, one in
each direction, through the real native capture/playback bridge. Both calls
reported live microphone capture and increasing sent/received frame counts.
The test retained no recording and restored its temporary contact, peer and
call policy. This verifies native frame flow, not subjective speech quality,
locked-screen internet ringing or physical iPhone behavior.

## iOS 0.1.25 host qualification

The exact public 0.1.25 wheel and frontend archives are checksum-pinned. All
308 backend Python modules are byte-identical to the qualified 0.1.23 runtime;
the displayed version, build metadata and frontend security fixes advance.
Twenty frontend-binding checks passed, including negative controls against the
actual unpatched call handlers. The call-race checks now require a valid ringing
state, a completion marker and a deadline, preventing an unfinished Node promise
from being mistaken for a passing assertion.

All 69 network and MeshCore location checks passed together in five bounded
repeat runs, and two real private loopback probes received standard Reticulum
receipt proofs. The separate native and actual-device gates below also passed. These host
checks alone do not qualify suspended alerts.

## Verified separate iPad preview: 360.1

Exact source `2cce2d9641e326904d57e150698ccc44c30958c6` passed all 98
checks on each simulator (92 native and six Messages UI cases) in GitHub run
`45037586063`. The personal-signed upgrade from 358.1 preserved all 2,212
current non-cache support files byte for byte, twelve messages, two contacts,
identity, preferences and four saved TCP peers before first launch. Every
original native binary (92) and all 5,632 ordinary sealed resources were
verified. Both regular Family 47.6 and Family Mailbox Test 353.1 retained
byte-identical state, identity and preferences, including a check after the
functional tests.

The actual iPad passed read-only status, interface, path and local route-trace
checks, rejecting five invalid or transmitting GET requests. Two standard
encrypted RNProbe packets reached a private Mint peer and received valid
Reticulum proofs. Three private signed message/echo exchanges passed across
two full TCP connection retirements. Both Reticulum call directions passed
native microphone and increasing sent/received frame checks without saving a
recording. A cold process restart retained the conversations and rendered the
normal interface and composer. Every temporary peer, contact and call policy
was restored, and synthetic message history was removed.

These are private LAN/backend and native bridge checks. They do not establish
subjective speech quality, public-provider failover, Wi-Fi/cellular switching,
locked-screen internet ringing, physical iPhone behavior or camera/picker
interaction.

## Unsigned neXt production archive

Source `2068078c2a84e69aa9b8897f94d1ebc9eafef40a` passed the unsigned
production archive job `45039403018` (build 361.1). The retained archive was
independently digest-verified. It uses `org.meshchat.next.ios`, version 0.1.25,
with iPhone/iPad support, native Python/audio libraries, privacy and permission
declarations and upstream notices. It contains no simulator contact/account
fixtures, personal provisioning profile or main-app signature. The personal
preview identifier is unchanged. This is packaging verification only; Apple
enrollment, distribution signing, APNs/VoIP delivery qualification, TestFlight
and submission remain pending and were not performed.

## Slow transfer and pending-message recovery follow-up

The separate physical iPad build 367.1 fetched an exact 60,000-byte fixture
through a standard RNCP peer paced at 400 bytes per second over private TCP.
The transfer was still active after 125 seconds and completed after 154.8
seconds with a matching SHA-256. The received synthetic file was removed after
verification, and the original peers were restored. This proves the active
transfer is no longer stopped by the former two-minute request timer; it is
not a LoRa file-transfer or physical Files/share-sheet result.

Development source adds a bounded SQLite restart journal for ordinary outgoing
Reticulum messages. Its write commits with the visible Sending record. Cold
recovery verifies the original signature and preserves the message identifier,
timestamp, file/photo bytes and delivery choice. Current block and mailbox
policy are checked again before handing anything to LXMF. Deleted conversations
remove their restart packets; old legacy sends without a packet stay failed.
Location and telemetry are never replayed. Recovery handles one packet per
recipient at a time while neXt executes; it does not wake a suspended device.

Private real-network tests passed after a forced process exit before transport
handoff and after the recipient's delivery proof but before the local Delivered
commit. The original signed resource and echo arrived with matching bytes.
Deletion, corrupted signatures and disabled-mailbox recovery transmitted no
pending message. All five cases passed on Python 3.11 and 3.14. Seventeen
focused checks also cover signature/identity changes, queue bounds, rollback
and history migration. Source `472f5be` subsequently passed both full simulator suites and both
unsigned archive jobs in run `45066859273`. On the actual iPad, a one-shot test
peer did not reestablish the recovery route within the deadline. With periodic
private peer announces, the same build recovered the original signed message,
a 75,000-byte attachment and exact photo bytes after termination; the receiver
had no copy before restart and recorded the original hash once. Original
contacts and peers were restored. This does not qualify provider-independent
route recovery.

A follow-up real relay regression found that a recipient's public key could
remain only in volatile Reticulum state when a pending packet was saved. After
cold restart, a fully offline recipient could not supply another announce, so
its pending propagated message did not reach the relay. The repair journals
only the recipient's public key, validates its LXMF address binding on enqueue
and recovery, and preserves legacy journals. No recipient private key is saved
and no additional identity data is transmitted. The regression fails before
the repair; afterward the relay accepts the original signed packet while the
recipient remains offline, then delivers its exact attachment when the
recipient reconnects. All 741 available root tests and 42 focused Python 3.11
checks passed. Exact source `e048311` subsequently passed CI, both full simulator suites
and both archives. On the physical iPad, a private receiver provisioned with
only the sender's public key received the original signed message once after
process termination, with its exact 75,000-byte attachment and photo. The
recipient's public key was present in the stopped process's committed journal.
The reply and attachment/photo bytes returned correctly. Contacts and peers
were restored. This was an authenticated backend test, not a physical picker
or suspended-delivery qualification.

## Verified separate iPad preview: 369.1

Exact source `7d110412dee818b4de6c587a81fd564e85f23bb2` passed all 103
required checks on each simulator (97 native and six Messages UI cases) in run
`45063671633`. Its unsigned device and production archives also passed. The
same-key upgrade from 367.1 preserved all 2,565 current non-cache support files,
twelve messages, two contacts, identity, native preferences and four saved TCP
peers before first launch. Regular Family 47.6 and Family Mailbox Test 353.1
retained byte-identical state, identity and native preferences.

The actual iPad restored the synthetic RNSh session configuration and all
Unicode terminal output without executing its command again. The stopped test
session was then removed. Private signed text, file and photo exchanges and
synthetic native Opus encode/decode passed, including exact attachment bytes
after a cold process restart. Folder organization, deletion followed by a fresh
signed reply, and restoration of the original peers and contacts also passed.
The normal conversation and composer rendered on the physical iPad.

This build adds a native loading/error/retry surface and bounded recovery for
a terminated WebKit renderer. A successful launch and cold restart do not prove
every suspension or OS resource-pressure failure is resolved. These private
backend/device checks do not qualify human speech quality, picker gestures,
fully suspended internet alerts or physical iPhone behavior. The newer durable
outbox and 0.1.26 source pins remain subject to their own qualification.

## Private call-wake foundation — November 22, 2026

Development source now adds a separate opt-in Reticulum call-wake provider, not
a replacement for mailbox alerts. Its private HTTP tests cover enrollment,
approved voice addresses, signed intents, opaque recipient-encrypted payloads,
cancellation without another VoIP push, replay suppression, short retention and
revocation. Existing message-alert behavior remains covered. The native decoder
uses deterministic Python-provider vectors to test address/key/signature binding
and rejection of forged, stale, cancelled or unapproved wakes on both simulators.
Those new native cases still require Xcode qualification.

This is unfinished infrastructure, not a working suspended-call capability. No
installed app registers PushKit or sends call hints through this new path. Native
call ownership/handoff, explicit opt-in, token registration, sender integration,
APNs provisioning and locked-device tests remain. SIP needs a compatible proxy
that holds its incoming call while waking the client; this Reticulum foundation
does not provide SIP wakeup. Apple enrollment remains on hold.

## Segmented receive capacity follow-up

Physical build 382.1 sent an exact 2 MiB file, but fetching a three-segment
file exposed a separate receiver bug: the mobile capacity guard reserved the
whole file again for each segment and exhausted its two-file allowance.
Interrupted reservations also survived a closed link. The regression rejects
the third segment before the repair. Development source now counts a logical
file once, binds continuations to the same link, original hash, sequence,
size and segment count, and releases capacity after completion, cancellation
or link closure. Duplicate and inconsistent continuations remain rejected.

All 45 focused checks passed against both the pinned 0.1.26 and prepared
0.1.27 runtimes. Private real TCP tests now send, fetch and reverse-receive
files above 2 MiB with exact bytes and no retained capacity. The reverse
fixture uses the standard RNS resource primitive with a final conclusion
callback so the already documented 0.1.26 peer sender bug cannot hide a
receiver failure. The iPad repair still needs Xcode and physical retesting.

## Received-file removal follow-up

Development source adds explicit, confirmed removal in neXt's **Received
files** dialog. The server confines removal to actual received files, rejects
symlinks and preserves other local data. A selected file is protected from
removal while awaiting a send slot, finding a route, sending or streaming an
export. The dialog retains failed rows and displays the server's reason.
Sixty related backend/frontend checks passed, including a real blocked HTTP
stream and disconnect cleanup. The standard three-segment send, fetch and
reverse-receive fixture passed exact bytes, exports and explicit removal.
Both full simulator suites and unsigned archives subsequently passed on source
`9e81f45` in run `45120353574`. The actual iPad's separate build 384.1 passed
send, fetch, reverse reception, byte-identical downloads and explicit removal
of the synthetic received files. Native picker/share-sheet gestures and
suspended transfers remain unverified; regular Family was untouched.

## Ordinary submission during an outage

The physical build 384.1 private TCP outage check exposed a gap before the
restart journal: a new ordinary send waited for a route for 35 seconds and
returned HTTP 504 without saving a pending message. The fixture restored its
original peers and contacts; neither Family app was changed. The same failure
was reproduced in a real loopback TCP regression.

Development source now lets ordinary messages to an already verified identity
be signed and saved atomically before LXMF performs path requests and retries.
Unknown recipient keys are not invented. Explicit mailbox permission, block
checks, attachment bounds and the existing restart journal still apply.
Location and telemetry retain live-path checks and cannot enter this offline
queue. The regression verifies prompt durable submission while disconnected,
automatic reconnection, the original delivered hash and a signed echo without
resubmission. Exact source `852b6f4` subsequently passed both full 111-case simulator suites
and both unsigned archives. The actual iPad's build 389.1 passed the twelve
private outage checks described above, preserving the original packet hashes
and restoring its saved contacts and peers. Location/privacy checks also
passed; this is not a claim of suspended delivery or public-peer availability.

## One runtime for the screen and call wakeups

Development source extracts neXt's actual native runtime startup into a
process-wide coordinator. Concurrent callers share the same pending startup,
loopback origin and identity. Leaving a screen does not cancel initialization,
and a failed initialization cannot re-enter partially initialized CPython.
Peer changes continue through the running settings API rather than replacing
configuration from a second caller's snapshot. The native C entry also has
a process-lifetime atomic guard against duplicate Python initialization.

The host regression races 32 threads against the production C guard and checks
a negative control. Four native tests cover concurrent callers, retained
sessions, caller cancellation and retained failures. All four passed on both
simulators in run `45148207507`; both complete 115-case suites and unsigned
archives passed too. The separate iPad's same-key build 390.1 preserved its
state, delivered the original signed packet after a process restart and
rendered its ordinary conversation and composer afterward. Both Family apps'
state, identity and native preferences remained byte-identical. Main CI,
Security and Scorecard passed. This is a prerequisite for call wakeups, not
PushKit registration or a claim that suspended calls can already ring.

## Call alert enrollment boundary

Development source adds a separate authenticated call-enrollment snapshot.
It returns only the local identity's public key, its bound messaging/voice
addresses and saved contacts accepted by the existing incoming-call policy.
Recalled keys with mismatched destinations are rejected. Calling off, Do Not
Disturb, caller removal and bans cannot grant provider eligibility. No private
key, enrollment secret, device token or message content is returned.
This is metadata for the forthcoming explicit call-alert enrollment; it does
not itself register PushKit, transmit enrollment or enable suspended calls.

## Call wake dispatch and report completion

Development source connects signed wake admission to the bounded shared-runtime
starter and actual CallKit report receipts. Starting signaling does not keep the
push completion open while CPython starts. Cancellation, consent changes and
startup failure cannot release a required push before the OS report callback;
even cancellation before the report task starts still invokes the report.
Unusable OS-required pushes report and end a fresh generic UUID without
replacing or ending an existing approved call. Optional unusable pushes do not
start the runtime or report a call. Nine new native lifecycle checks are prepared.

This remains an opt-in integration prerequisite. No PushKit registry or real
provider enrollment is enabled by this change, and no APNs or locked-device
qualification is claimed. Apple enrollment remains on hold.

The concrete VoIP registration adapter is now prepared behind the push-enabled
build flag and an explicit start. Personal-signing previews cannot create an
APNs registry. It owns a separate PushKit token and does not unregister ordinary
message alerts. Stopping keeps already queued deliveries routable through the
consent-checking dispatcher, while stale token callbacks are rejected. Five
fake-registry tests cover these paths without contacting Apple.

The adapter uses Apple's [OS-supplied reporting metadata on iOS 26.4 and later](<https://developer.apple.com/documentation/pushkit/pkpushregistrydelegate/pushregistry(_:didreceiveincomingvoippushwith:metadata:withcompletionhandler:)>)
and the [required-report legacy callback](<https://developer.apple.com/documentation/pushkit/pkpushregistrydelegate/pushregistry(_:didreceiveincomingpushwith:for:completion:)>)
on earlier supported versions. Explicit enrollment, native key caching, token
upload, sender routes and real APNs/device qualification still need completing;
this adapter is not started by the current app interface.

Native identity loading is prepared for explicit enrollment. It reads only the
existing `reticulum/identity` below the app's own Application Support directory,
requires a regular owner-private 64-byte file, rejects descendant symlinks and
binds both derived public addresses to the authenticated enrollment snapshot.
Only the 32-byte agreement key and public identity survive the decode; the
signing seed is not copied into call enrollment. The material is not Codable
or exposed through the web bridge. Six native tests are prepared, including
decryption of the Python-generated signed fixture, malformed files, symlink
rejection and nonblocking rejection of directories/named pipes. The fixture's public identity and both addresses passed the host
interoperability check. Native qualification and opt-in Keychain caching remain.

The call-enrollment snapshot now also retains the saved roster separately from
currently eligible callers and exposes a stable policy digest. Previously
selected public keys can be supplied through a bounded, authenticated,
CSRF-protected read-only refresh after a cold start. Their derived addresses
must still match saved contacts and pass the actual incoming-call policy;
unknown contacts are not approved and no keys enter Reticulum's routing cache.
DND, removal and blocks change the digest, while a missing recall entry or codec
change does not. All 49 focused enrollment/provider/message checks passed.
The native consent-update and opt-in controller still need wiring.

The combined Nomad UI run on `00f9bb3` passed visible page and link assertions
but failed its native export assertion. The retained recording shows the
simulator's accessibility link rectangle shifted right by its text width; the
test tapped empty page space. The test now touches the known left-aligned
fixture link relative to its visible document and retains every export,
filename and share-control assertion. The production download policy and
budgets are unchanged. Debug-only diagnostics report only schemes and decision
flags, never URLs, filenames or file contents. Full simulator reruns are required.

### Native call-alert consent safeguards (qualification pending)

`NextCallWakeEnrollment` separates the private native consent record from the
public provider subscription. The provider DTO contains only `recipient_key`,
`token` and `callers`; it cannot include an enrollment bearer, contact names,
installation marker or private agreement key. The Keychain service is scoped to
the actual app bundle and uses After First Unlock, This Device Only access.
Missing enrollment is distinguished from an inaccessible Keychain.

The record checks the recipient agreement/public-key binding, every selected
caller’s voice-address binding, duplicate/bounded caller lists, record size,
provider URL and the signed protocol’s audience alphabet. Beginning revocation
removes the agreement key immediately; remote-removal metadata can remain while
the provider is unavailable. A record marked for removal cannot create a wake
context, and its provider request contains a null token and no callers.

`NextCallWakeInstallation` adds a random, app-container marker only during
explicit foreground opt-in. Cold-start reads never create one. Reinstalling the
app therefore cannot silently reuse consent left in the Keychain. Symlinks,
named pipes, malformed or publicly readable markers fail closed. Creation uses
exclusive, owner-only files with Until First User Authentication protection.

These are integration prerequisites with new native regression tests. They do
not yet add a consent screen, provider enrollment controller or sender route,
and no installed personal preview registers APNs through them. Actual Apple
push delivery and a locked physical iPhone remain separate release gates.
The workflow offers GitHub’s `macos-26-intel` runner for capacity recovery while
retaining the default Arm runner and all test assertions.

### Nomad actionable-link accessibility repair

The retained iPad recording and hierarchy showed a plain screen-reader span
positioned after its visible link text. WebKit used that clipped child as the
accessible link location. This could make a visible file link untappable
through accessibility, especially in a narrow browser panel.

The shared parser repair puts that same plain name on the link itself and
hides the redundant clipped child from accessibility. Explicit names and label
references, visible font glyphs, destinations, roles and keyboard activation
remain intact. The iOS adapter verifies the pinned parser checksum before
carrying the same helper into the released frontend. The opaque renderer's
sandbox, CSP and private API boundaries are unchanged.

Three new frontend regressions failed before the repair. All 151 related
frontend tests passed afterward, and real local WebKit loaded the signed page,
kept its link name, received the exact 36-byte file, and passed a warm reload.
The iOS UI test again requires normal link hittability and a standard tap,
followed by the native filename and sharing controls. Its simulator/device
qualification remains pending; no failed candidate is installed or released.

### Historical call-alert enrollment foundation

The next native controller serializes registrations, persists the possibility
of provider registration before an upload, and checks current consent, token,
permissions and installation again immediately before a queued request starts.
Local turn-off stops only the VoIP registry and clears the agreement secret;
a separate installation-marker invalidation prevents an old Keychain record
from silently restoring consent if a later save fails. Removal retries keep
only the metadata necessary to finish unsubscribing.

Policy changes pause alerts and preserve the chosen public contacts for an
explicit review. They never approve a new contact automatically. Provider
rejections are distinguished from connectivity errors, and a rotated removal
code can complete an existing unsubscribe without restoring call consent.
The production registry, dispatcher, normal message-push registration and
Reticulum runtime remain independent.

The simulator-only `CallConsentChecks` target compiles actual production source
and the same regression tests without the Python/audio build. It has no radio,
network enrollment, APNs entitlement or USB-device target. Its result verifier
requires every selected case to pass with no skipped tests and records source
digests. Complete app qualification remains separate. Controller tests and
App-delegate/UI/policy-hook wiring are still required; this code has not enabled
push alerts on either installed iPad app or changed regular Family.

#### Native incoming-call enrollment follow-up

Development source now connects the native Reticulum call-wake enrollment
controller to the application launch lifecycle and **Calling → Incoming call
alerts**. It uses explicit caller selection, identity-bound public metadata,
private Keychain storage and a separate install marker. The local controller
ends consent before provider cleanup, serializes token changes and removal,
and pauses when the saved calling policy changes. Personal previews cannot
start PushKit registration. The native dispatcher rechecks this app's own
identity before using a cached enrollment.

The controller's initial 47 native tests passed on both simulators; the follow-up
53-case suite and the full app/UI wiring have separate Xcode qualification runs.
The actual private HTTP policy-change tests cover native digest delivery before
acknowledgment and safe alert suspension when the native bridge rejects an
update. These checks do not prove real APNs delivery. Signed outbound call
hints, cancellation-state reconciliation, operational APNs and real suspended
call testing are still release gates. SIP suspended-call delivery also remains
unqualified. Do not describe this feature as completed background calling yet.

## December 3 qualification and full-profile recovery

The separate physical neXt preview is **542.1 / 0.1.34**. The source-pinned
wheel, interface and native adapter archive passed both complete 305-case
Apple Silicon simulator suites and both unsigned archives. Its personal-signing
upgrade preserved all saved files, identity, thirteen messages, two contacts
and four TCP peers. Cold launch returned the visible conversation. Both Family
apps remained unchanged. Hosted-runner capacity cancellations and the earlier
Intel accessibility failures remain retained as unsuccessful attempts.

Development source adds a password-encrypted full app backup, with SQLite
snapshots taken through the database backup API. Imported archives are bounded,
authenticated and checked for unsafe paths before an explicitly confirmed cold
restore. The previous setup is kept separately; its recovery controls make a
new candidate rather than moving or changing the saved copy. Restores reset
native message-notification baselines and require location recipients to be
authorized again. Passwords in Keychain, Bluetooth pairing and push enrollment
are device-specific and are not transferred.

The 69-case backup component suite passed on both simulators with original
artifact digests and production source hashes verified. The retained-setup
follow-up and device-consent isolation checks bring its candidate component
suite to 75 and the planned complete app suite to 382 cases per simulator. Those new native
checks and physical Files/share-sheet/restore gestures are still pending.
No owner profile has been exported or restored, and the installed preview
remains 542.1 until the new candidate qualifies. Fully suspended push alerts,
physical iPhone verification and Apple enrollment remain separate gates.

### Static Nomad page hosting in development

The iOS runtime now exposes the existing page-node management API behind the
same private session and CSRF checks as other settings. Owners can create,
rename, start, stop and remove static nodes, edit Micron pages and upload files.
Saved nodes reopen stopped; starting or announcing one is an explicit action.
Hosting depends on iOS allowing neXt to run and does not provide an always-on
server while the app is suspended.
Their content and Reticulum identities survive restarting the app. Runtime
shutdown stops each node and its timers.

A private loopback peer verified the standard Reticulum page and streamed-file
responses through the actual app API. The local browser uses the same page and
file handlers without trying to link to itself. Inline-image grants belong to
the actual browser socket, node, page and referenced file, expire and are bounded,
and disappear when that socket disconnects. These checks do not use public peers
or broadcast on a radio.

Executable desktop pages cannot run on iOS. Restored scripts stay available to
the owner in the editor, but neither execute nor publish their source. An
unsupported execution setting is rejected before changing other node settings.
Xcode packaging, native page-node controls and physical-device gestures still
need verification; this is not a claim that the public release includes hosting.

The hosting controls also passed an actual Linux WebKit UI check with the pinned
0.1.34 frontend: create, edit, start, view the served page and stop. Its point
lookup regression failed before the repair and now resolves the verified node's
name, including after navigating from the hosting screen. This is a WebKit host
check, not a physical iPad gesture test. The 81 focused checks and 1,064 broader
Family regression cases passed locally; native Xcode qualification remains open.
