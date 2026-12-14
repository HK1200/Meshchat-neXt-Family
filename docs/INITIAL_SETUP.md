# Initial setup for neXt Family

## 1. Install on the family member’s device

1. On an ARM64 Android 8.0 or later device, open the Family GitHub Releases page and download the latest Family APK.
2. Open the download. If Android asks, allow installation from the browser or Files app you used, then confirm the install. You can turn that allowance off again afterward.
3. Open **neXt Family**. On the welcome screen, enter and confirm a guardian password that the family member does not know. Keep it somewhere safe. A fresh install has no preset guardian password.
4. If you want to try Reticulum over the internet, select **Enable Reticulum internet peers**. Otherwise leave it unchecked. Choose **Create guardian access**.
5. Allow notifications when prompted if you want incoming message alerts and call controls. Grant microphone access when you make or answer your first call. Android may request additional permissions for Bluetooth, camera scanning, or location when you use those features.

[Current Family Android release](https://github.com/HK1200/Meshchat-neXt-Family/releases/latest)

## Transfer from Family v0.6.19 or earlier

1. Keep the old app installed. Install the **Transfer APK** from the v0.6.21 release over that app. It appears as **neXt Family (Transfer)**. The old app's updater can also install this APK.
2. Install the regular **Family v0.6.21 Android APK** from the same release and leave its welcome screen at first setup. Transfer requires a fresh destination and refuses to overwrite a configured profile. If a newer regular Family version is already installed but has never been set up, remove only that empty new install before installing regular v0.6.21; Android does not allow downgrading it in place. Keep the old/Transfer app installed. Do not remove a configured new app or attempt to merge its data with the old profile.
3. In **neXt Family (Transfer)**, unlock **Guardian settings**, open **Security**, and tap **Transfer Family profile**. Review the prompt in the new app and tap **Transfer**.
4. Verify your settings, contacts, messages, and Reticulum identity in the new app. Re-enter your SIP account password if you use SIP and grant Android permissions as needed. If desired, restart location sharing from the new app.
5. The old app closes after a successful transfer and retains its data. You can uninstall it once you've verified the new app. This transfer is available in v0.6.21 only.
6. After verifying the transferred profile, update the regular Family app to the current release using its updater. Later versions preserve the transferred profile but do not include the one-time transfer controls.

## 2. Enable the connections you want

Tap the key icon on the home screen, enter the guardian password, and open **Connections**. You can start with a single service and add the others later.

| Connection | How to set it up |
| --- | --- |
| Reticulum over the internet | Open the TCP peers section in Guardian settings. RMAP `4343`, RMAP backup `4242`, WashMesh `7242`, and Chicagoland Mesh `4242` each have their own status and settings. Select a peer to edit its host, port, or enabled state, or select **Add TCP peer** to enter another server. |
| Reticulum over LoRa | Configure an **RNode radio**. Choose its supported Bluetooth, USB serial, or Wi-Fi connection and select or enter the device address. Match the frequency, bandwidth, spreading factor, and coding rate to your local network. Set the transmit power to the value appropriate for your hardware and location. New profiles start at 914.875 MHz, 125 kHz, SF8, CR 4/7 and 17 dBm. Edit the values to match your network before enabling and saving. TCP and an RNode can both be enabled. |
| MeshCore | Use a separate radio running MeshCore companion firmware. For Bluetooth, grant **Allow Bluetooth access**, tap **Find Bluetooth companions**, and select the radio. For USB serial, attach it with a data-capable adapter and grant Android’s USB permission. Enable MeshCore and **Receive messages on this device**, then choose **Save and connect**. |
| Reticulum calls | Open **Configure Reticulum calls** and enable calling. The contact must have an approved LXST address and a Reticulum path with enough capacity for voice. |
| SIP calls | Choose **Configure SIP account**. The editable Hams Over IP preset is `premium.hamsoverip.com` on port `5160`. Family uses SIP over UDP. Enter your own extension and password, save, and wait for the account to register. |

A MeshCore companion should be used by one phone app at a time. If Family cannot connect, disconnect the radio in the other app first. For LoRa, use the parameters supplied by the network you intend to join.

## 3. Approve people

To announce a connected MeshCore companion, open **Guardian settings → Connections → MeshCore companion**. Choose **Send local advert** for nearby radios or **Send flood advert** to allow repeaters to forward it.

To add someone who uses Family, ask them to unlock **Guardian settings → Contacts** and open **My contact QR**. On your device, choose **Add contact by QR**, scan their screen, then review and save the contact. The QR shares the device name and public contact addresses. You can edit the name before approving it.


1. Open **Guardian settings → Contacts** and choose **Add contact**. Enter a display name and optionally add a profile picture.
2. Add only the addresses you want this family member to use. A contact may have one address or several.

   | Address | What to enter |
   | --- | --- |
   | Reticulum text | The person’s 32-character hexadecimal **LXMF destination**. |
   | Reticulum voice | The person’s 32-character hexadecimal **LXST address**. Family can offer to derive it when the approved Reticulum identity is known. |
   | MeshCore | Scan the person’s MeshCore companion QR, search received announces by name or key, or enter their full 64-character public key. Both import options are available when editing an existing contact. |
   | SIP | The other person’s numeric extension on your configured SIP server, or their full SIP URI for another server, such as `sip:101@provider.example:5060`. Your own account belongs under **Connections**. |

3. Save with **Save approved contact**. You can import contact details from a QR code, or enable the announce stream and search under **Contact discovery**. Verify the address with the person before approving it. The contact discovery list is for clients. Room servers are approved separately.
4. Choose **Lock and return**. Tap **Text** or **Call** on the person’s card. **Automatic** chooses a compatible route. If a text fails or delivery is unconfirmed after the service’s retry window, Family tries the other available approved service. The MeshCore route supports up to 160 UTF-8 bytes, and a missing receipt can lead to a duplicate on the recipient’s device. Use the connection picker to keep a send on a specific service.
5. Send one short message and have the person reply. For calls between two Family test builds, choose **Reticulum** on each device and make a short call in both directions. Verify the incoming **Answer** and **Decline** controls.

**SIP in the current development build** supports outgoing calls to approved destinations. Registration confirms your connection to the provider. It does not verify who placed an incoming call. Family declines incoming SIP calls even when the displayed address matches an approved contact. To test outgoing SIP, call an approved extension that can receive SIP calls. If you remove that approval during the call, Family ends it.

MeshCore supports private text in Family. Use Reticulum for two-way Family calling.

## 4. Approve rooms (GitHub edition)

Open **Guardian settings → Rooms**. Add a MeshCore room server or a Reticulum Relay Chat hub and channel. Choose a supported QR import, the corresponding discovery list, or enter the address manually. Add the room’s password or access information if it requires one. Save the approval, then open the room from the Family home screen.

A room is shared with its participants. A saved participant label helps Family users identify an author in the room. It does not add that author to approved contacts or allow private calls or texts to them.

## 5. Set up the map and location sharing

1. Open **Family Map**. On first use choose the download button, grant location permission if you want Family to find your region, and download the supported map. The map can be used offline after it is installed.
2. If Family cannot find a supported regional download, use **Guardian settings → Maps → Offline map files** to import a raster MBTiles map. Guardians can add or remove their own maps.
3. In **Maps**, choose whether this device can receive approved locations or share its own. Review the contact permissions and decide whether timed sharing may be used. Only a guardian can choose **Until a guardian stops it**.
4. Open the map to see reported contact positions and when each position last updated. A contact needs a compatible client, permission to share, and an available connection to send updates.

Location sharing is optional. Grant device location access only if you intend to use GPS or share a location. If a timed session is active, use the stop control when it is no longer needed.

## 6. Check day-to-day operation

- Use **Day mode** or **Night mode** on the home screen without opening guardian settings.
- Check the RNode or MeshCore battery indicators when the corresponding radio is connected.
- If a service cannot reach a person, verify the contact address, selected route, and radio or account status under **Connections**.
- If notifications are missing, check the app’s notification permissions in Android settings. If calls can’t use audio, check microphone permission.
- On Google Play installs, use Google Play to update. On GitHub installs, use the home screen’s **Install now** button when an update is offered. Guardians can also use **Security → Family updates → Check for updates**. Updates come from this repository.

### Start connections after a restart

Open **Guardian settings → Security** and enable **Restore connections after a reboot or app update** if Family should reconnect automatically. This setting starts off. With it off, open Family after a reboot or update to reconnect.

## Optional call alerts for an approved iOS contact

If an approved contact uses a compatible push-enabled iPhone or iPad app, their
guardian can share an HTTPS call-alert provider and audience. In Guardian
settings, edit that saved Reticulum messaging/voice contact and open **This
contact’s incoming call alerts**. Save those two public values. Its identity key
comes from the verified saved contact, so no long key needs typing. No Apple
token, enrollment code or account password belongs in this form.

Saving the route sends nothing. Calling queues a signed wake hint while the
ordinary Reticulum call finds its path. Provider outages do not block ordinary
calls. Remove the route to stop future hints. Removing the contact also clears
its route; adding it again does not restore that consent automatically.
