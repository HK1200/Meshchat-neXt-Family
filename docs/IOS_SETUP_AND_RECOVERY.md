# Family and neXt on iPhone and iPad: setup and recovery

The first-setup, approved-contact and Guardian sections describe Family.
Sections labelled neXt describe its separate iOS preview.

This guide describes the native live Family app. The sample **FamilyPreview**
app is a separate interface demonstration. The separate **Family Mailbox Test**
install is for testing; keep an existing regular Family install intact when
trying it. The separate neXt iOS preview includes Reticulum messaging and development
integrations for calling, radios, maps and mailbox delivery. It does not yet
qualify every desktop/Android neXt feature.

The iOS app is still under verification. It is not yet an App Store release.
See [the feature and device verification audit](../ios/FEATURE-PARITY.md) for the
remaining checks. Incoming calls while fully suspended and real Apple push
alerts are not yet verified release capabilities.

## Install or update without starting over

Use the same app identifier and signing team as the existing installation.
Install an update over that app; do not delete it first. A separate test app has
its own contacts, guardian password and Reticulum identity. It does not update
or inherit the regular app's setup.

For a personal-signed test build, use the existing signing account in iLoader.
If sign-in fails, check the official iLoader release notes and update from its
official source before retrying. Enter account credentials and verification
codes in iLoader, not in a chat. If the device reports a trust or Developer Mode
requirement, complete it on the unlocked device. A stock iPad does not need to
be jailbroken for these test installations.

If signing expires, renew signing and reinstall over the same app. Do not
uninstall as a troubleshooting step: that can remove its locally stored data.
Before updating, check the contact list, a recent conversation and **My contact
QR**; check the same items afterward. The public Reticulum addresses should
remain the same. Keep a private backup before a development upgrade.

### neXt iOS updates

In the neXt iOS preview, **Settings → Maintenance** explains how to update this
installation. Personal-signed builds direct you to install the new build over
the existing app with iLoader. App Store builds use Apple’s update system.
Keep the same app identifier and signing team to preserve the setup. The iOS
screen reports this installation method; it does not check App Store availability.

### neXt preview identity backup and restore

The neXt preview includes **Identity backup** under the native bell screen,
and **Identity backup or restore** on setup and startup recovery screens.
This feature was first qualified in development build **465.1**.
Its fourteen native recovery tests and the confirmation/cancellation interface
check passed on both simulators. The actual iPad upgrade preserved its existing
identity and history; a physical Files export/import check remains pending.

Choose **Save identity backup**, confirm that it is a private key and save the
file through Files. Anyone with that file can use the Reticulum identity: keep
it private rather than sharing it as a contact card. It uses the standard
64-byte Reticulum identity format, compatible with desktop identity exports.
A contact QR, public messaging address or database backup is not this key file.

To restore, choose the identity file and check its messaging address before
confirming **Restore after restart**. The running app keeps its current identity
until you close it from the app switcher and open it again. neXt retains the
previous key under **Previous identities on this device**, so you can return to
its conversations. **Cancel pending restore** leaves the current identity active.
Reticulum conversations stay in their existing local database; restoring a key
does not import another installation’s history. Connection, radio and map
settings belong to this installation. This identity-only file does not contain
message history, preferences, SIP passwords or radio pairing; it is not a
complete app backup.

### neXt private app backup

Open the bell → **Message alerts** → **Private app backup** to save your
messaging identity, contacts, conversations, received files and local app
settings together. This is separate from the identity-only file above.

1. Enter and confirm a long passphrase, such as five unrelated words. For
   letters and numbers, use 20–256 characters; emoji and other text can reach
   the encoded limit sooner. The screen explains when a password is too short
   or too long. Tap **Done typing** to close the keyboard before continuing.
2. Tap **Create encrypted backup**. When **Private backup** opens, choose
   **Save backup to Files** and select a private destination. **Share encrypted
   backup** offers another destination if needed.
3. Keep the `.nxtbackup` file and its password somewhere private. neXt cannot
   recover a forgotten backup password. The encrypted snapshot supports up to
   2 GB, including downloaded maps.

If preparation stops, keep the failing step and short diagnostic code shown on
the screen. Retry after other file activity finishes; do not uninstall neXt or
delete its data. Current previews fix the earlier directory-path error and
explain unsupported password lengths before starting the backup.

To restore, use the same or a newer neXt version:

1. Enter the backup password and tap **Choose encrypted backup**. Browse to
   the file in Files; a newly saved file may not appear in Recents.
2. Review the backup date, app version and messaging address before choosing
   **Restore after restart**, then **Prepare restore** in the confirmation.
3. Close neXt from the app switcher and reopen it. The original setup is retained
   on the device; **Cancel pending restore** leaves it active.

Saved passwords, push enrollment and Bluetooth pairing stay with the device and
are not included in the portable file. Location sharing stays stopped after
restoration. This is a neXt profile backup, not an import into Family or a public
contact card.

The iOS backup feature is still under verification. Encrypted creation and
**Save backup to Files** completed again on the actual iPad preview, build
654.1, with its identity, contacts, messages and preferences preserved. Only the
new test export and empty test folder were removed; the earlier private iCloud
backup remained intact. Build 628.1 previously passed native password-boundary
and full-profile encryption checks on the same iPad after an upgrade that
preserved all 9,991 saved files. Other sharing
destinations and physical import/restore still need verification. Recovery tests
use disposable profiles; see the
[current verification record](RELEASE_READINESS.md#current-iphoneipad-qualification).
Do not restore over your regular setup just to try the feature.

## First setup and approved contacts

1. Create and confirm a guardian password. A fresh install has no preset password.
2. Open the shield button for **Guardian settings**. Run **Permission checkup**.
   Grant permissions for the features you intend to use. Bluetooth is needed for
   radios, microphone for calls, camera for live QR scanning and location for GPS.
3. Set a nickname under **Device name** and tap **Save device name**.
4. Use **Add approved contact**. Scan a contact card, select a QR image or use
   discovery, then review the addresses and save. To share this device's public
   addresses, use **My contact QR**. Each device must approve the other for private
   conversations and calls to work in both directions.

Use **Day mode** or **Night mode** without unlocking Guardian settings.

In the current development source, a Guardian unlock lasts at most 15 minutes.
Save edits before leaving the device. If settings return to the password form,
unlock again; the saved contacts, identity and settings stay in place. Closing
or reopening the app is not a reason to create a new setup.

## Connect only the services you use

Under **Reticulum TCP peers**, each endpoint has its own status and saved settings:

| Peer                     | Port   |
| ------------------------ | ------ |
| `rmap.world`             | `4343` |
| `rmap.world`             | `4242` |
| `reticulum.washmesh.net` | `7242` |
| `rns.chimesh.org`        | `4242` |

Select a row to edit it, change its enabled state and tap **Save peer**. Use
**Add TCP peer** for a private or additional server. Existing custom profiles
can leave the public peers disabled; inspect each row rather than assuming
that saving one enables every connection.

A connected socket does not guarantee that a destination has announced or that
a route is available. If a message cannot find a path, check the full contact
address, the other device's connection and its announce. Try another enabled
peer before changing radio settings or deleting a contact. An internet peer
outage does not require removing the app or resetting its identity.

For an **RNode**, select **Bluetooth LE**, tap **Find Bluetooth radios**, choose
the radio and save its profile. For the first connection, put the radio itself
in pairing mode and enter its current PIN when iPadOS asks. Merely enabling
Bluetooth on the radio may not allow a new pairing. Keep other apps and phones
disconnected from that radio. If a pairing prompt disappears repeatedly, stop
retrying, check the radio's pairing mode and check for another connected phone.
Preserve the known working frequency, bandwidth, spreading factor, coding rate
and transmit power; network profiles must match.

If iPadOS reports **Peer removed pairing information**, the saved Bluetooth
bond is no longer accepted by the radio. Repeated connection attempts do not
repair that bond. A guardian may need to forget only that radio in the iPad's
**Settings → Bluetooth**, put the radio into pairing mode and select/save it
again in Family. This is a pairing-recovery step, not a reason to reset the
app, delete contacts or change the radio's frequency settings. Do not remove
other phones' pairings. The app cannot dismiss or approve the iPadOS pairing
prompt for you.

For **MeshCore companion**, enable the service, choose the intended Bluetooth
radio and save. Keep approved private-message reception enabled if needed.
Radio acknowledgement confirms delivery to a companion; the recipient's Family
app still needs the sender approved before it admits the private message.

## Messages, photos and files

Open an approved contact to chat. **Automatic** chooses an available approved
connection; use **Connection** when you want a particular service. The current
development interface keeps the message box and **Send** above the keyboard,
with conversation history scrolling separately.

Tap the paperclip to choose photos or files, review the attachments and photo
quality, then return to the message. Photos and files use Reticulum. A Reticulum
message supports up to 9.95 MB; larger selections need separate messages. The
screen explains an unavailable connection or attachment limit before sending,
and keeps the unsent draft available.

## Calls and alerts

For Reticulum, enable **Reticulum calling** and approve the contact's voice
address. For SIP, open **SIP calling**, enter the provider account and password,
save and wait for registration. Add the contact's SIP address or extension.
The iPad uses its speaker unless a headset is connected.
Open **Call** in the contact's chat to review Automatic or choose an available
approved calling method. When no approved method is available, Call stays
disabled.

In the current development build, SIP supports outgoing calls to approved
contacts. Family declines incoming SIP calls because the provider has not
verified the caller. Saving an address or enabling the iOS call screen does
not change this. For calls between two Family test builds, choose **Reticulum**
and check that each guardian has approved the other person's voice address.

**Use iOS call screen** enables system Answer, Decline, End and Mute controls.
It does not make a suspended Family app continuously reachable. Keep Family
open to receive new Reticulum calls in the current test builds. Calls already answered
can continue when the screen locks. **Keep screen awake for calls** is optional
and applies while Family is open.

For message alerts, enable notifications in Family and check the device's
notification settings. Bluetooth can wake the app for radio traffic, but this
depends on a connected/restorable radio and iOS scheduling. A TCP connection
alone does not keep iOS running indefinitely in the background.

An **Offline message mailbox** stores encrypted mail for later retrieval.
Configure a trusted LXMF propagation node and exchange the approved contact's
verified identity first. The sender must use that mailbox for offline delivery.
Family checks on return to the app and requests background checks; iOS controls
when those checks run. Optional **Mailbox push alerts** need a compatible
provider and a push-enabled signed build. Free personal signing and mock-provider
checks do not prove real Apple push delivery.

## Share and stop location

Location policy is on **Guardian settings → Location sharing**, not in the
contact editor.

1. Under **Approved location contacts**, select only the intended recipients,
   enable the Family map and tap **Save location policy**.
2. If needed, turn on **Continue sharing with the screen locked** and tap
   **Save background sharing**. It starts off.
3. Choose a duration and tap **Start sharing** while Family is open. Allow
   location access and Precise Location when requested.
4. To end the session, tap **Stop sharing**. If locked-screen sharing is no
   longer wanted, switch it off and save that setting too.

Locked-screen location sharing uses iOS's location indicator and more battery.
Force-quitting the app ends its location session. The map shows the time of the
last received update; a pin is not proof that the person is still there.

## Recover without losing setup

- **Guardian page empty:** close Guardian settings, reopen the shield and unlock
  again. Keep the existing setup; do not reset the app. The current development
  repair returns expired access to the password form automatically.
- **No radio connection:** check radio power, battery, Bluetooth permission and
  competing connections before changing the saved pairing or RF profile.
- **No new TCP messages while locked:** reopen Family and let its mailbox check
  finish. Review the background-delivery limitations above.
- **Calls silent:** check microphone permission, call registration/path, output
  volume and any headset. Test with the devices apart to avoid speaker feedback.
- **Map unavailable offline:** download or import a supported map under
  **Offline maps** before going offline. Do not remove the only regional map
  while testing another download.
- **Update or launch failure:** keep the app installed and preserve its backup.
  Confirm the bundle/signing identity before retrying an in-place installation.

For a bug report, include the app/build version, connection method, whether the
screen was locked and the visible error. Do not send guardian passwords, SIP
passwords, Apple credentials or private location history.

### neXt preview: sending through a mailbox

In the separate neXt iOS preview, open **Offline mailbox** and save the relay's
propagation address. Receiving checks do not automatically enable sending.
**Use mailbox when a direct message fails** is off by default. If you enable it
and save, Automatic delivery can use that relay when a known recipient is
offline; the Propagated delivery choice uses the same saved opt-in. The relay
holds encrypted content and can observe delivery metadata. A verified contact
identity must already be known, so an address alone is insufficient for an
offline first message.

**Sent** means the relay accepted the message. It does not prove the recipient
received or read it. **Delivered** is reserved for a recipient delivery proof.
Turning this option off prevents new fallback attempts; it cannot recall a
message already accepted by a relay. Development builds keep a private signed restart record for an ordinary
message once it has entered Sending. When neXt runs again with a connected
interface, it can retry that original message identifier, including its files
and photos. Deleting the conversation cancels its saved send. Blocking is checked
again, a changed or disabled mailbox cannot receive a pending propagated send,
and location updates are never replayed. Old unsent messages created before
this journal existed remain failed; they cannot be safely reconstructed from
preview text alone. This recovery runs while the app executes and does not
wake a fully suspended device.

### neXt bots (development source)

Open **More → Tools → LXMFy Bots**, choose a bundled template, review its settings
and select **Create & Start**. The templates include Echo, Notes, Reminders,
custom fixed replies and Relay Chat. A new Echo Bot sends a welcome on your
first message; then try `echo Hello`. Select **Chat** beside a saved bot to open
its private conversation. **Stop Bot** keeps its identity and saved data, and
it stays stopped after reopening neXt. Delete only when you want to remove that
bot's stored identity and data.
Its ordinary conversation stays in Messages. Delete that conversation separately
if you also want to remove its local history; selecting one conversation keeps
the others.

Bots use your saved offline-mailbox choice unless you set an explicit choice
in that bot's LXMF settings. Returning to **Inherit** removes its old override.
Disabling inherited failed-send fallback clears that bot's cached relay; a
separately configured per-bot relay remains an explicit independent choice.

Bots run while neXt is active. iOS can pause them and their scheduled reminders
when the app is suspended. They do not become continuously available servers.
Native simulator and physical-device qualification of this new source is still
pending; it is not part of the installed 819.1 preview.

### neXt preview: location and map updates

Location sharing starts **Disabled**. In neXt Settings, choose Browser GPS for
an explicit device fix, or Manual for coordinates you enter yourself. Reviewing
the permission guide or opening the map does not send your position. To send it,
open a conversation and choose the location action, then confirm the recipient.
The native **Location sharing** panel lets you select Reticulum recipients and
choose 15 minutes, one hour, or until stopped. **Continue with the screen locked**
is off by default and is saved separately for each started session. Start while
neXt is open and accept While Using the App location permission if requested.
iOS displays its location indicator during background sharing. Foreground-only
sessions pause when locked; cold starts do not resume GPS without your action.

Use **Stop sharing** in the conversation, **Stop all sharing**, or the native
panel to end a session. Expiry keeps the original deadline even if sending is
waiting for a route. Updates are limited to once a minute while moving and every
five minutes when stationary. Both simulators have proved the actual native GPS
update, signed Reticulum receipt and chat Stop path. On the actual neXt iPad
639.1, fresh signed Reticulum updates arrived while physically locked, the
fifteen-minute session expired, and the explicit Stop control ended a separate
session. A gap in the host receiver's observation is retained; uninterrupted
extended coverage, MeshCore location and phone behavior still need verification.
Existing Manual and MeshCore foreground controls remain available.
Development builds also list saved MeshCore users whose private location sharing
permission is already enabled in the MeshCore contact controls. Starting a native
session does not enable that underlying permission. Each target uses its full
radio identity, private user key and current sharing-permission revision. Turning
that permission off and on requires selecting and starting the recipient again.
These sessions use encrypted direct messages, never a room or channel. The
existing chat/global Stop buttons also stop native MeshCore sharing. Real-radio
locked sharing in neXt still needs verification before public release.

Received signed location updates appear on the map with their timestamp. They
do not create message alerts, unread chats or empty chat bubbles. Location data
is not sent through mailbox fallback, where delayed coordinates could become
misleading. Disabling location sharing while a fix is waiting for a route
cancels that pending submission.

### neXt recipient mailbox alerts (development preview)

In neXt, open **Offline mailbox → Recipient mailbox alerts**. Choose a saved
Reticulum contact, then enter the HTTPS alert provider, audience and propagation
address supplied by that recipient. Save explicitly; leaving this form does not
enable a draft route. **Remove recipient alerts**, or deleting the contact,
revokes the route. Unsaved drafts stay separate for each contact while the
editor is open. No provider request is made by opening or saving this form.

Use the same propagation relay for sending and for the recipient's mailbox. A
signed hint is sent only after that exact relay accepts an encrypted message.
Direct delivery sends no hint. The hint contains public routing metadata and an
encrypted packet identifier, without text or attachments. Enrollment secrets
and Apple device tokens are receiving-side credentials; never enter or share
them in this sender form.

This sender integration does not make the current personal-signed neXt preview
receive Apple push alerts. Receiving-side enrollment, Apple push entitlements
and a functioning provider remain separate requirements. Ordinary TCP or SIP
traffic cannot guarantee that a fully suspended iPhone or iPad wakes.

### neXt receiving mailbox alerts (development source)

After saving an offline mailbox, open **Offline mailbox → Mailbox push alerts**.
The chosen provider supplies its HTTPS address and private enrollment code.
Select which verified saved Reticulum contacts may send alerts, then explicitly
enable the service. The code is stored only in neXt’s private Keychain. New
phonebook contacts do not automatically receive push permission. Saved contact
removals and Apple token changes are synced while neXt runs.

Personal-signed previews cannot enable Apple push alerts. Their radio
notifications and ordinary mailbox retrieval remain available. A future
push-enabled signed build must use a matching Apple profile, provider topic and
APNs environment. Apple enrollment remains on hold; real APNs delivery has not
been qualified. Opening the settings does not request permission or upload data.

The provider and Apple receive a generic alert rather than message text. Tap it
to open Messages and retrieve encrypted mail. This does not guarantee silent
retrieval while fully suspended or wake incoming calls. **Turn off push alerts**
stays pending until the provider confirms removal; reopen neXt online or use
Retry if needed. Family’s enrollment, account and settings remain separate.

### neXt conversation folders and pins (development source)

Open **Messages → Conversations**. Use **Create folder** beside Folders to
organize conversations. A conversation’s context menu lets you pin it or move
it into a folder. Select **All messages**, **Uncategorized**, or a named folder
to change the view. Search and the Unread, Failed and Attachments filters apply
to the conversation list. Pins appear before ordinary conversations, including
when the list spans multiple pages.

The folders menu exports and imports folder names and assignments in neXt’s
JSON format. Imported folder identifiers are matched by name rather than
replacing unrelated existing folders. A rejected import preserves the previous
state. Reimporting an unchanged assignment preserves its timestamps. Removing
a folder moves its assignments to Uncategorized and does not delete contacts,
messages or pins. These local labels never approve calls, add contacts, enable
location sharing or authorize mailbox push senders.

The private backend and archived-interface browser checks have passed. Native
folder interaction and real-device sharing/pickers still need qualification.

### neXt local history deletion (development source)

In Conversations, use selection mode to select chats, choose **Delete**, then
confirm. Contacts remain available, and a fresh signed message creates a new
conversation. Folder assignments and pins for the deleted chats are cleared;
the folders themselves remain. Deleting history is a local action: copies
already received by another device and files exported to Files remain there.

The app retains only local deleted-packet identifiers to ignore late delivery
callbacks and repeated copies of those packets. Deleted content is removed
from the message history and attachment endpoints. A failed database write
preserves the previous chats, notification state and folder assignments.

### neXt voice notes and contact sharing

The development preview converts a recorded voice note to standard Opus/Ogg for
LXMF delivery. Incoming Opus notes use a bounded WAV playback preview on iOS;
the original encoded data is kept. Maximum encoded size and playback length are
separate limits: the WAV preview is limited to 8 MB of decoded PCM. A message
can be saved even when its recording is too long for inline playback. Native
microphone recording and playback controls still need physical UI verification.

**My contact QR** normally shares the plain Reticulum messaging address. In
builds with **Family contact**, choose that format to include your saved
nickname, public identity and voice address when Reticulum calling is enabled.
A Family guardian still reviews and approves the imported contact. Neither card
contains a private identity key, SIP password or Apple credentials.

### neXt contact codes and local blocking (development preview)

Open **My contact QR → Add contact** to scan a QR, choose a QR image, or paste a
Reticulum contact code. Review the name and address, then tap **Save contact**.
Scanning and reviewing do not approve or save a contact. Existing contacts are
shown for review without being renamed or added twice. Public identity keys
must match the supplied address. MeshCore and SIP details are handled in their
own service menus; this Reticulum importer does not silently approve them.

**Blocked destinations** applies to private messages and calls. Blocking removes
that contact's local history and cancels its location sessions and mailbox-alert
route. New blocked traffic is rejected before inbox records or notifications.
Unblocking allows future traffic; it does not restore removed history or restart
sharing. This is a local communication block, not a Reticulum transport
blackhole announcement.

### Recovering a stalled Reticulum send after reconnect (development source)

A live connection change can leave an LXMF direct message marked Sending after
its old delivery link has gone away. The development recovery waits for an
active replacement link, then lets LXMF continue the same queued packet. It
preserves the packet's identity, original retry budget and delivery callbacks.
It does not revive cancelled or completed messages, enable mailbox fallback or
requeue live location telemetry. Closing the app still does not create a
persistent outbound queue; the restart limitation above remains.

The separate iPad test completed signed messages and replies before and after
two full TCP retirements with the receiving peer using this recovery. The
unmodified receiver's stalled state was retained as the negative reference.
This is a private reconnect check, not a completed Wi-Fi/cellular or independent
public-provider failover test. No firewall settings were changed.

### Pending messages and offline recipients

The development neXt restart journal retains the recipient's public key beside
the original signed packet, so a recipient who is offline does not have to
announce again before an opted-in mailbox send can resume. neXt checks that
the public key belongs to the saved LXMF address before using it. This retains
no recipient private key and sends no additional identity data. Older pending
records without that public key remain readable and may still need a verified
announce. Exact source `e048311` passed both full simulator suites and the physical iPad restart test with the original signed message, attachment and photo. This does not qualify fully suspended delivery.

### neXt RNCP files (development preview)

RNCP is separate from ordinary chat attachments. Open **More → Tools → RNCP**.
The receiver must start its RNCP listener, approve the sending Reticulum
identity and supply the RNCP receive address. A contact's LXMF messaging
address is not an RNCP receive address.

Use **Browse** to select a file from Files, then send it to that receive
address. The current managed picker imports a private copy, up to 512 MiB per
file when storage permits. Importing does not expose it to remote fetching.
The app does not request access to the device's whole filesystem. A selected
import stays protected from deletion while its send is finding a path or
transferring. Fetching a remote file also requires the other side to enable
fetching and share that file explicitly. Disabling the listener does not delete
files already received.

Open **Received files** to share or save a received copy. Development source
also provides **Remove → Remove file** with confirmation; **Keep file** cancels.
Removal affects only that copy inside neXt. A copy saved to Files or another
app remains. A file cannot be removed while it is being sent, waiting for a
send slot or streaming to the save/share action. Use **Refresh** after the
transfer finishes.

Keep neXt visible during large transfers. iOS may pause it when locked or in
the background. If an interrupted transfer fails, reopen the app and retry;
this preview does not promise resumable RNCP transfers after termination.
These tools do not change chat attachment limits or enable mailbox delivery.

### App Store toolchain qualification

Apple currently requires Xcode 26 or later and the iOS 26 SDK or later for
App Store Connect uploads, effective April 28, 2026. See
[Apple's submission requirements](https://developer.apple.com/news/upcoming-requirements/?id=04282026a).
The supported iOS version for installing an app is a separate setting: building
with a newer SDK does not require raising the current iOS 17 deployment target.

Family's archive script rejects an older SDK before building. neXt's production
archive verifier also checks the finished app's SDK and Xcode metadata, rejecting
missing, malformed, simulator or older-toolchain metadata. The actual unsigned
neXt archive from source `e82803c` passed this gate with iOS SDK 26.5 and Xcode
26.6. This is toolchain evidence, not Apple signing, enrollment, APNs delivery,
TestFlight qualification or App Store approval. Recheck Apple's current minimum
before submitting a release.

### neXt incoming Reticulum call alerts (development source)

Open **Calling → Incoming call alerts**. This is separate from mailbox message
alerts and is off until you explicitly enable it. A compatible call-alert
provider supplies its HTTPS address, audience and enrollment code. Select the
individual saved callers you want to allow, then choose **Enable call alerts**.
Only contacts with verified public keys matching their messaging and voice
addresses are eligible. Adding another contact later does not grant call-alert
permission automatically.

Personal-signed previews explain that Apple call push is unavailable and keep
Enable disabled. They can still receive calls while neXt is running. This
screen does not enroll an Apple developer account, activate a provider or prove
that a fully suspended iPhone/iPad can ring. That still requires appropriate
Apple signing, an operational compatible provider and live device testing.
SIP needs its own compatible calling-provider wake integration; Reticulum call
alerts do not take SIP account passwords or wake arbitrary SIP registrations.

The app stores the enrollment code and native call consent in its own Keychain.
Private Reticulum key material stays native and is never returned to the web
interface or sent to the provider. The provider receives the Apple call token,
recipient public key and selected callers' public voice addresses. Apple gets
an encrypted call intent, rather than caller names or audio.

Removing contacts, blocking callers, enabling Do Not Disturb or changing call
permissions pauses call alerts for review. Open this screen, refresh permissions,
and confirm the selected callers before resuming. A voice-quality change alone
does not revoke consent. A newly installed app must obtain consent again even
if its old Keychain data survived removal.

**Turn off call alerts** ends local consent immediately. If the provider cannot
be reached, its removal remains pending; use **Retry provider setup or removal**
after reconnecting. If the provider rotated its enrollment code, paste the new
code into the removal form. That action can only finish removal, not turn
alerts back on. Ordinary message alerts, radio settings and Family's separate
installation are unaffected.

### Optional incoming Reticulum call alerts

In a compatible push-enabled build, open Guardian settings → Incoming Reticulum
call alerts. No provider or caller is selected automatically. Allow microphone
access and enable iOS call controls, choose an HTTPS call-alert provider and its
audience/enrollment code, then select individual verified, approved voice
contacts. Enable call alerts only after reviewing that selection. Mailbox
message alerts do not enable call alerts.

Personal-signed previews show this capability as unavailable. Keep Family open
to receive new calls in those previews. A working foreground call, radio wake
or simulator test does not prove delivery while iPadOS has fully suspended the
app. SIP requires a separate compatible provider wake path.

Changing the selected contacts' names, identity keys or voice approval, disabling
calling, or changing this device's identity pauses call alerts for review.
Unlock Guardian settings, refresh the caller list and explicitly confirm the
selection to resume. Turning alerts off stops local admission immediately;
if provider removal is pending, reconnect and retry removal. Never delete the
app to solve a pending removal or upgrade problem. See [Privacy](PRIVACY.md)
for the provider's data flow and retention limits.

### Calling a contact whose iPhone or iPad may be suspended

Ask that contact's guardian for the HTTPS provider and audience shown in their
Incoming Reticulum call alerts page. They can use **Share provider details**;
never ask them for their Apple token or enrollment code. In your Guardian
settings, edit the approved contact and choose **This contact’s incoming call
alerts**. Save the supplied provider and audience. The saved, verified contact
supplies its identity key automatically. Save changes to the contact's addresses
before editing a route.

The route sends nothing until you call that person. A short signed hint is
queued alongside ordinary Reticulum path discovery, and ending the call cancels
the hint. A provider failure does not prevent an ordinary call. Removing the
route stops future hints; removing the contact or changing its approved identity
also removes its route. Adding the same person later requires a fresh route.
Sender support does not need Apple enrollment on the calling device; the
recipient still needs a compatible push-enabled app and provider.

### Development interface verification

The workflow's optional **next_inspection_device** input creates a separate
unsigned Debug artifact named **next-ios-inspection-unsigned**. It is a testing
package for the neXt preview, not an App Store archive. Normal device and App
Store builds use Release and verify that the inspection argument is absent.

Inspection stays off unless that development app is launched with
`--inspect-web-interface` and the iPad owner enables Web Inspector under
Safari's Advanced settings. Use only the paired test device and the neXt page.
This does not authorize inspecting other apps, bypass the iPad passcode or
provide control of native permission dialogs. Close inspection after testing
and return to the verified Release preview. It does not require Apple enrollment.

### Recovering a selected Bluetooth radio after an iOS restart

The restoration follow-up reloads the enabled saved radio profile before
accepting a radio connection returned by iOS. It does not scan automatically or
select a different nearby radio. Disabled or removed profiles cannot retain a
connection through restoration. A failed or overflowing restored stream reports
an error and reconnects through the ordinary saved-profile path.

If a saved radio remains offline, check its power and Bluetooth mode, then
check other phones that may have reconnected automatically. Check every app
on those phones too: another Family or neXt install can hold a companion even
when the app currently on-screen says disconnected. A saved scan result can
name a radio that is not currently advertising, so confirm its connected state
before assuming the pairing is damaged. Keep only the intended app connected;
do not delete a working pairing to resolve a competing connection. One companion can
be occupied by another app even while Family shows it offline. Keep existing
pairings. If a new pairing is necessary, put the radio itself into its PIN or
pairing mode before responding to iOS; Bluetooth merely being enabled is not
the same as accepting a new pairing.

This path still needs native and physical qualification. iOS decides when to
relaunch a terminated app, and force-quitting an app can prevent background
reception until it is opened again. Bluetooth restoration does not make an
ordinary internet TCP connection or SIP registration a permanent background
service. See [Apple’s Bluetooth background guide](https://developer.apple.com/library/archive/documentation/NetworkingInternetWeb/Conceptual/CoreBluetooth_concepts/CoreBluetoothBackgroundProcessingForIOSApps/PerformingTasksWhileYourAppIsInTheBackground.html).

### Recovering an iOS startup or interface error

Keep the app installed so its identity, contacts and conversations remain
available. Close it completely from the app switcher and reopen it. Check the
installed build and any signing-expiry or developer-trust message before
changing connection settings.

A native Reticulum startup error and a web-interface load failure are separate
problems. Family's development runtime now reports the startup exception type
without putting private exception values in the visible error. If it persists,
record that type and the build number for support; do not delete or rewrite the
saved profile as a repair.

In the separate neXt preview, **Retry interface** reloads the authenticated
local interface without replacing the messaging identity or conversations.
The latest development source also recognizes a page that finishes rendering
after the fallback appears, retaining its unsent draft. That follow-up is still
under native qualification. An open TCP connection alone does not prove that a
contact's route is available; check the individual peer and radio status if
messaging also fails.

### neXt remote RNS diagnostics (development source)

In the RNS status or RNS path tool, open **Remote query**. Select a saved
management identity, or use **Create identity** and choose a name. Give the
remote transport's owner the displayed public identity hash so they can add it
to Reticulum's `remote_management_allowed` list. Enter that transport's
32-character identity hash, choose the timeout, and refresh the tool. Remote
status, path tables and announce rates use Reticulum's standard authenticated
management protocol.

Management keys stay in the app's private storage and remain separate from
your messaging identity. The current Identity backup exports the messaging
key; management keys remain with this installation. Existing management keys
are preserved when a duplicate name is entered. Local diagnostic refreshes
use the local runtime. Switching back to the local view clears the selected
remote node.

The development implementation has passed private host/protocol checks; its
new bundled-runtime check and physical iPad verification are still pending.

## neXt: automatic offline page archiving

In the separate neXt iOS app, open the bell, then **Offline page archiving**.
**Save discovered pages automatically** is off by default. Turn it on and tap
**Save** to make small Nomad pages available under **Archives**. Cancel leaves
the saved setting unchanged.

Automatic page requests do not identify your contact identity, even when a
bookmark is configured to identify for ordinary browsing. The app considers
only discovered nodes with existing nearby routes, skips slow links, and never
follows links to another node or submits form parameters. Requests are limited
to one per node each day, six per hour and thirty per day. These limits and a
node's request not to be indexed survive restarting the app. iOS still controls
when the app can run.

Calls, queued private messages and file transfers take priority over automatic page downloads. If its private indexing database cannot be read, automatic archiving stays unavailable while messaging and manual browsing continue.

Turn the option off and save to stop automatic requests. Existing archives stay
available. Automatic indexing pauses when there is no room; it does not evict
pages or versions you already saved. Manual browsing, identification choices and
explicit page saving continue to work independently.

This new control is still under native and physical-device verification. It is
not part of an App Store release.

## neXt repository sharing (development candidate)

Open **More → Tools → Repository server** and choose files for its repository.
The shipped Reticulum, LXMF, RNSh and Nomad Network packages also appear as
read-only bundled files. Imports are streamed with a 256 MiB limit. Starting the
server exposes only
these chosen repository files over plain HTTP; it does not expose messages,
identities or the app's other files.

The default listen address `127.0.0.1` is accessible only on this device. To
share on your local network, choose `0.0.0.0`, start the server, then use the
iPad's Wi-Fi address and the displayed port on the other device. Port `0`
chooses an available port. Keep neXt running during the transfer. **Stop**
closes the listener, and reopening neXt leaves it stopped while retaining its
chosen files. This feature still requires current native/device qualification
and is not present in the installed 819.1 preview.


## neXt message forwarding (development candidate)

Open **Tools → Forwarder**. Choose a rule name, enter the receiving contact's
LXMF address, and optionally limit the rule to one sender's LXMF address.
Save the rule. A successful save appears only after the app has stored it;
a failed save leaves the typed rule available to correct and retry.

An enabled rule forwards matching private messages and their supported file,
photo or audio attachments. Replies use a separate return address for that
sender and recipient so they can reach the original sender. Reticulum
announces its public verification key; message contents remain encrypted to
the recipient. Only the expected recipient's verified replies are accepted. Blocking a participant takes priority over forwarding rules. Private
location updates and control packets are excluded.

Use the rule's toggle to pause it or Delete to remove it. Pending forwarding
work survives reopening the app and retries with the same signed message ID.
The private queue holds up to 100 pending forwards and 50 MB of packet data.
If it fills, the original message is still saved in the ordinary inbox and the
Forwarder page reports the failure. Disabling a rule cancels its pending work
and releases its return-address links.

Keep neXt running for forwarding. iOS can suspend a TCP connection while the
app is closed; pending forwards resume after reopening. Radio/background
forwarding and the complete native interface journey still need qualification
for this development candidate. No public iOS release is claimed.


## neXt RNX commands (development candidate)

Open **More → Tools → RNX**, choose **Execute**, then enter a session name,
the remote host's RNX destination and a command that host supports. The remote
RNX host must authorize this device's Reticulum identity. A messaging address
and an RNX destination are different; use the address provided by the host.
Select **Create and start** to run the command and inspect its output.

On a narrow screen, use **Sessions** to return to saved commands. Their output
and status remain after reopening neXt. Reopening does not automatically run
an old command again. Stopping the local session can leave a command running
on the remote computer; check there before submitting it again.

The iOS control is an RNX client. Complete native and physical-device
qualification of this candidate is pending; it is not in the installed 819.1
preview. See the [current verification record](RELEASE_READINESS.md).

## neXt File Sync (development candidate)

Open **More → Tools → File Sync**. This uses neXt's own sync folder on the
iPhone or iPad. Use **Folder → Open** and **Upload** to copy a file into it;
the compact layout may show the folder icon without the word Open. It does
not grant a peer access to the device's whole Files library.

Configure the intended peer and its access permissions, then choose
**Start syncing** before connecting the peer. File Sync uses the peer's
Reticulum identity; use the identity supplied by that peer rather than its
LXMF messaging address. The other side needs a compatible RNS FileSync
service and appropriate permission for the files you intend to exchange.
Use a folder intended for synchronization and check its contents before
starting an exchange.

**Stop syncing** ends this service's connections while keeping its saved
settings and files. A stopped service stays stopped after reopening neXt.
Keep neXt running during a transfer; iOS may pause synchronization when it
suspends the app. Current native and physical-device qualification is still
pending, and the installed 819.1 preview does not include this candidate.
