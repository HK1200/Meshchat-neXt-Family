# Public-launch readiness

Last reconciled: December 3, 2026 (UTC). This is the current gate list; older
entries in the iOS audits retain historical results and failed attempts.

## Released Android and desktop builds

| Product | Current public version | Verified release gates | Distribution status |
| --- | --- | --- | --- |
| neXt | [0.1.32](https://github.com/HK1200/Meshchat-neXt/releases/tag/v0.1.32), Android code 37 | Ten exact-source CI gates; matching platform versions; eight updater selections and ten actual downloads; GitHub/Play candidate upgrades and process-death recovery passed | GitHub release available; code 37 queued for Play closed-test review |
| Family | [0.6.33](https://github.com/HK1200/Meshchat-neXt-Family/releases/tag/v0.6.33), Android code 47 | Existing signing key; public APK/feed hashes; GitHub → Play → GitHub in-place candidate upgrades on the OnePlus 9 preserved settings, contacts, history and identity | GitHub release and code 47 Play closed test available |

The OnePlus 9 upgrade profile contained one approved contact and no saved chat
messages. Its complete saved state was compared, but that alone does not
qualify a nonempty physical-device message/photo-history upgrade. The exact
neXt 0.1.32 GitHub and Play APKs separately preserved five real signed messages,
a valid PNG, a file, contact, settings and identity on an Android 16 emulator,
including actual process-death recovery. Keep the physical nonempty case in the
remaining device matrix. The separate iPad upgrade preserved thirteen neXt
messages and seven Family test contacts with nonempty history.

neXt code 37 is queued under Changes in review while quick checks complete;
code 36 remains available until Google approves it. The Play release page shows
Family code 47 (0.6.33) serving closed testers;
there are no unpublished changes. Internal testing still shows code 46. Both
refreshed Play dashboards show twelve testers opted in continuously for nine
days, and production access remains disabled. Recheck before applying.

Family's GitHub edition retains approved rooms and Relay Chat. Its Play edition
excludes those features. The current-package updater offers 0.6.33; the retired
preview-package feed intentionally remains at the 0.6.21 transfer build. Do not
replace that frozen feed or reinstall an older package over the current app.

## iPhone and iPad gates

Neither iOS app is a public release. Regular Family on the owner's iPad remains
47.6 and must not be replaced by a development test install.

| Area | Evidence already obtained | Remaining launch gate |
| --- | --- | --- |
| Family Bluetooth messaging | Separate Mailbox Test 516.1 passed text in both directions through RNode and MeshCore; owner confirmed both physically locked-screen banners. 526.1 preserved the profiles and received new approved MeshCore messages after restart | Repeat current-source outgoing, network-change and long-idle cases; test on a physical iPhone |
| Family location | Locked-screen updates and the Stop control passed on the separate iPad app | Repeat current-source expiry/movement and actual map/picker gestures; keep sharing off outside an explicit test |
| Family calls | Private SIP speech passed both directions with the 9; Reticulum and native call controls have simulator/device evidence | Acoustic level, headset/interruption and locked incoming-call matrix on current source |
| neXt interface and messages | Signed text, files/photos, original history and identity survived actual iPad upgrades/restarts; 533.1 passed 297 actual cases on each simulator; its upgrade retained all thirteen messages and two contacts, and the physical conversation/composer returned after twenty minutes in the background | Repeat longer idle, memory-pressure and locked/suspended cases; the original 517.1 blank-screen negative is retained |
| neXt radios and tools | Native controls and private transport/runtime checks exist | Family's hardware results do not qualify neXt's radio controls. Finish its actual-device radio, picker, interruption and recovery matrix |
| Suspended alerts | Paired-radio wakeups and mock signed push hints have passed separate tests | Real APNs/PushKit, deployed provider, entitlement and suspended-call tests remain; do not promise always-on TCP or SIP availability |
| Recovery | neXt's standard private identity export and staged restore are implemented | Complete portable settings/history recovery and physical Files/export checks; identity-only export is not a complete app backup |
| Wider desktop parity | The neXt Nomad client, files, terminal, network diagnostics and room integrations have native/runtime tests | Complete or explicitly qualify remaining hosting/crawling and platform-specific tools; menus alone do not prove functionality |
| Apple distribution | Unsigned device/App Store archives and personal test signing are available | Owner authorization for Apple enrollment, distribution signing, TestFlight and submission remains on hold |

The current readiness repair requires visible content rather than an empty
mounted container. Its complete native/Messages suites passed on both
simulators, and the physical cold and twenty-minute background-return displays were
inspected. Preserve original failures and distinguish DOM geometry, visible
foreground recovery and locked/suspended delivery; none substitutes for the other.

## Release procedure

1. Resolve applicable software and device gates above. Do not reuse a Family
   result as proof of a neXt feature or an awake result as a locked-screen test.
2. Pin the source commit and verify actual executed test cases, original CI
   artifact digests, packaged first-party modules and native signatures/seals.
3. Sign Android updates with each app's existing key. Qualify the exact signed
   artifacts and both updater paths over existing installations; preserve all
   identities and settings. Keep every stable neXt platform on the same version.
4. Publish versioned downloads and verified feeds, then independently download
   the public artifacts and verify hashes/version/signature. Check post-release
   workflows and Play review status.
5. Complete the separate Play production and Apple distribution gates when
   eligible and authorized. Never substitute a development/personal test IPA
   for a public iOS release.

Setup/recovery: [Family on iPhone/iPad](IOS_SETUP_AND_RECOVERY.md),
[Family initial setup](INITIAL_SETUP.md), [build instructions](BUILDING.md).
Detailed evidence: [Family iOS audit](../ios/FEATURE-PARITY.md) and
[neXt iOS audit](../ios/NEXT_FEATURE_PARITY.md).
