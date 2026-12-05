import XCTest

final class PreviewChecks: XCTestCase {
    func testOnlyASeparateDevelopmentAppCanBeInspectedWithoutResettingIt() throws {
        continueAfterFailure = false
        executionTimeAllowance = 90
        // Never accept a regular Family bundle or an arbitrary app from input.
        let next = "org.meshchat.next.ios.runtimeprobe.9GUBNZGGM5"
        let mailboxTest = "org.meshchat.family.ios.mailbox-test.9GUBNZGGM5"
        let target = ProcessInfo.processInfo.environment["NEXT_PHYSICAL_TARGET"] ?? next
        guard [next, mailboxTest].contains(target) else {
            XCTFail("Only a separate development app may be tested"); return
        }
        let app = XCUIApplication(bundleIdentifier: target)
        // No launch arguments, profile reset, app removal or network edits.
        app.activate()
        XCTAssertEqual(app.state, .runningForeground, "The separate test app did not activate")
        if target == next {
            XCTAssertTrue(app.staticTexts["next-native-brand"].waitForExistence(timeout: 60),
                          "The separate preview has not opened its native header")
            XCTAssertTrue(app.buttons["tcp-connections"].waitForExistence(timeout: 15),
                          "The separate preview has no TCP settings control")
        } else {
            XCTAssertTrue(app.buttons.firstMatch.waitForExistence(timeout: 60),
                          "The separate test app has not rendered its controls")
        }
        XCTAssertGreaterThan(app.buttons.count, 0, "The test app's interface could not be inspected")
    }

    func testSeparateNextTCPMenuOpensAndClosesWithoutSaving() throws {
        continueAfterFailure = false
        executionTimeAllowance = 90
        let next = "org.meshchat.next.ios.runtimeprobe.9GUBNZGGM5"
        guard (ProcessInfo.processInfo.environment["NEXT_PHYSICAL_TARGET"] ?? next) == next else {
            XCTFail("The read-only TCP check targets only the separate neXt preview"); return
        }
        let app = XCUIApplication(bundleIdentifier: next)
        app.activate()
        XCTAssertTrue(app.staticTexts["next-native-brand"].waitForExistence(timeout: 60))
        let connections = app.buttons["tcp-connections"]
        XCTAssertTrue(connections.waitForExistence(timeout: 15))
        connections.tap()
        let navigation = app.navigationBars["TCP connections"]
        XCTAssertTrue(navigation.waitForExistence(timeout: 15))
        let done = navigation.buttons["Done"]
        XCTAssertTrue(done.waitForExistence(timeout: 15))
        // Never tap Save, edit a field, toggle a peer or add/remove a connection.
        done.tap()
        let closed = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"), object: navigation)
        XCTAssertEqual(XCTWaiter.wait(for: [closed], timeout: 15), .completed)
        XCTAssertTrue(app.staticTexts["next-native-brand"].exists)
    }


    private func separateNext() throws -> XCUIApplication {
        continueAfterFailure = false
        executionTimeAllowance = 90
        let next = "org.meshchat.next.ios.runtimeprobe.9GUBNZGGM5"
        guard (ProcessInfo.processInfo.environment["NEXT_PHYSICAL_TARGET"] ?? next) == next else {
            XCTFail("These read-only panels belong only to the separate neXt preview")
            throw NSError(domain: "SeparatePreviewOnly", code: 1)
        }
        let app = XCUIApplication(bundleIdentifier: next)
        app.activate()
        XCTAssertTrue(app.staticTexts["next-native-brand"].waitForExistence(timeout: 60))
        return app
    }

    private func open(_ identifier: String, in app: XCUIApplication, title: String) {
        let button = app.buttons[identifier]
        XCTAssertTrue(button.waitForExistence(timeout: 15))
        button.tap()
        XCTAssertTrue(app.navigationBars[title].waitForExistence(timeout: 15))
    }

    private func close(_ title: String, in app: XCUIApplication) {
        let navigation = app.navigationBars[title]
        let done = navigation.buttons["Done"]
        XCTAssertTrue(done.waitForExistence(timeout: 15))
        done.tap()
        let closed = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"), object: navigation)
        XCTAssertEqual(XCTWaiter.wait(for: [closed], timeout: 15), .completed)
        XCTAssertTrue(app.staticTexts["next-native-brand"].exists)
    }

    func testSeparateNextRNodePanelOpensWithoutSavingOrScanning() throws {
        let app = try separateNext()
        open("next-rnode-settings", in: app, title: "RNode")
        XCTAssertTrue(app.switches["next-rnode-enabled"].waitForExistence(timeout: 15))
        XCTAssertTrue(app.textFields["next-rnode-frequency"].exists)
        // Do not toggle, scan, pair, save or change a radio profile.
        close("RNode", in: app)
    }

    func testSeparateNextSIPPanelOpensWithoutRegisteringOrCalling() throws {
        let app = try separateNext()
        open("next-calling-menu", in: app, title: "Calling")
        open("next-sip-settings", in: app, title: "SIP accounts")
        XCTAssertTrue(app.staticTexts["next-sip-status"].waitForExistence(timeout: 15))
        // Do not add/save an account, register, disconnect or place a call.
        close("SIP accounts", in: app)
    }

    func testSeparateNextReticulumCallPanelOpensWithoutChangingPolicy() throws {
        let app = try separateNext()
        open("next-calling-menu", in: app, title: "Calling")
        open("next-reticulum-calling", in: app, title: "Reticulum calling")
        XCTAssertTrue(app.switches["next-voice-enabled"].waitForExistence(timeout: 15))
        XCTAssertTrue(app.staticTexts["next-voice-status"].exists)
        // No enable switch, contact approval, quality change or call action.
        close("Reticulum calling", in: app)
    }

    func testSeparateNextLocationPanelOpensWithoutStartingSharing() throws {
        let app = try separateNext()
        open("next-location-settings", in: app, title: "Location sharing")
        XCTAssertTrue(app.buttons["next-location-start"].waitForExistence(timeout: 15))
        // Never select recipients, request a fix, start/stop or save sharing.
        close("Location sharing", in: app)
    }

    func testSeparateNextMailboxPanelOpensWithoutSyncOrEnrollment() throws {
        let app = try separateNext()
        open("next-mailbox-settings", in: app, title: "Offline mailbox")
        XCTAssertTrue(app.buttons["next-mailbox-save"].waitForExistence(timeout: 15))
        XCTAssertTrue(app.buttons["next-mailbox-sync"].exists)
        // Do not save a relay, sync, enable push or change recipient routes.
        close("Offline mailbox", in: app)
    }

}
