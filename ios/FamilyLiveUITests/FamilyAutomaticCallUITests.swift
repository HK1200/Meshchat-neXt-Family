import XCTest

final class FamilyAutomaticCallUITests: XCTestCase {
    func testAutomaticChooserForApprovedSIPContactDoesNotCallAnUnavailableService() throws {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["--isolated-family-test"]
        app.launchEnvironment["FAMILY_TEST_PROFILE"] = UUID().uuidString
        // Guardian fields are prefilled with loopback; all internet peers are disabled below.
        // No SIP account is configured, and this test never presses Call.
        app.launchEnvironment["FAMILY_TEST_HOST"] = "127.0.0.1"
        app.launchEnvironment["FAMILY_TEST_PORT"] = "9"
        app.launch()
        defer { app.terminate() }
        let password = "private-call-ui-test"
        // These are synthetic fixture credentials, not a user's password.
        // Verify the real text fields before hiding them and submitting setup.
        let visibility = app.buttons["setup-password-visibility"]
        // Require actual setup after a bounded cold runtime start, not only
        // the appearance button which is present on the loading screen.
        XCTAssertTrue(visibility.waitForExistence(timeout: 180), app.debugDescription)
        visibility.tap()
        fill(app.textFields["setup-password"], password)
        fill(app.textFields["setup-confirmation"], password)
        visibility.tap()
        let internet = app.switches["setup-internet-peers"]
        XCTAssertTrue(internet.waitForExistence(timeout: 10))
        for _ in 0..<3 where !internet.isHittable { app.swipeUp() }
        if internet.value as? String == "1" { internet.tap() }
        XCTAssertEqual(internet.value as? String, "0", "The private UI test must disable all internet peers before setup")
        app.buttons["Create guardian access"].tap()
        let guardian = app.buttons["guardian-settings"]
        XCTAssertTrue(guardian.waitForExistence(timeout: 20), app.debugDescription)
        guardian.tap()
        // Use the isolated fixture's visibility control so fill can wait for
        // the entire synthetic value before we hide it and submit once.
        let show = app.buttons["Show password"]
        XCTAssertTrue(show.waitForExistence(timeout: 10), app.debugDescription)
        show.tap()
        fill(app.textFields["unlock-password"], password)
        app.buttons["Hide password"].tap()
        let locked = app.secureTextFields["unlock-password"]
        XCTAssertTrue(locked.waitForExistence(timeout: 10))
        let unlock = app.buttons["Unlock"]
        unlock.tap()
        XCTAssertTrue(unlock.waitForNonExistence(timeout: 15), app.debugDescription)
        XCTAssertFalse(locked.exists, app.debugDescription)
        // The personal/simulator app exposes the explanation, but cannot enroll
        // Apple pushes, acquire credentials or silently enable background calls.
        let settings = app.descendants(matching: .any).matching(identifier: "guardian-settings-form").firstMatch
        let alerts = app.buttons["family-call-alert-settings"]
        for _ in 0..<9 where !alerts.isHittable { settings.swipeUp() }
        XCTAssertTrue(alerts.isHittable, app.debugDescription)
        alerts.tap()
        XCTAssertTrue(app.staticTexts["family-call-alert-unavailable"].waitForExistence(timeout: 10))
        XCTAssertEqual(app.staticTexts["family-call-alert-status"].label, "Off")
        let enableAlerts = app.buttons["family-call-alert-enable"]
        XCTAssertTrue(enableAlerts.exists)
        XCTAssertFalse(enableAlerts.isEnabled)
        let callProvider = app.textFields["family-call-alert-provider"]
        XCTAssertTrue(callProvider.exists)
        XCTAssertFalse(callProvider.isEnabled)
        XCTAssertFalse(app.buttons["family-call-alert-disable"].exists)
        let back = app.navigationBars["Incoming call alerts"].buttons.firstMatch
        XCTAssertTrue(back.isHittable)
        back.tap()
        XCTAssertTrue(app.navigationBars["Guardian settings"].waitForExistence(timeout: 10))
        let add = app.buttons["Add approved contact"]
        // SwiftUI virtualizes offscreen rows. Reveal the row before requiring
        // its accessibility element after returning from the lower settings.
        for _ in 0..<9 where !add.exists || !add.isHittable { settings.swipeDown() }
        XCTAssertTrue(add.exists && add.isHittable, app.debugDescription)
        add.tap()
        let name = "Private Call Routing Fixture"
        fill(app.textFields["contact-name"], name)
        let sip = app.textFields["SIP extension or address"]
        for _ in 0..<3 where !sip.isHittable { app.swipeUp() }
        fill(sip, "sip:test@example.invalid")
        let save = app.buttons["Save approved contact"]
        let form = app.descendants(matching: .any).matching(identifier: "contact-approval-form").firstMatch
        XCTAssertEqual(sip.value as? String, "sip:test@example.invalid")
        if app.keyboards.firstMatch.exists {
            let finish = app.buttons["finish-contact-entry"]
            XCTAssertTrue(finish.waitForExistence(timeout: 10))
            finish.tap()
            let dismissed = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"),
                                                      object: app.keyboards.firstMatch)
            XCTAssertEqual(XCTWaiter.wait(for: [dismissed], timeout: 10), .completed)
        }
        for _ in 0..<4 where !save.isHittable { form.swipeUp() }
        XCTAssertTrue(save.isHittable, app.debugDescription)
        save.tap()
        XCTAssertTrue(app.buttons["Contact saved"].waitForExistence(timeout: 15), app.debugDescription)
        app.buttons["Back to settings"].tap()
        app.buttons["Done"].tap()
        let contact = app.buttons[name]
        XCTAssertTrue(contact.waitForExistence(timeout: 15))
        contact.tap()
        let messageMethod = app.descendants(matching: .any).matching(identifier: "message-method").firstMatch
        XCTAssertTrue(messageMethod.waitForExistence(timeout: 10))
        XCTAssertTrue(messageMethod.label.contains("Automatic") || (messageMethod.value as? String)?.contains("Automatic") == true,
                      messageMethod.debugDescription)
        let call = app.buttons["conversation-call"]
        XCTAssertTrue(call.waitForExistence(timeout: 10))
        call.tap()
        let start = app.buttons["start-approved-call"]
        XCTAssertTrue(start.waitForExistence(timeout: 15))
        XCTAssertTrue(app.staticTexts["No automatic calling method is available. You can try another method or send a message."].waitForExistence(timeout: 15), app.debugDescription)
        let method = app.descendants(matching: .any).matching(identifier: "call-method").firstMatch
        XCTAssertTrue(method.exists)
        XCTAssertTrue(method.label.contains("Automatic") || (method.value as? String)?.contains("Automatic") == true,
                      method.debugDescription)
        XCTAssertFalse(app.staticTexts["call-method-error"].exists, "An unavailable method must not hide a runtime/packaging failure")
        XCTAssertFalse(start.isEnabled, "An unregistered SIP account must not place a call")
    }

    private func fill(_ field: XCUIElement, _ value: String) {
        XCTAssertTrue(field.waitForExistence(timeout: 20))
        field.tap()
        let app = XCUIApplication()
        if !app.keyboards.firstMatch.waitForExistence(timeout: 3) { field.tap() }
        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 5), app.debugDescription)
        // Target the intended field rather than the application's current
        // responder; a visible keyboard alone does not identify that target.
        field.typeText(value)
        if field.elementType != .secureTextField {
            let entered = XCTNSPredicateExpectation(predicate: NSPredicate(format: "value == %@", value), object: field)
            // A busy simulator can take more than ten seconds to finish a
            // single keystroke sequence. Wait for the full value without retyping.
            let result = XCTWaiter.wait(for: [entered], timeout: 30)
            // Preserve the untruncated synthetic value if input still differs;
            // the accessibility hierarchy shortens long text to an ellipsis.
            XCTAssertEqual(field.value as? String, value)
            XCTAssertEqual(result, .completed, app.debugDescription)
        }
    }
}
