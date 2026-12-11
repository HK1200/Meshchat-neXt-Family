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
| neXt iPhone/iPad | Separate preview 819.1 / 0.1.44 | All 1,398 actual cases and preserving upgrade passed; RNX/FileSync/repository development qualification remains pending |
| Family iPhone/iPad | Separate Mailbox Test 864.1 / 0.6.35 | All 582 current normal/Store cases and both archives verified; preserving test-only upgrade passed; physical qualification remains incomplete |

[neXt downloads](https://github.com/HK1200/Meshchat-neXt/releases/tag/v0.1.44)
· [Family downloads](https://github.com/HK1200/Meshchat-neXt-Family/releases/tag/v0.6.35)

CI, Security and Scorecard passed for the tested application sources:
Family `e55beef` and neXt `b4c86e1`. Passing those checks does not qualify an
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

The development candidate adds RNX, RNS FileSync, repository sharing and
message forwarding. All three fresh **889.1** archives passed original-artifact,
framework, resource and runtime integrity checks, including all 1,228 packaged
Python sources. The runtime correction preserves the last accepted remote
command, including interactive input, without executing it again after restart.
Private standard RNX and RNSh checks passed, and legacy sessions remain readable.
Invalid saved command metadata is rejected without overwriting the file.

The complete native workflows still require **1,413 actual passing cases**:
446 native and 25 interface cases per display. Both compact and large iPhone
runs now passed all **471 actual cases each**, independently checked against
their original artifacts. The iPad rerun passed the earlier keyboard and
messaging checks before its RNode toolbar tap failed to open the settings sheet.
That journey now uses the existing settled native-toolbar helper, including its
system-banner check, before one real tap. The original sheet, radio-profile,
identity, disabled-transmission and restart assertions remain required.

A later repeat retained another first-case failure: the large-phone test
attempted to scroll a sidebar that had not opened, and the iPad's first coordinate
tap did not open its text keyboard. The navigation helper now checks visible
sidebar controls, waits for a settled menu tap and requires the drawer to open
before scrolling. A subsequent large-phone recording shows the More tap
opening the overlapping identity footer instead. More now must be scrolled
inside the actual navigation viewport before its single expansion tap; sidebar
links keep the same visibility requirement. Forwarder inputs use
the field's normal activation and still require a real keyboard and exact text
readback. All original cases and deadlines remain. A fresh unchanged iPad
comparison is retained separately; no partial result qualifies a release.

A separate compact-phone run reached a freshly painted normal interface and
authenticated backend, then CoreSimulator timed out acknowledging its stop before
any UI case began. A bounded host-only fallback now verifies that exact owned
simulator executable using the kernel, sends only SIGTERM when needed and proves
exit before XCTest. Foreign or reused processes and unpainted startups still
block qualification. All 42 focused startup checks passed locally; native
execution of the fallback remains required.

Original failed results and recordings are retained. The preceding repairs
expand the visible system Keyboard control after file export, confirm focus and
exact Forwarder values, and use bounded drags inside the main pane in either
direction. Every original signed-reply and file-export assertion remains.
Case deadlines and application inputs are unchanged. Reusing an immutable
archive requires an exact source comparison; any runtime change requires fresh
archives. The candidate is not installed or publicly qualified.

The next source candidate adds native hosting for Echo, Notes, Reminders,
custom replies and Relay Chat bots. It uses the same pinned bundled templates
and their own identities, without desktop child processes or downloaded code.
Local checks passed real signed private replies, saved notes, twelve clean
start/stop cycles and two identified room replies against the unchanged released
hub. The protected app API also passed ordinary inbox delivery, mailbox
inheritance, changing/removing the cached inherited relay, independent explicit
bot choices, and preserving identities. All 1,271 backend tests passed locally.

Its real Bots-page journey is an additional **26th interface case**, including
the default first-message welcome, a signed command reply, stop/reopen and saved
conversation checks. This integration changes application resources: it needs
**1,416 actual native/interface records** and **three fresh archives**, and cannot
reuse 889.1's app archives. Browser viewport checks do not qualify native iOS.
The new bot source has not been installed on either owner app; current Xcode
and physical verification remain pending.

The first bot-source native qualification did not pass: compact and iPad
original records each passed all 446 native checks; compact also completed the
Forwarder interface case. Its new bot journey used an incorrect card label,
now corrected to **LXMFy Bots**, with a bounded longer scroll for the actual
last card. The iPad recording retained a collapsed More section after a
coordinate tap; the test now activates the actual settled element once and
requires its expanded chevron before scrolling to Tools. The large-phone
native SIP registration failed after repeated private 401 replies and late
200 replies. Additional secret-free peer and client timing diagnostics preserve
that investigation; no SIP deadline or production behavior is changed.

All original failed artifacts remain retained. Native failures now also export
machine-readable test records before returning the original failed build status.
The inspection archive never acquired a macOS ARM runner; GitHub explicitly
reported runner-capacity constraints. A fresh full qualification can use the
existing Intel runner choice; cancellation and partial results do not count as
passes. No owner app or saved setup was changed by these checks.

All three original **910.1** archives then passed independent integrity,
framework and resource checks, including all 1,278 packaged Python sources.
Their entire archive workflow and all five main CI jobs, Security and Scorecard
passed. Compact and iPad native private SIP signaling now passed without a
longer deadline. Compact instead timed out while loading a synthetic WebKit
readiness document; iPad passed all 446 native cases, then its recorded More
press entered sidebar reorder mode, where links intentionally do not navigate.
The test now sends one explicitly short verified-center press and also requires
that reorder mode stay closed. The WebKit readiness assertions and deadlines
are unchanged. Those originals remain retained; native qualification is still
pending, and any reuse of 910.1 requires a test-only source comparison.

The earlier forwarding failure was a real HTTP 403: an absolute URL caused the
released request client to omit its required CSRF token. Relative API paths pass
a regression using the unchanged shipped client; missing tokens remain blocked.
Twelve real router stop/start cycles also verify removal of only the retired
alias's announce listeners while primary messaging remains available. Local repository checks
passed exact 256 MiB streaming, access controls and descriptor cleanup. A real
forwarder crash/restart test passed signed replies, exact file/photo bytes,
durable pending work and link cleanup without stopping ordinary messaging.

Family Mailbox Test **864.1 / 0.6.35** is installed separately. All **234 normal
and 348 Store cases** passed, both source-equivalent archives passed integrity
checks, and all six original store screenshots were visually reviewed. Its
same-account upgrade preserved settings, contacts, messages and identities:
3,797 of 3,798 saved files were byte-identical. The only change was one new
startup entry in the test app's rolling diagnostic log; all 31 retained entries
matched. The signing team and certificate are unchanged. Verify the Guardian
relock navigation repair on the actual iPad before treating that behavior as
physically qualified. Regular Family **47.6** and neXt **819.1** are unchanged.

Both iPad radios reconnected automatically after briefly releasing the 9's
competing Fairside J connection. The 9 service was restored. On 830.1, a fresh
signed private location update reached Mint through the RNode route while the
iPad was locked, with no device queries in the measured window. No fixes
sampled after expiry arrived during the following 90 seconds. The saved session
is expired and the temporary background option is restored off. All seven
contacts, 47 pretest messages, identity and radio/TCP profiles are preserved;
regular Family and neXt's checked files are byte-identical. This does not
qualify MeshCore location or suspended TCP delivery. The separate test app is
closed to release the radios.

Current feature coverage and exact limitations are recorded in
[Family verification](../ios/FEATURE-PARITY.md) and
[neXt verification](../ios/NEXT_FEATURE_PARITY.md). Their linked histories
retain the original failed investigations and earlier hardware build scopes.
The [earlier readiness record](RELEASE_READINESS-HISTORY-20261210.md) is retained
unchanged.

## Work still required for public Apple launch

1. Complete the current candidate's actual simulator records (1,416 with bots)
   and three fresh archives, then its preserving upgrade and physical
   RNX/FileSync/repository/forwarder/bot checks. Verify Family's Guardian relock navigation on the actual
   iPad; its current complete normal and Store suites have passed. Native bot
   hosting is implemented in the next source candidate but remains unqualified. A development installation with complete
   simulator/archive evidence is not public qualification;
   every applicable complete release suite remains required.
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
closed testing after the December 8 review. neXt shows 12 testers continuously
opted in for two days; Family shows 12 for one day. Both **Apply for
production** buttons are disabled. Keep at least 12 testers continuously opted
in for the required period, then verify eligibility in Play Console before
applying. An exact unlock date is not guaranteed by these observations.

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
