# neXt Family v0.6.36

- Make outgoing SIP calls to approved contacts. Family blocks incoming SIP calls because the provider cannot verify who is calling. Other calling options are unchanged.
- Keep the existing Android app ID and signing key. Install over your current app to keep your settings, contacts, conversations and Reticulum identity. Android version code is 50.
- GitHub builds include guardian-approved rooms and Relay Chat. Store builds omit both features.

The iOS app remains a development preview. This version has not been tested on a physical iPhone. Apple enrollment remains on hold.

---

# neXt Family v0.6.35

- Keep the message entry box and Send button above the Android keyboard, including landscape layouts.
- Match the Android status and navigation areas to day or night mode. Restore the selected appearance before the page opens, including after a cold restart.
- Use Android's current window layout support while preserving the existing minimum Android version, app ID, release signing key and saved setup. Android version code is 49.
- Retain guardian-approved rooms and Relay Chat in GitHub builds; store builds continue to omit them. The iPhone/iPad app remains in development, with Apple enrollment on hold.

Install over the current public app to preserve settings, contacts, messages and Reticulum identity.

---

# neXt Family v0.6.34

- Keep late packets from an old Relay Chat connection from changing a replacement connection's state.
- Wait up to 30 seconds for a previously joined Reticulum room to reconnect when a post is explicitly rejected before transmission. Keep the draft if the room remains unavailable, and keep the interface responsive while waiting.
- Recheck guardian approval, the room destination and read-only controls before each attempt. Do not automatically replay an uncertain send or a MeshCore room post.
- Show a clear approved-contact label when an imported contact has no description.
- Apply the same recovery to Android and the iPhone/iPad development app. Preserve the package ID, release signing key and saved setup. Android version code is 48.
- GitHub builds retain approved rooms and Relay Chat; store builds continue to omit them. Apple enrollment and public Apple distribution remain on hold.

Install over the current public app to preserve your settings, contacts, messages and Reticulum identity.

---

# neXt Family v0.6.33

- Send private MeshCore messages over flood unless a direct path was learned within the last five minutes. Retry one unconfirmed direct attempt over flood and accept a bounded late receipt, while rechecking the approved contact and companion.
- Apply the same fresh-route rule to private MeshCore location updates. Guardian location approval and sharing controls remain in force.
- Combine Android background connections and active location sharing into one silent status notification. Keep incoming calls and private-message alerts distinct, and preserve the status card when one calling service stops.
- Carry the shared messaging and location fixes into the iPhone/iPad development runtime. The iOS port remains in development, with Apple enrollment and public Apple distribution on hold.
- Preserve the public package ID and release signing key. Android version code is 47. GitHub builds retain approved rooms and Relay Chat; store builds continue to omit them.

Install over the current public app to keep your setup. A missed radio receipt can still cause a duplicate when another approved service retries the same message; delivery remains the priority.

---

# neXt Family v0.6.32

- Keep the Reticulum playback queue intact when the same approved call reports another connection notice. Match the bounded playback reserve to the codec frame length and re-prime when switching to a longer profile.
- Preserve the Android package ID and release signing key. The exact GitHub and Play builds passed in-place upgrade checks on the OnePlus 9, retaining guardian settings, contacts, messages, Reticulum identity, SIP credentials and boot controls. Android version code is 46.
- Verify day and night message entry on the phone. Keep existing radio profiles, individual TCP peers, location controls and attachments.
- Retain guardian-approved rooms and Relay Chat in GitHub builds; omit them from store builds.

Install the regular ARM64 APK over the current public app, or use its updater. Android 8.0 or later is required. Older preview-package installs retain the original v0.6.21 transfer through their existing updater. The iPhone/iPad port remains in development; this Android release does not provide an App Store build or claim verified suspended Apple push delivery.

---

# neXt Family v0.6.31

- Include the tested, signed private call-alert hint used when an approved Reticulum call starts. Guardian opt-in, recipient approval and provider configuration are required; call audio and message content are not included in the hint.
- Keep call-alert cancellation tied to the correct call and reject expired or unapproved incoming attempts.
- Improve the iOS development contact editor, keyboard handling and permission/setup flows. Both iPhone and iPad live setup, contact, messaging and reconnect journeys passed.
- Preserve the production Android app ID, signing key, guardian settings, contacts, messages and Reticulum identity. Android version code is 45.
- GitHub builds retain approved rooms and Relay Chat; store builds continue to omit them. The iOS port remains a development build, without Apple enrollment or a claim of verified suspended Apple push delivery.

---

# neXt Family v0.6.30

- Recover a Reticulum direct message left sending after its old link closes when a fresh active link is available. Preserve the signed packet, delivery budget and completed/cancelled state.
- Keep live location telemetry out of message retries. Guardian approval and sharing controls remain unchanged.
- Carry the shared recovery into the iOS development runtime. This is not an App Store release.
- Preserve the production app ID, signing key, contacts, messages, guardian settings and Reticulum identity. Android version code is 44.
- GitHub builds retain approved rooms and Relay Chat; store builds continue to omit them.

---

# neXt Family v0.6.29

- Connect enabled Reticulum TCP peers independently so an unavailable peer cannot hold up a working connection or consume the whole iOS background-check window.
- Remove retired LXMF links when replacing a connection, allowing messages to establish a fresh link after reconnecting.
- Preserve the existing app ID, guardian settings, contacts, messages and Reticulum identity. Install over your current production app.
- Use Android version code 43. GitHub builds retain approved rooms and Relay Chat; store builds continue to omit them.

The iOS port carries the shared connection repairs and remains in development; this is not an App Store release.

---

# neXt Family v0.6.28

- Correct Android SIP Opus audio using the native mono speech profile verified with live calls in both directions.
- Carry neXt’s verified Expat 2.10.0 Python XML-parser security backport into the Android runtime.
- Include the current security checks, pinned test dependencies, license and verified native binary notices.
- Include the tested system Bluetooth radio picker and Play-specific privacy configuration. GitHub builds retain approved rooms and Relay Chat; store builds omit them.
- Integrate tested shared iOS runtime improvements for messaging, Bluetooth radios, location, offline maps and calls. iOS remains a development port; this Android release does not require Apple enrollment.
- Use version code 42 for in-place upgrades from previous GitHub and Play installs, preserving guardian settings and identities.

---

# neXt Family v0.6.27

- RMAP 4343 is the preferred TCP peer, alongside RMAP 4242, WashMesh, and Chicagoland Mesh.
- View, enable, disable, edit, and add TCP peers individually in Guardian settings.
- Reconnect enabled peers after a network change.

---

# neXt Family v0.6.26

- See each saved Reticulum TCP peer, port, and live status in the configuration form.
- An optional additional peer stays alongside the default RMAP, WashMesh, and Chicago peers. Its port field starts blank.

---

# neXt Family v0.6.25

- Show each configured TCP peer once and keep offline peers visible.
- Changing between RMAP ports 4242 and 4343 keeps WashMesh and Chicago configured and preserves their live connections.

---

# neXt Family v0.6.24

- The default Reticulum TCP setup keeps connections to RMAP, WashMesh, and Chicago available in parallel.
- Existing RMAP profiles without a custom backup pick up the two additional peers automatically. Guardian settings shows each connection’s status and accepts a custom backup.

---

# neXt Family v0.6.23

- Keep MeshCore room posting available when the companion clock is far ahead or unreadable.
- Install over v0.6.22 to keep your existing setup.

---

# neXt Family v0.6.22

- Show **My contact QR** under **Guardian settings → Contacts**. Scan it on another device to review and approve the Family member's public contact details.
- Send local or flood MeshCore adverts from the companion settings.
- Review Android permissions during setup or under **Guardian settings → Security → Permission checkup**.
- Enable full-screen incoming call alerts to answer or decline approved SIP and Reticulum calls from the Android lock screen. Android's lock-screen notification settings also control when message alerts appear.
- The Android status bar follows Family’s day and night mode.
- The one-time guardian transfer remains available in v0.6.21.

---

# neXt Family v0.6.21

- Move your Family profile from the old Android package to the current one with guardian approval. The transfer preserves settings, approved contacts, messages, attachments, offline maps, and the Reticulum identity.
- Install the Transfer APK over v0.6.19 or earlier and install the regular v0.6.21 APK alongside it. Start the transfer in the old app under **Guardian settings → Security** before setting up the new app. See the [transfer instructions](INITIAL_SETUP.md#transfer-from-family-v0619-or-earlier).
- This is the one-time migration release. Current package users can install the regular APK as an in-place update.

---

# neXt Family v0.6.20

- The public Android package ID is now `org.meshchat.family`. Android installs it as a separate app alongside v0.6.19 and earlier. Complete guardian setup in the new app. Keep the previous app to retain access to its settings, contacts, messages, and Reticulum identity.
- Automatic connection recovery after a reboot or update defaults to off. Guardians can enable it under **Guardian settings → Security**.
- Future versions of the new package use the dedicated Family update feed.

---

# neXt Family v0.6.19

- Keep the Android message field visible above the docked keyboard and preserve the draft during live conversation updates.
- Send files and photos in approved Reticulum conversations. Select multiple attachments, preview photos, and save received attachments.
- Choose Low, Medium, High, or Original photo quality. Family previews incoming Reticulum photos inline.
- Guardian settings offer a 10 MB default direct receive limit, presets up to 1 GB, and a custom limit. Android sends up to 9.95 MB of attachments per direct message and asks for confirmation above 900 KB.

Use **Install now** in Family or install the ARM64 APK over the existing public version to retain your settings.

---

# neXt Family v0.6.18

- Restore the Reticulum microphone speech filters and automatic level control that the Android capture bridge previously bypassed.
- Correct LXST 0.5.4 amplitude gain targets and limits to use amplitude dB conversion.
- Route Android volume buttons to call volume during calls.
- Ignore delayed hang-up actions for ended calls while protecting a newer call.
- Add a speaker button to Reticulum calls. Answering from the Android call notification opens Family and handles microphone permission.

The speech-level changes pass quiet and loud signal regression checks. A live listening test on the two OnePlus 13 phones remains necessary.

# neXt Family v0.6.17

- Messaging, Reticulum calling, and SIP share one Android connection status card while idle. Incoming call controls and active location sharing keep their own notices.
- Repair the Android Codec2 extension required by Low Bandwidth and Ultra Low Bandwidth Reticulum calls.
- Automatically sign into approved MeshCore rooms with their saved passwords when the companion connects. Leaving a room screen keeps the session.

---

# neXt Family v0.6.16

- Day and Night mode respond during connection checks, use a larger button, and remember the selected appearance.
- Reticulum calls follow call-quality changes from neXt, including low-bandwidth Codec2 profiles.
- Reticulum messaging and voice announcements use the device name set in Guardian settings → Security.
- Tap a Family Map pin to see when that location was last updated.

Install this ARM64 APK over the previous public release to keep your settings and approved contacts. [Initial setup guide](https://github.com/HK1200/Meshchat-neXt-Family/blob/v0.6.16/docs/INITIAL_SETUP.md)

---

# neXt Family v0.6.15

- Reticulum TCP reconnects after a failed write and when Android switches networks.
- Reticulum calls match the negotiated microphone frame size and buffer incoming audio to reduce gaps.
- Guardian settings shows **Install now** when an update is available. Family resumes the Android install flow after the user enables install permission.

The ARM64 APK uses the same signing certificate as previous public Family releases for in-place upgrades. [Initial setup guide](https://github.com/HK1200/Meshchat-neXt-Family/blob/main/docs/INITIAL_SETUP.md)

---

# neXt Family v0.6.14

- Automatic texting retries over the other available approved service when Reticulum or MeshCore fails or the receipt window expires. One chat entry tracks the attempt. The receiving device may see two copies if the first receipt was lost. MeshCore accepts messages of up to 160 UTF-8 bytes.
- In an approved contact, attach a MeshCore key by scanning a companion QR code, choosing a QR image, or searching received MeshCore clients. Reticulum discovery includes unapproved messaging clients for guardian review and handles busier TCP peers.
- Set the Reticulum device name under **Guardian settings → Security**. Family announces its available Reticulum text and voice endpoints on startup, on reconnect, and hourly.
- New RNode profiles have editable starting values, and the frequency field accepts MHz, kHz, or Hz. New SIP accounts prefill the editable Hams Over IP server and port. A numeric SIP extension in a contact uses your configured SIP provider.
- Guardian settings can show the password while entering it and share the installed APK. The QR scanner keeps directions and results near the camera preview.

Download the ARM64 APK for Android 8.0 or later. Public v0.6.12 installations can upgrade in place with the production-signed APK. [Initial setup guide](https://github.com/HK1200/Meshchat-neXt-Family/blob/main/docs/INITIAL_SETUP.md)

---

# neXt Family v0.6.12

The first production-signed Android release of neXt Family.

- Guardian-approved contacts and rooms, with a password-protected setup area.
- Reticulum text, calls and Relay Chat, MeshCore private text and room servers, and SIP calls. Enable the services you use.
- Contact QR import, discovery, profile pictures, and automatic or manual connection selection.
- Android message and call notifications, day and night mode, radio battery indicators, and offline maps with approved location sharing.
- Updates offered on the home screen through this project’s GitHub Releases.

Download the ARM64 APK for Android 8.0 or later. Start with the setup guide to enable a service and approve a first contact. [Initial setup guide](https://github.com/HK1200/Meshchat-neXt-Family/blob/main/docs/INITIAL_SETUP.md)
