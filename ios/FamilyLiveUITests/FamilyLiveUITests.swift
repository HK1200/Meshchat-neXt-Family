import CoreImage
import XCTest

final class FamilyLiveUITests: XCTestCase {
    private var activeJourneyApp: XCUIApplication?

    override func tearDownWithError() throws {
        // XCTest aborts an assertion with an Objective-C exception, so a Swift
        // defer alone does not reliably close the app after a failed journey.
        // Clean up only this test's application before starting another profile.
        if let app = activeJourneyApp, app.state != .notRunning { app.terminate() }
        activeJourneyApp = nil
        try super.tearDownWithError()
    }
    private struct Peer: Decodable {
        let host: String
        let port: Int
        let address: String
        let message: String
        let reconnectMessage: String?
        let captureMessage: String?
        let captureReply: String?
        let historyMessage: String?
        let historyReply: String?
    }

    private enum Journey: Equatable { case messages, contactCard, contactDiscovery, callRoute, voiceAndMaps, listing }

    func testGuardianApprovedMessageRoundTrip() throws {
        try exerciseGuardianJourney(.messages)
    }

    func testGuardianOwnContactCardMatchesCurrentIdentity() throws {
        try exerciseGuardianJourney(.contactCard)
    }

    func testGuardianContactDiscoveryKeepsUnsavedEdits() throws {
        try exerciseGuardianJourney(.contactDiscovery)
    }

    #if FAMILY_STORE_SCREENSHOTS
    func testStoreListingScreenshots() throws {
        try exerciseGuardianJourney(.listing)
    }
    #endif

    #if !FAMILY_STORE_SCREENSHOTS
    func testGuardianVerifiedRecipientCallRoute() throws {
        try exerciseGuardianJourney(.callRoute)
    }

    func testGuardianVoiceAndOfflineMapControls() throws {
        try exerciseGuardianJourney(.voiceAndMaps)
    }
    #endif

    private func enableMessageNotifications(in app: XCUIApplication) {
        let enableNotifications = app.buttons["Enable message notifications"]
        if enableNotifications.exists {
            enableNotifications.tap()
            let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
            let allow = springboard.alerts.buttons["Allow"]
            if allow.waitForExistence(timeout: 10) { allow.tap() }
            let dismissed = XCTNSPredicateExpectation(
                predicate: NSPredicate(format: "exists == false"), object: enableNotifications
            )
            let result = XCTWaiter.wait(for: [dismissed], timeout: 10)
            if result != .completed {
                for (name, application) in [("Family notification permission", app), ("iOS notification prompt", springboard)] {
                    let attachment = XCTAttachment(screenshot: application.screenshot())
                    attachment.name = name; attachment.lifetime = .keepAlways; add(attachment)
                }
            }
            XCTAssertEqual(result, .completed,
                "Family must confirm notification permission. App: \(app.debugDescription) System: \(springboard.debugDescription)")
        }
    }

    #if !FAMILY_STORE_SCREENSHOTS
    private func verifyIndependentAttachmentActions(in app: XCUIApplication) {
        let form = app.collectionViews["private-conversation-form"]
        let file = app.buttons["Open next-test.txt"]
        reveal(file, in: form, app: app)
        XCTAssertTrue(file.waitForExistence(timeout: 15) && file.isHittable, app.debugDescription)
        file.tap()
        let shareFile = app.buttons["Share next-test.txt"]
        XCTAssertTrue(shareFile.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertFalse(file.exists)
        // Preparing one attachment must not prepare another button in the
        // same message row or open a photo the user did not select.
        let photo = app.buttons["Open photo.png"]
        reveal(photo, in: form, app: app)
        XCTAssertTrue(photo.exists && photo.isHittable, app.debugDescription)
        XCTAssertFalse(app.buttons["Share photo.png"].exists)
        let previews = app.images.matching(NSPredicate(format: "identifier BEGINSWITH %@", "family-attachment-preview-"))
        XCTAssertEqual(previews.count, 0)
        photo.tap()
        let sharePhoto = app.buttons["Share photo.png"]
        reveal(sharePhoto, in: form, app: app)
        XCTAssertTrue(sharePhoto.waitForExistence(timeout: 15) && sharePhoto.isHittable, app.debugDescription)
        XCTAssertFalse(photo.exists)
        XCTAssertEqual(previews.count, 1)
        let proof = XCTAttachment(screenshot: app.screenshot())
        proof.name = "Family independent signed attachment actions"
        proof.lifetime = .keepAlways
        add(proof)
    }
    #endif

    private func exerciseGuardianJourney(_ journey: Journey) throws {
        // Independent profiles keep QR/discovery editing separate from signed
        // delivery/reconnect checks. Every journey retains its ten-minute bound
        // and does not rely on XCTest method order or a previous profile.
        // Retained Intel runs hit the whole-journey cap during messaging
        // setup and the route's final identity checks. Keep every operation
        // deadline and assertion; use XCTest's existing 900s maximum only for
        // those two longer end-to-end journeys.
        executionTimeAllowance = (journey == .callRoute || journey == .messages) ? 900 : 600
        continueAfterFailure = false
        let file = try XCTUnwrap(Bundle(for: Self.self).url(forResource: "test-peer", withExtension: "json"))
        let peer = try JSONDecoder().decode(Peer.self, from: Data(contentsOf: file))
        let app = XCUIApplication()
        activeJourneyApp = app
        app.launchArguments = ["--isolated-family-test"]
        let profileID = UUID().uuidString
        app.launchEnvironment["FAMILY_TEST_PROFILE"] = profileID
        XCTContext.runActivity(named: "Isolated Family profile: \(profileID)") { _ in }
        app.launchEnvironment["FAMILY_TEST_HOST"] = peer.host
        app.launchEnvironment["FAMILY_TEST_PORT"] = String(peer.port)
        let localTest = peer.host == "127.0.0.1"
        if localTest && (journey == .messages || journey == .listing) {
            // The listing case has its own fresh profile and no diagnostic
            // labels. The original messaging case keeps every background,
            // notification and reconnect assertion within its own deadline.
            let diagnostic = journey == .messages ? "1" : "0"
            app.launchEnvironment["FAMILY_TEST_NOTIFICATIONS"] = diagnostic
            app.launchEnvironment["FAMILY_TEST_RECONNECT"] = diagnostic
        }
        app.launch()
        defer { app.terminate() }

        let appearance = app.buttons["appearance-toggle"]
        XCTAssertTrue(appearance.waitForExistence(timeout: 20))
        // The retained cold Intel recording is still on Starting Family at
        // 110 seconds; setup appears in its later failure snapshot. Wait for
        // actual setup once, without relaunching or changing operation bounds.
        XCTAssertTrue(app.buttons["setup-password-visibility"].waitForExistence(timeout: 180), app.debugDescription)
        let previousAppearance = appearance.label
        appearance.tap()
        let changedAppearance = previousAppearance == "Day mode" ? "Night mode" : "Day mode"
        XCTAssertTrue(app.buttons[changedAppearance].waitForExistence(timeout: 5))

        let password = "simulator guardian test"
        fill(app.secureTextFields["setup-password"], password, in: app)
        fill(app.secureTextFields["setup-confirmation"], password, in: app)
        app.buttons["setup-password-visibility"].tap()
        XCTAssertEqual(app.textFields["setup-password"].value as? String, password)
        XCTAssertEqual(app.textFields["setup-confirmation"].value as? String, password)
        app.buttons["setup-password-visibility"].tap()
        XCTAssertTrue(app.secureTextFields["setup-password"].exists)
        XCTAssertTrue(app.secureTextFields["setup-confirmation"].exists)
        if localTest {
            let internet = app.switches["setup-internet-peers"]
            XCTAssertTrue(internet.waitForExistence(timeout: 10))
            for _ in 0..<3 where !internet.isHittable { app.swipeUp() }
            if internet.value as? String == "1" { internet.tap() }
            XCTAssertEqual(internet.value as? String, "0", "Local messaging tests must not enable public peers")
        }
        app.buttons["Create guardian access"].tap()

        let guardian = app.buttons["guardian-settings"]
        XCTAssertTrue(guardian.waitForExistence(timeout: 20))
        guardian.tap()
        unlockGuardian(password, in: app)
        // The home form remains behind the Guardian sheet. Address the
        // visible settings form before scrolling; firstMatch can scroll home.
        let peerForm = app.collectionViews["guardian-settings-form"]
        XCTAssertTrue(peerForm.waitForExistence(timeout: 10), app.debugDescription)
        let savePeer = peerForm.buttons["Save peer"]
        let enablePeer = peerForm.buttons["peer-enabled"]
        reveal(savePeer, in: peerForm, app: app)
        XCTAssertTrue(savePeer.waitForExistence(timeout: 10), app.debugDescription)
        XCTAssertTrue(enablePeer.exists)
        if enablePeer.label == "Enable Reticulum TCP peer" { enablePeer.tap() }
        XCTAssertEqual(enablePeer.label, "Disable Reticulum TCP peer")
        savePeer.tap()
        let connected = peerForm.staticTexts["guardian-peer-connected"]
        // Saving can leave this status above the visible, virtualized rows.
        // Reveal it first; the home status in the failed iPad recording was
        // already connected while this form row was absent from its snapshot.
        reveal(connected, in: peerForm, up: false, app: app)
        XCTAssertTrue(connected.waitForExistence(timeout: 25), app.debugDescription)
        #if FAMILY_STORE_SCREENSHOTS
        let deviceName = "Our Family"
        #else
        let deviceName = "Family simulator device"
        #endif
        let nameField = peerForm.textFields["device-name"]
        // XCTest may call a field hittable while it is behind the sheet's
        // navigation bar. Require the actual unobscured form area before taps.
        reveal(nameField, in: peerForm, up: false, app: app)
        nameField.tap()
        if !app.keyboards.firstMatch.waitForExistence(timeout: 3) { nameField.tap() }
        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 5), app.debugDescription)
        // Clear the existing advertised name using the native text field's value.
        if let value = nameField.value as? String {
            app.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: value.count))
        }
        app.typeText(deviceName)
        let enteredName = XCTNSPredicateExpectation(
            predicate: NSPredicate(format: "value == %@", deviceName), object: nameField
        )
        XCTAssertEqual(XCTWaiter.wait(for: [enteredName], timeout: 10), .completed, app.debugDescription)
        XCTAssertEqual(nameField.value as? String, deviceName)
        app.buttons["Save device name"].tap()
        XCTAssertTrue(app.staticTexts["Device name saved"].waitForExistence(timeout: 10))
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10))
        if journey == .contactCard {
            // Exercise the displayed guardian card, rather than substituting
            // an API response or a pre-rendered test image for the real QR.
            let ownCard = peerForm.buttons["My contact QR"]
            reveal(ownCard, in: peerForm, up: false, app: app)
            ownCard.tap()
            XCTAssertTrue(app.navigationBars["My contact QR"].waitForExistence(timeout: 15))
            let image = app.images["family-own-contact-qr"]
            XCTAssertTrue(image.waitForExistence(timeout: 30), app.debugDescription)
            XCTAssertTrue(image.isHittable)
            let address = app.staticTexts["family-own-lxmf-address"]
            XCTAssertTrue(address.waitForExistence(timeout: 10))
            XCTAssertEqual(address.label.count, 32)
            let screenshot = try XCTUnwrap(CIImage(data: image.screenshot().pngRepresentation))
            let detector = try XCTUnwrap(CIDetector(ofType: CIDetectorTypeQRCode, context: nil,
                options: [CIDetectorAccuracy: CIDetectorAccuracyHigh]))
            let decoded = detector.features(in: screenshot).compactMap { ($0 as? CIQRCodeFeature)?.messageString }
            XCTAssertEqual(decoded.count, 1)
            let text = try XCTUnwrap(decoded.first)
            let card = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(text.utf8)) as? [String: Any])
            XCTAssertEqual(card["format"] as? String, "next-family-contact")
            XCTAssertEqual(card["name"] as? String, deviceName)
            XCTAssertEqual((card["addresses"] as? [String: String])?["lxmf"], address.label)
            XCTAssertEqual((card["identityPublicKey"] as? String)?.count, 128)
            XCTAssertNil(card["identityPrivateKey"])
            XCTAssertNil(card["password"])
            XCTAssertTrue(app.buttons["Share contact code"].exists)
            app.navigationBars["My contact QR"].buttons.element(boundBy: 0).tap()
            XCTAssertTrue(peerForm.waitForExistence(timeout: 10))
            app.buttons["Done"].tap()
            XCTAssertTrue(guardian.waitForExistence(timeout: 15), app.debugDescription)
            return
        }
        let addContact = peerForm.buttons["Add approved contact"]
        // A row can be reported hittable while it is behind the sheet's
        // navigation bar. Use the same unobscured viewport check as other rows.
        reveal(addContact, in: peerForm, up: false, app: app)
        XCTAssertTrue(addContact.waitForExistence(timeout: 10))
        tapSettledNativeButton(addContact, in: peerForm, app: app)
        let approvalForm = app.collectionViews["contact-approval-form"]
        XCTAssertTrue(approvalForm.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertTrue(app.navigationBars["Approve contact"].waitForExistence(timeout: 10), app.debugDescription)
        #if FAMILY_STORE_SCREENSHOTS
        let contactName = "Mom"
        #else
        let contactName = localTest || journey == .contactDiscovery ? "Simulator echo peer" : "Echo peer"
        #endif
        if journey == .contactDiscovery {
            let discovery = approvalForm.buttons["Find messaging client"]
            reveal(discovery, in: approvalForm, app: app)
            XCTAssertTrue(discovery.waitForExistence(timeout: 10))
            XCTAssertTrue(discovery.isHittable, app.debugDescription)
            tapSettledNativeButton(discovery, in: approvalForm, app: app)
            let query = app.textFields["Name or LXMF address"]
            fill(query, peer.address, in: app)
            XCTAssertEqual(query.value as? String, peer.address)
            // Do not search the lazy results while the keyboard hides them.
            // Use the actual keyboard's submit action, not a coordinate tap.
            if app.keyboards.firstMatch.exists {
                let done = app.buttons["finish-contact-entry"]
                if done.exists && done.isHittable { done.tap() }
                else { query.typeText("\n") }
                XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10), app.debugDescription)
            }
            let result = app.buttons["discovered-client-\(peer.address)"]
            if !result.waitForExistence(timeout: 2) {
                let lookup = app.buttons["Look up address"]
                if lookup.exists && lookup.isEnabled { lookup.tap() }
            }
            XCTAssertTrue(result.waitForExistence(timeout: 35), app.debugDescription)
            reveal(result, in: app.collectionViews.firstMatch, app: app)
            result.tap()
            XCTAssertEqual(app.textFields["contact-address"].value as? String, peer.address)
        } else {
            reveal(app.textFields["contact-name"], in: approvalForm, up: false, app: app)
            fill(app.textFields["contact-name"], contactName, in: app)
            finishTyping("finish-contact-entry", in: app)
            XCTAssertEqual(app.textFields["contact-name"].value as? String, contactName)
            let addressField = app.textFields["contact-address"]
            // Finish the previous field first: an existing keyboard does not
            // prove the next, potentially virtualized row has keyboard focus.
            reveal(addressField, in: approvalForm, app: app)
            fill(addressField, peer.address, in: app)
        }
        finishTyping("finish-contact-entry", in: app)
        XCTAssertEqual(app.textFields["contact-address"].value as? String, peer.address)
        let saveContact = app.buttons["Save approved contact"]
        reveal(saveContact, in: app.collectionViews["contact-approval-form"], app: app)
        XCTAssertTrue(saveContact.isEnabled)
        saveContact.tap()
        XCTAssertTrue(app.buttons["Contact saved"].waitForExistence(timeout: 10))
        app.buttons["Back to settings"].tap()
        if journey == .contactDiscovery {
            let guardianForm = app.collectionViews["guardian-settings-form"]
            let edit = guardianForm.buttons[contactName]
            for _ in 0..<4 where !edit.isHittable { guardianForm.swipeDown() }
            XCTAssertTrue(edit.waitForExistence(timeout: 10))
            edit.tap()
            let editedName = app.textFields["edit-contact-name"]
            XCTAssertTrue(editedName.waitForExistence(timeout: 10))
            XCTAssertEqual(editedName.value as? String, contactName)
            let eraseName = String(repeating: XCUIKeyboardKey.delete.rawValue, count: contactName.count)
            fill(editedName, eraseName + "Unsaved guardian name", in: app)
            app.buttons["finish-contact-editor-entry"].tap()
            let meshDiscovery = app.buttons["Find MeshCore contact"]
            for _ in 0..<3 where !meshDiscovery.isHittable { app.swipeUp() }
            XCTAssertTrue(meshDiscovery.isHittable)
            meshDiscovery.tap()
            XCTAssertTrue(app.navigationBars["Find MeshCore contact"].waitForExistence(timeout: 10))
            app.navigationBars["Find MeshCore contact"].buttons.element(boundBy: 0).tap()
            for _ in 0..<3 where !editedName.isHittable { app.swipeDown() }
            XCTAssertEqual(editedName.value as? String, "Unsaved guardian name",
                           "Returning from discovery must not erase unsaved contact edits")
            app.navigationBars["Edit contact"].buttons.element(boundBy: 0).tap()
        }
        app.buttons["Done"].tap()

        XCTAssertTrue(app.staticTexts["Reticulum TCP connected"].waitForExistence(timeout: 25))
        #if FAMILY_STORE_SCREENSHOTS
        XCTAssertFalse(app.staticTexts["relay-chat-ready"].exists)
        #else
        XCTAssertTrue(app.staticTexts["relay-chat-ready"].waitForExistence(timeout: 15))
        #endif
        if localTest && journey == .messages { enableMessageNotifications(in: app) }
        let contact = app.buttons[contactName]
        XCTAssertTrue(contact.waitForExistence(timeout: 10))
        if journey == .contactDiscovery { return }
        #if FAMILY_STORE_SCREENSHOTS
        if journey == .listing { captureListingScreen(app, named: "01-approved-contacts") }
        #endif
        if journey != .voiceAndMaps {
            contact.tap()
            #if FAMILY_STORE_SCREENSHOTS
            if journey == .listing {
                let captureMessage = try XCTUnwrap(peer.captureMessage)
                let captureReply = try XCTUnwrap(peer.captureReply)
                fill(app.textFields["message-draft"], captureMessage, in: app)
                finishTyping("finish-message-entry", in: app)
                let captureSend = app.buttons["message-send"]
                requireMessageComposerVisible(in: app)
                XCTAssertTrue(captureSend.isEnabled)
                captureSend.tap()
                XCTAssertTrue(app.staticTexts[captureReply].waitForExistence(timeout: 90))
                XCTAssertTrue(app.staticTexts["Delivered"].waitForExistence(timeout: 15))
                XCTAssertFalse(app.keyboards.firstMatch.exists)
                XCTAssertFalse(app.staticTexts["Message notification delivered"].exists)
                XCTAssertFalse(app.staticTexts["Native inbox signal received"].exists)
                captureListingScreen(app, named: "02-approved-conversation")
                return
            }
            #endif
            fill(app.textFields["message-draft"], peer.message, in: app)
            requireMessageComposerVisible(in: app, keyboardVisible: true)
            finishTyping("finish-message-entry", in: app)
            XCTAssertEqual(app.textFields["message-draft"].value as? String, peer.message)
            let send = app.buttons["message-send"]
            requireMessageComposerVisible(in: app)
            XCTAssertTrue(send.isEnabled)
            send.tap()
            if localTest {
                XCUIDevice.shared.press(.home)
                let backgrounded = XCTNSPredicateExpectation(
                    predicate: NSPredicate { _, _ in
                        app.state == .runningBackground || app.state == .runningBackgroundSuspended
                    },
                    object: nil
                )
                // The retained iPad recording reaches SpringBoard after the
                // old ten-second state-query limit. Still require the app to
                // remain running in the background; a crash never satisfies it.
                XCTAssertEqual(XCTWaiter.wait(for: [backgrounded], timeout: 30), .completed,
                               "Family must remain running in the background; state: \(app.state.rawValue)")
                app.activate()
            }
            if app.keyboards.firstMatch.exists {
                let finish = app.buttons["finish-message-entry"]
                XCTAssertTrue(finish.waitForExistence(timeout: 10))
                finish.tap()
                XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10))
            }
            let conversation = app.collectionViews["private-conversation-form"]
            XCTAssertTrue(conversation.waitForExistence(timeout: 10))
            let delivery = app.staticTexts["Delivered"]
            let receiptDeadline = Date().addingTimeInterval(90)
            var receiptSwipes = 0
            while !delivery.exists && Date() < receiptDeadline {
                if delivery.waitForExistence(timeout: 1) { break }
                if receiptSwipes % 8 < 4 { conversation.swipeDown() }
                else { conversation.swipeUp() }
                receiptSwipes += 1
            }
            XCTAssertTrue(
                delivery.exists,
                "Delivery receipt missing. Conversation labels: \(app.staticTexts.allElementsBoundByIndex.map(\.label))"
            )
            XCTAssertTrue(app.staticTexts["Echo: " + peer.message].waitForExistence(timeout: 90))
            if localTest && journey == .messages {
                #if !FAMILY_STORE_SCREENSHOTS
                verifyIndependentAttachmentActions(in: app)
                #endif
                // The Store capture exchange adds rows to this lazy Form.
                // Require each actual diagnostic after bringing its row into
                // view; an off-screen row is not an absent native callback.
                for (label, timeout) in [("Message notification delivered", 15.0),
                                         ("Native inbox signal received", 15.0),
                                         ("Reticulum TCP reconnected", 30.0)] {
                    let signal = app.staticTexts[label]
                    reveal(signal, in: conversation, app: app)
                    XCTAssertTrue(signal.waitForExistence(timeout: timeout), app.debugDescription)
                }
                let reconnectMessage = try XCTUnwrap(peer.reconnectMessage)
                fill(app.textFields["message-draft"], reconnectMessage, in: app)
                finishTyping("finish-message-entry", in: app)
                XCTAssertEqual(app.textFields["message-draft"].value as? String, reconnectMessage)
                let send = app.buttons["message-send"]
                requireMessageComposerVisible(in: app)
                XCTAssertTrue(send.isEnabled)
                send.tap()
                // The newly inserted reply is above a focused composer in a lazy
                // Form. Dismiss editing and reveal it; require the exact signed
                // echo, rather than treating a hidden row as missing delivery.
                let finish = app.buttons["finish-message-entry"]
                if app.keyboards.firstMatch.exists {
                    XCTAssertTrue(finish.waitForExistence(timeout: 10))
                    finish.tap()
                }
                let echo = app.staticTexts["Echo: " + reconnectMessage]
                let conversation = app.collectionViews["private-conversation-form"]
                XCTAssertTrue(conversation.waitForExistence(timeout: 10))
                let deadline = Date().addingTimeInterval(90)
                var swipes = 0
                while !echo.exists && Date() < deadline {
                    if echo.waitForExistence(timeout: 1) { break }
                    if swipes % 12 < 6 { conversation.swipeDown() }
                    else { conversation.swipeUp() }
                    swipes += 1
                }
                XCTAssertTrue(echo.exists, app.debugDescription)
                // Receive a genuinely signed, screen-filling history entry.
                // The footer must still work with the keyboard present and
                // without scrolling that conversation to find Send.
                let historyRequest = try XCTUnwrap(peer.historyMessage)
                let historyReply = try XCTUnwrap(peer.historyReply)
                fill(app.textFields["message-draft"], historyRequest, in: app)
                requireMessageComposerVisible(in: app, keyboardVisible: true)
                XCTAssertTrue(send.isEnabled)
                send.tap()
                finishTyping("finish-message-entry", in: app)
                // XCTest bounds identifier strings in this runner. Match
                // a unique short prefix, then compare the entire signed text;
                // do not shorten the actual screen-filling history regression.
                let longHistory = app.staticTexts.matching(NSPredicate(
                    format: "label BEGINSWITH %@", "Private history row 01: "
                )).firstMatch
                XCTAssertTrue(longHistory.waitForExistence(timeout: 90),
                              "The real private peer must deliver the complete long signed history entry")
                XCTAssertEqual(longHistory.label, historyReply, "Every signed history line must be retained")
                let draft = "Draft remains visible above the keyboard"
                fill(app.textFields["message-draft"], draft, in: app)
                requireMessageComposerVisible(in: app, keyboardVisible: true)
                XCTAssertEqual(app.textFields["message-draft"].value as? String, draft)
                finishTyping("finish-message-entry", in: app)
            }
        }
        app.terminate()
        XCTAssertEqual(app.launchEnvironment["FAMILY_TEST_PROFILE"], profileID)
        app.launch()
        XCTAssertTrue(app.buttons[contactName].waitForExistence(timeout: 30), app.debugDescription)
        XCTAssertTrue(app.navigationBars[deviceName].exists)
        XCTAssertTrue(app.buttons[changedAppearance].exists)
        XCTAssertTrue(guardian.waitForExistence(timeout: 10))
        if !guardian.isHittable { app.swipeUp() }
        guardian.tap()
        let locked = app.secureTextFields["unlock-password"]
        if !locked.waitForExistence(timeout: 5), guardian.isHittable { guardian.tap() }
        XCTAssertTrue(locked.waitForExistence(timeout: 10), app.debugDescription)
        if localTest && journey != .messages {
            unlockGuardian(password, in: app)
            if journey == .callRoute {
                verifyRecipientCallRoute(app, contactName: contactName, address: peer.address)
            } else {
                let voice = app.buttons["Enable Reticulum calling"]
                let callingForm = app.collectionViews["guardian-settings-form"]
                // The iPad recording shows four full-app swipes overshooting
                // calling and reaching the mailbox footer. Search inside this
                // form, starting back toward its top, as the contact tests do.
                reveal(voice, in: callingForm, up: false, app: app)
                XCTAssertTrue(voice.waitForExistence(timeout: 10), app.debugDescription)
                tapSettledNativeButton(voice, in: callingForm, app: app)
                let ready = app.staticTexts["reticulum-voice-ready"]
                // SwiftUI virtualizes off-screen rows. Search in both directions using
                // short drags; two full drags can scroll past the ready row on iPhone.
                for delta in Array(repeating: -0.12, count: 4) + Array(repeating: 0.12, count: 8) {
                    if ready.waitForExistence(timeout: 1) { break }
                    let start = callingForm.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.65))
                    let end = callingForm.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.65 + delta))
                    start.press(forDuration: 0.05, thenDragTo: end)
                }
                XCTAssertTrue(ready.waitForExistence(timeout: 35), app.debugDescription)
                let disableVoice = app.buttons["Disable Reticulum calling"]
                for _ in 0..<4 where !disableVoice.isHittable {
                    let start = callingForm.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.30))
                    let end = callingForm.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.70))
                    start.press(forDuration: 0.05, thenDragTo: end)
                }
                XCTAssertTrue(disableVoice.waitForExistence(timeout: 10) && disableVoice.isHittable, app.debugDescription)
                disableVoice.tap()
                XCTAssertTrue(voice.waitForExistence(timeout: 10), app.debugDescription)
                let offlineMaps = app.buttons["Offline maps"]
                let guardianForm = app.collectionViews["guardian-settings-form"]
                XCTAssertTrue(guardianForm.waitForExistence(timeout: 10))
                let bottom = guardianForm.frame.maxY - 20
                for _ in 0..<6 {
                    if offlineMaps.isHittable && offlineMaps.frame.midY < bottom { break }
                    let start = guardianForm.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.85))
                    let end = guardianForm.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.35))
                    start.press(forDuration: 0.05, thenDragTo: end)
                }
                XCTAssertTrue(offlineMaps.isHittable && offlineMaps.frame.midY < bottom, app.debugDescription)
                offlineMaps.tap()
                let pnw = app.buttons["offline-map-layer-pnw"]
                XCTAssertTrue(pnw.waitForExistence(timeout: 10), app.debugDescription)
                pnw.tap()
                let selected = XCTNSPredicateExpectation(predicate: NSPredicate(format: "value == %@", "Selected"), object: pnw)
                XCTAssertEqual(XCTWaiter.wait(for: [selected], timeout: 10), .completed, app.debugDescription)
            }
        }
    }

    private func verifyRecipientCallRoute(_ app: XCUIApplication, contactName: String, address: String) {
        let guardian = app.collectionViews["guardian-settings-form"]
        let contact = guardian.buttons[contactName]
        reveal(contact, in: guardian, up: false, app: app)
        contact.tap()
        let editor = app.collectionViews["contact-editor-form"]
        let findVoice = app.buttons["Find voice address from approved messaging identity"]
        reveal(findVoice, in: editor, app: app)
        findVoice.tap()
        let voice = app.textFields["Reticulum voice address"]
        let resolved = XCTNSPredicateExpectation(predicate: NSPredicate(format: "value MATCHES %@", "[a-f0-9]{32}"), object: voice)
        XCTAssertEqual(XCTWaiter.wait(for: [resolved], timeout: 15), .completed, app.debugDescription)
        let saveContact = app.buttons["Save contact"]
        reveal(saveContact, in: editor, app: app); saveContact.tap()
        XCTAssertTrue(app.navigationBars["Guardian settings"].waitForExistence(timeout: 15))
        XCTAssertTrue(guardian.waitForExistence(timeout: 15))
        reveal(contact, in: guardian, up: false, app: app); contact.tap()
        let open = app.buttons["contact-call-alert-route"]
        reveal(open, in: editor, app: app); open.tap()
        let form = app.collectionViews["contact-call-alert-route-form"]
        XCTAssertTrue(form.waitForExistence(timeout: 10))
        let provider = app.textFields["contact-call-alert-provider"]
        fill(provider, "https://example.invalid", in: app)
        XCTAssertEqual(provider.value as? String, "https://example.invalid")
        let audience = app.textFields["contact-call-alert-audience"]
        fill(audience, "private-calls", in: app)
        // The failed iPad recording appended the audience to the provider.
        // Require a genuine field-to-field focus change before any save.
        XCTAssertEqual(audience.value as? String, "private-calls")
        XCTAssertEqual(provider.value as? String, "https://example.invalid")
        let done = app.buttons["Done typing"]
        XCTAssertTrue(done.waitForExistence(timeout: 10)); done.tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10))
        let save = app.buttons["Save call-alert route"]
        reveal(save, in: form, app: app); XCTAssertTrue(save.isEnabled); save.tap()
        XCTAssertTrue(app.navigationBars["Edit contact"].waitForExistence(timeout: 15))
        XCTAssertTrue(editor.waitForExistence(timeout: 15))
        reveal(open, in: editor, app: app); open.tap()
        XCTAssertTrue(form.waitForExistence(timeout: 10))
        XCTAssertEqual(provider.value as? String, "https://example.invalid")
        XCTAssertEqual(app.textFields["contact-call-alert-audience"].value as? String, "private-calls")
        let remove = app.buttons["Remove call-alert route"]
        reveal(remove, in: form, app: app); remove.tap()
        XCTAssertTrue(app.navigationBars["Edit contact"].waitForExistence(timeout: 15))
        XCTAssertTrue(editor.waitForExistence(timeout: 15))
        reveal(open, in: editor, app: app); open.tap()
        XCTAssertTrue(form.waitForExistence(timeout: 10))
        XCTAssertFalse(app.buttons["Remove call-alert route"].exists)
        XCTAssertFalse(app.buttons["Save call-alert route"].isEnabled)
        app.navigationBars["Contact call alerts"].buttons.element(boundBy: 0).tap()
        reveal(app.textFields["LXMF address"], in: editor, up: false, app: app)
        XCTAssertEqual(app.textFields["LXMF address"].value as? String, address)
        XCTAssertEqual(app.textFields["edit-contact-name"].value as? String, contactName)
        app.navigationBars["Edit contact"].buttons.element(boundBy: 0).tap()
        XCTAssertTrue(guardian.waitForExistence(timeout: 10))
    }

    private func unlockGuardian(_ password: String, in app: XCUIApplication) {
        // The retained failure recording shows an incorrect password, followed
        // by the test scrolling the still-locked form. Verify the exact dummy
        // input using the real visibility control before submitting it.
        let show = app.buttons["Show password"]
        XCTAssertTrue(show.waitForExistence(timeout: 10), app.debugDescription)
        show.tap()
        let field = app.textFields["unlock-password"]
        fill(field, password, in: app)
        // The original iPhone recording shows the complete password while
        // XCTest's first snapshot still reports only its first character.
        // Wait for the exact remote value; never retype or accept a prefix.
        let entered = app.textFields.matching(NSPredicate(
            format: "identifier == %@ AND value == %@", "unlock-password", password
        )).firstMatch
        XCTAssertTrue(entered.waitForExistence(timeout: 30), app.debugDescription)
        XCTAssertEqual(field.value as? String, password, app.debugDescription)
        app.buttons["Hide password"].tap()
        XCTAssertTrue(app.secureTextFields["unlock-password"].exists)
        let unlock = app.buttons["Unlock"]
        unlock.tap()
        XCTAssertTrue(unlock.waitForNonExistence(timeout: 15), app.debugDescription)
        XCTAssertFalse(app.secureTextFields["unlock-password"].exists)
    }

    private func requireMessageComposerVisible(in app: XCUIApplication, keyboardVisible: Bool = false) {
        let composer = app.otherElements["message-composer"].firstMatch
        let field = app.textFields["message-draft"]
        let send = app.buttons["message-send"]
        XCTAssertTrue(composer.waitForExistence(timeout: 10))
        XCTAssertTrue(field.exists && field.isHittable, "Typing must remain visible without scrolling history")
        XCTAssertTrue(send.exists && send.isHittable, "Send must remain visible without closing the keyboard")
        for control in [field, send] {
            XCTAssertTrue(app.frame.contains(control.frame) && !control.frame.isEmpty,
                          "The complete message control must be within the display")
        }
        if keyboardVisible {
            let keyboard = app.keyboards.firstMatch
            XCTAssertTrue(keyboard.waitForExistence(timeout: 5))
            for control in [field, send] {
                XCTAssertLessThanOrEqual(control.frame.maxY, keyboard.frame.minY,
                                         "The keyboard must not cover typing or Send")
            }
        }
    }

    private func finishTyping(_ identifier: String, in app: XCUIApplication) {
        guard app.keyboards.firstMatch.exists else { return }
        let finish = app.buttons[identifier]
        XCTAssertTrue(finish.waitForExistence(timeout: 10), app.debugDescription)
        finish.tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10), app.debugDescription)
    }

    private func formViewport(_ form: XCUIElement, in app: XCUIApplication, appFrame: CGRect) -> CGRect {
        let area = form.frame.intersection(appFrame)
        guard !area.isNull, !area.isEmpty else { return .zero }
        var top = area.minY
        var bottom = area.maxY
        for bar in app.navigationBars.allElementsBoundByIndex {
            let frame = bar.frame
            if frame.intersects(area) { top = max(top, frame.maxY) }
        }
        let keyboard = app.keyboards.firstMatch
        if keyboard.exists {
            let frame = keyboard.frame
            if frame.intersects(area) { bottom = min(bottom, frame.minY) }
        }
        return CGRect(x: area.minX, y: top + 8, width: area.width, height: max(0, bottom - top - 16))
    }

    private func tapSettledNativeButton(_ button: XCUIElement, in form: XCUIElement, app: XCUIApplication) {
        // The retained iPad recording stayed on Guardian settings after an
        // Add-contact tap after returning from the QR. Require settled geometry.
        // Activate once, only after four matching visible frames. The following
        // destination and discovery assertions still have to pass normally.
        let viewport = formViewport(form, in: app, appFrame: app.frame)
        let deadline = Date().addingTimeInterval(30)
        var previous = CGRect.zero
        var matching = 0
        while Date() < deadline {
            let frame = button.frame.integral
            if !frame.isEmpty && viewport.contains(frame) {
                matching = frame == previous ? matching + 1 : 0
                previous = frame
                if matching >= 3 && button.isHittable {
                    button.tap()
                    return
                }
            } else { matching = 0 }
            Thread.sleep(forTimeInterval: 0.15)
        }
        XCTFail("The native navigation button did not settle: \(app.debugDescription)")
    }

    private func reveal(_ element: XCUIElement, in form: XCUIElement, up: Bool = true, app: XCUIApplication) {
        XCTAssertTrue(form.waitForExistence(timeout: 10))
        // Scrolling changes the content, not this sheet's navigation bar or
        // keyboard. Read those fixed bounds once, rather than resolving every
        // window and bar repeatedly through the slower Intel XCTest service.
        let appFrame = app.frame
        let viewport = formViewport(form, in: app, appFrame: appFrame)
        guard viewport.height >= 80, viewport.width > 0 else {
            XCTFail("No usable form area above the keyboard: \(app.debugDescription)"); return
        }
        let origin = app.coordinate(withNormalizedOffset: CGVector(dx: 0, dy: 0))
        let x = viewport.midX - appFrame.minX
        for _ in 0..<10 {
            var scrollUp = up
            if element.exists {
                let frame = element.frame
                if !frame.isEmpty {
                    if viewport.contains(frame) && element.isHittable { return }
                    if frame.minY < viewport.minY { scrollUp = false }
                    else if frame.maxY > viewport.maxY { scrollUp = true }
                }
            }
            // Keep both ends inside the form's visible content. A full swipe
            // can drag the sheet or type on the keyboard instead of scrolling.
            let start = origin.withOffset(CGVector(dx: x, dy: viewport.minY - appFrame.minY + viewport.height * (scrollUp ? 0.72 : 0.30)))
            let end = origin.withOffset(CGVector(dx: x, dy: viewport.minY - appFrame.minY + viewport.height * (scrollUp ? 0.30 : 0.72)))
            start.press(forDuration: 0.05, thenDragTo: end)
        }
        let frame = element.frame
        XCTAssertTrue(element.exists && !frame.isEmpty && viewport.contains(frame) && element.isHittable,
            "Target must be clear of navigation and keyboard: \(app.debugDescription)")
    }

    private func fill(_ field: XCUIElement, _ value: String, in app: XCUIApplication) {
        XCTAssertTrue(field.waitForExistence(timeout: 10))
        if !field.isHittable { app.swipeUp() }
        field.tap()
        if !app.keyboards.firstMatch.waitForExistence(timeout: 3) { field.tap() }
        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 5), app.debugDescription)
        // Send through the focused keyboard rather than asking XCTest to
        // re-resolve a virtualized SwiftUI field during event delivery.
        app.typeText(value)
    }
    #if FAMILY_STORE_SCREENSHOTS
    private func captureListingScreen(_ app: XCUIApplication, named name: String) {
        // The ordinary message case may already have granted notifications.
        // Let any real foreground banner expire; never revoke its permission
        // or replace a native screenshot to make a listing image look clean.
        let banner = XCUIApplication(bundleIdentifier: "com.apple.springboard").staticTexts["New Family message"]
        XCTAssertTrue(banner.waitForNonExistence(timeout: 15))
        XCTAssertFalse(app.keyboards.firstMatch.exists)
        let attachment = XCTAttachment(screenshot: app.screenshot())
        attachment.name = "family-store-\(name)"
        attachment.lifetime = .keepAlways
        add(attachment)
    }
    #endif

}
