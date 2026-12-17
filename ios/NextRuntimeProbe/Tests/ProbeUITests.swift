import XCTest
import CoreImage
import UIKit

final class ProbeUITests: XCTestCase {
    func testOfflinePageArchivingRequiresSaveAndSurvivesRestart() throws {
        continueAfterFailure = false
        let app = XCUIApplication(); launchReady(app)
        let address = ownLXMFAddress(in: app)
        XCTAssertTrue(address.waitForExistence(timeout: 120), app.debugDescription)
        let originalAddress = address.label
        func openSettings() {
            tapSettledButton(app.buttons["next-message-alerts"], in: app, app: app, native: true)
            let form = app.collectionViews["next-message-alert-settings-form"]
            let entry = app.buttons["next-open-offline-pages"]
            reveal(entry, in: form)
            entry.tap()
            XCTAssertTrue(app.navigationBars["Offline pages"].waitForExistence(timeout: 15), app.debugDescription)
            let save = app.buttons["next-offline-pages-save"]
            let ready = XCTNSPredicateExpectation(predicate: NSPredicate(format: "enabled == true"), object: save)
            XCTAssertEqual(XCTWaiter.wait(for: [ready], timeout: 15), .completed, app.debugDescription)
        }
        openSettings()
        let toggle = app.switches["next-offline-pages-enabled"]
        func setArchivingEnabled(_ enabled: Bool) {
            // SwiftUI exposes the labeled row and the actual UISwitch as
            // nested switches on iPad. Tap the actual control, then require
            // its value to change before looking for the dirty-state toolbar.
            let control = toggle.switches.firstMatch
            XCTAssertTrue(toggle.waitForExistence(timeout: 10), app.debugDescription)
            XCTAssertNotEqual(toggle.value as? String, enabled ? "1" : "0", app.debugDescription)
            if control.exists { control.tap() } else { toggle.tap() }
            let changed = XCTNSPredicateExpectation(
                predicate: NSPredicate(format: "value == %@", enabled ? "1" : "0"), object: toggle
            )
            XCTAssertEqual(XCTWaiter.wait(for: [changed], timeout: 10), .completed, app.debugDescription)
        }
        XCTAssertEqual(toggle.value as? String, "0", app.debugDescription)
        setArchivingEnabled(true)
        let cancel = app.navigationBars["Offline pages"].buttons["Cancel"]
        XCTAssertTrue(cancel.waitForExistence(timeout: 10), app.debugDescription)
        cancel.tap()
        XCTAssertTrue(app.navigationBars["Offline pages"].waitForNonExistence(timeout: 15), app.debugDescription)
        XCTAssertTrue(address.waitForExistence(timeout: 15), app.debugDescription)
        openSettings()
        XCTAssertEqual(toggle.value as? String, "0", app.debugDescription)
        setArchivingEnabled(true); app.buttons["next-offline-pages-save"].tap()
        XCTAssertTrue(app.staticTexts["Offline page settings saved"].waitForExistence(timeout: 15), app.debugDescription)
        app.terminate(); launchReady(app)
        XCTAssertTrue(address.waitForExistence(timeout: 120), app.debugDescription)
        openSettings()
        XCTAssertEqual(toggle.value as? String, "1", app.debugDescription)
        setArchivingEnabled(false); app.buttons["next-offline-pages-save"].tap()
        XCTAssertTrue(app.staticTexts["Offline page settings saved"].waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertEqual(app.staticTexts["next-offline-pages-status"].label, "Off", app.debugDescription)
        app.navigationBars["Offline pages"].buttons["Done"].tap()
        XCTAssertTrue(address.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertEqual(address.label, originalAddress)
    }

    private func launchReady(_ app: XCUIApplication) {
        // Do not snapshot a still-starting SwiftUI/WebKit tree. The read-only
        // loopback observer requires this launch's live PID, fresh painted page
        // and authenticated backend before any unchanged UI assertions run.
        let since = Date().timeIntervalSince1970
        app.launch()
        do {
            let file = try XCTUnwrap(Bundle(for: Self.self).url(forResource: "peer", withExtension: "json"))
            let fixture = try JSONDecoder().decode(EchoFixture.self, from: Data(contentsOf: file))
            let port = try XCTUnwrap(fixture.startupReadyPort)
            let token = try XCTUnwrap(fixture.startupReadyToken)
            guard (1...65535).contains(port), token.count == 43 else {
                XCTFail("Missing isolated startup observer"); return
            }
            let nonce = UUID().uuidString
            var request = URLRequest(url: URL(string: "http://127.0.0.1:\(port)/ready")!)
            request.httpMethod = "POST"; request.timeoutInterval = 185
            request.setValue(token, forHTTPHeaderField: "X-neXt-Fixture")
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try JSONSerialization.data(withJSONObject: ["since": since, "nonce": nonce])
            let ready = expectation(description: "This launch paints and serves the real authenticated backend")
            let config = URLSessionConfiguration.ephemeral
            config.timeoutIntervalForRequest = 185; config.timeoutIntervalForResource = 185
            config.httpShouldSetCookies = false
            let session = URLSession(configuration: config)
            let task = session.dataTask(with: request) { data, response, error in
                defer { ready.fulfill() }
                XCTAssertNil(error)
                XCTAssertEqual((response as? HTTPURLResponse)?.statusCode, 200)
                let result = data.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] }
                XCTAssertEqual(result?["ready"] as? Bool, true)
                XCTAssertEqual(result?["nonce"] as? String, nonce)
                XCTAssertEqual(result?["since"] as? Double, since)
            }
            task.resume()
            wait(for: [ready], timeout: 190)
            task.cancel(); session.invalidateAndCancel()
        } catch { XCTFail("The isolated startup observer was unavailable: \(error)") }
        // The iOS About endpoint also enables the released shell's first-use
        // guide. Complete its real defer action, rather than hiding an overlay
        // or silently premarking setup as completed in a test fixture.
        let later = app.webViews.buttons["Set up later"].firstMatch
        if later.waitForExistence(timeout: 3) {
            XCTAssertTrue(later.isHittable, app.debugDescription)
            later.tap()
            XCTAssertTrue(later.waitForNonExistence(timeout: 15), app.debugDescription)
        }
        let changelog = app.webViews.staticTexts["Do not show again for this version"].firstMatch
        if changelog.waitForExistence(timeout: 2) {
            let close = app.webViews.buttons["Close"].firstMatch
            XCTAssertTrue(close.isHittable, app.debugDescription)
            close.tap()
            XCTAssertTrue(changelog.waitForNonExistence(timeout: 15), app.debugDescription)
        }
    }

    func testAboutShowsInstalledVersionWithoutDesktopSecurityClaims() throws {
        continueAfterFailure = false
        let app = XCUIApplication(); launchReady(app)
        let identity = ownLXMFAddress(in: app)
        XCTAssertTrue(identity.waitForExistence(timeout: 120), app.debugDescription)
        let original = identity.label
        requireWebInterfaceReady(app)
        let web = app.webViews.firstMatch
        let about = web.links.matching(NSPredicate(format: "label == %@ OR label ENDSWITH %@", "About", " About")).firstMatch
        if !about.exists || !about.isHittable {
            let more = web.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "dots-horizontal More ")).firstMatch
            let navigation = web.otherElements.matching(NSPredicate(format: "label == %@ OR label == %@", "Primary, navigation", "Primary")).firstMatch
            let messages = navigation.links["Messages"].firstMatch
            if !(more.exists && more.isHittable) && !(messages.exists && messages.isHittable) {
                tapSettledButton(web.buttons["menu"].firstMatch, in: web, app: app)
                XCTAssertTrue(messages.waitForExistence(timeout: 15), app.debugDescription)
            }
            revealSidebarItem(more, in: web)
            expandMore(more, in: web, app: app)
        }
        revealSidebarItem(about, in: web)
        XCTAssertTrue(about.waitForExistence(timeout: 15) && about.isHittable, app.debugDescription)
        about.tap()
        XCTAssertTrue(web.staticTexts["About Meshchat neXt"].firstMatch.waitForExistence(timeout: 15), app.debugDescription)
        for label in ["Version", "Build", "LXMF", "Python", "Message database"] {
            XCTAssertTrue(web.staticTexts[label].firstMatch.waitForExistence(timeout: 15), app.debugDescription)
        }
        XCTAssertTrue(web.staticTexts.matching(NSPredicate(format: "label MATCHES %@", "[0-9]+[.][0-9]+[.][0-9]+.*")).firstMatch.exists, app.debugDescription)
        XCTAssertFalse(web.staticTexts["No integrity violations"].exists, app.debugDescription)
        XCTAssertFalse(web.staticTexts["Secured"].exists, app.debugDescription)
        XCTAssertTrue(web.links["Third-party licenses"].firstMatch.exists, app.debugDescription)
        XCTAssertEqual(identity.label, original)
    }

    private func tcpConnections(in app: XCUIApplication) -> XCUIElement {
        // This control is in the native header, ahead of the embedded page.
        // Stop at its first actual match rather than resolving every WebKit
        // descendant just to establish native settings readiness.
        app.buttons.matching(identifier: "tcp-connections").firstMatch
    }

    private func ownLXMFAddress(in app: XCUIApplication) -> XCUIElement {
        // This identifier belongs to exactly one native header, before WebKit.
        // Stop there instead of asking WebKit to snapshot the whole restored
        // conversation just to resolve an already-visible native element.
        app.staticTexts.matching(identifier: "my-lxmf-address").firstMatch
    }

    func testIdentityBackupUsesTheRunningIdentityWithoutChangingIt() throws {
        let app = XCUIApplication()
        launchReady(app)
        let address = ownLXMFAddress(in: app)
        XCTAssertTrue(address.waitForExistence(timeout: 120), app.debugDescription)
        let original = address.label
        XCTAssertEqual(original.count, 32)
        tapSettledButton(app.buttons["next-message-alerts"], in: app, app: app, native: true)
        let recovery = app.buttons["next-open-identity-backup"]
        XCTAssertTrue(recovery.waitForExistence(timeout: 15), app.debugDescription)
        recovery.tap()
        let current = app.staticTexts["next-identity-current-address"]
        XCTAssertTrue(current.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertEqual(current.label, original)
        XCTAssertTrue(app.buttons["next-identity-export"].exists)
        XCTAssertTrue(app.buttons["next-identity-import"].exists)
        app.buttons["next-identity-export"].tap()
        XCTAssertTrue(app.buttons["Save private identity file"].waitForExistence(timeout: 10), app.debugDescription)
        XCTAssertTrue(app.staticTexts["Anyone with this file can use your Reticulum identity. Save it somewhere private; do not send it as a contact card."].exists)
        // A private-key export must offer an explicit, accessible way back
        // on every display. Cancel the actual alert; never touch its Save action.
        let confirmation = app.alerts["Save your private identity?"]
        XCTAssertTrue(confirmation.waitForExistence(timeout: 10), app.debugDescription)
        let cancel = confirmation.buttons["Cancel"]
        XCTAssertTrue(cancel.waitForExistence(timeout: 10) && cancel.isEnabled && cancel.isHittable,
                      app.debugDescription)
        cancel.tap()
        XCTAssertTrue(confirmation.waitForNonExistence(timeout: 10), app.debugDescription)
        XCTAssertTrue(app.buttons["Save private identity file"].waitForNonExistence(timeout: 10), app.debugDescription)
        XCTAssertTrue(current.waitForExistence(timeout: 10), app.debugDescription)
        XCTAssertEqual(current.label, original)
        XCTAssertFalse(app.staticTexts["next-identity-pending-address"].exists)
        XCTAssertFalse(app.staticTexts["next-identity-error"].exists)
        app.navigationBars["Identity backup"].buttons["Done"].tap()
        XCTAssertTrue(address.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertEqual(address.label, original)
    }

    func testPrivateBackupControlsRequireAPasswordAndLeaveIdentityUnchanged() throws {
        // Verify all password and compact-form controls with bounded waits.
        // The separate Files journey retains actual export/import and cold restore.
        executionTimeAllowance = 900
        continueAfterFailure = false
        let app = XCUIApplication(); launchReady(app)
        let address = ownLXMFAddress(in: app)
        XCTAssertTrue(address.waitForExistence(timeout: 120), app.debugDescription)
        let original = address.label
        tapSettledButton(app.buttons["next-message-alerts"], in: app, app: app, native: true)
        let entry = app.buttons["next-open-profile-backup"]
        XCTAssertTrue(entry.waitForExistence(timeout: 15), app.debugDescription)
        entry.tap()
        XCTAssertTrue(app.navigationBars["Private app backup"].waitForExistence(timeout: 15), app.debugDescription)
        let form = app.collectionViews["next-profile-backup-form"]
        XCTAssertTrue(form.waitForExistence(timeout: 15), app.debugDescription)
        let create = form.buttons["next-profile-export"], choose = form.buttons["next-profile-import"]
        // Form cells are lazy on a compact phone. Bring each actual control
        // on screen before checking its disabled state, then return to typing.
        reveal(create, in: form)
        XCTAssertTrue(create.exists); XCTAssertFalse(create.isEnabled)
        reveal(choose, in: form)
        XCTAssertTrue(choose.exists); XCTAssertFalse(choose.isEnabled)
        XCTAssertFalse(app.staticTexts["next-profile-pending"].exists)
        let password = form.secureTextFields["next-profile-password"]
        reveal(password, in: form, up: false)
        XCTAssertTrue(password.exists, app.debugDescription)
        enterProfilePassword(password, value: "abcdefghijkl", in: app)
        let keyboardDone = app.buttons["next-profile-done-typing"]
        XCTAssertTrue(keyboardDone.waitForExistence(timeout: 10), app.debugDescription)
        keyboardDone.tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10), app.debugDescription)
        XCTAssertTrue(form.staticTexts["next-profile-password-guidance"].exists)
        reveal(create, in: form); XCTAssertFalse(create.isEnabled)
        reveal(choose, in: form); XCTAssertFalse(choose.isEnabled)
        // Use the explicit visibility button rather than a nested Switch
        // activation. The failed compact-phone recording retained the hidden
        // field after one reported switch tap. Require each real field change
        // and exact password value, then return to hidden before export.
        let visibility = form.buttons["next-profile-password-visibility"]
        reveal(visibility, in: form, up: false)
        XCTAssertEqual(visibility.label, "Show password")
        XCTAssertTrue(password.exists)
        tapSettledButton(visibility, in: form, app: app, native: true)
        let editingPassword = form.textFields["next-profile-password"]
        XCTAssertTrue(editingPassword.waitForExistence(timeout: 10), app.debugDescription)
        XCTAssertEqual(visibility.label, "Hide password")
        reveal(editingPassword, in: form, up: false)
        XCTAssertEqual(editingPassword.value as? String, "abcdefghijkl")
        // The compact iPhone ignores Command-A in this password-trait
        // input. Lengthen the short synthetic passphrase through its actual
        // keyboard, retaining the exact short/long and visibility checks.
        editingPassword.coordinate(withNormalizedOffset: CGVector(dx: 0.95, dy: 0.5)).tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 10), app.debugDescription)
        editingPassword.typeText("mnopqrst")
        let longPassword = form.textFields.matching(NSPredicate(
            format: "identifier == %@ AND value == %@", "next-profile-password", "abcdefghijklmnopqrst"
        )).firstMatch
        XCTAssertTrue(longPassword.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertEqual(editingPassword.value as? String, "abcdefghijklmnopqrst")
        keyboardDone.tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10), app.debugDescription)
        XCTAssertFalse(form.staticTexts["next-profile-password-guidance"].exists)
        reveal(visibility, in: form)
        tapSettledButton(visibility, in: form, app: app, native: true)
        XCTAssertTrue(password.waitForExistence(timeout: 10), "The replacement must return to a hidden password field")
        XCTAssertEqual(visibility.label, "Show password")
        XCTAssertFalse(form.textFields["next-profile-password"].exists)
        reveal(password, in: form, up: false)
        reveal(choose, in: form)
        XCTAssertTrue(choose.isEnabled)
        let confirmation = form.secureTextFields["next-profile-confirm-password"]
        reveal(confirmation, in: form, up: false)
        XCTAssertTrue(confirmation.exists, app.debugDescription)
        enterProfilePassword(confirmation, value: "abcdefghijklmnopqrst", in: app)
        XCTAssertTrue(keyboardDone.waitForExistence(timeout: 10), app.debugDescription)
        keyboardDone.tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10), app.debugDescription)
        reveal(create, in: form)
        XCTAssertTrue(create.isHittable && create.isEnabled, app.debugDescription)
        // Controls and visibility stay separate from the complete Files flow.
        // Closing this form must not change the running identity or stage a restore.
        app.navigationBars["Private app backup"].buttons["Done"].tap()
        XCTAssertTrue(address.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertEqual(address.label, original)
    }

    func testPrivateBackupFilesExportImportAndColdRestorePreservesIdentity() throws {
        // Keep the complete real Files export/import/restore in one journey,
        // without repeating the separate negative-password/visibility checks.
        executionTimeAllowance = 900
        continueAfterFailure = false
        let app = XCUIApplication(); launchReady(app)
        let address = ownLXMFAddress(in: app)
        XCTAssertTrue(address.waitForExistence(timeout: 120), app.debugDescription)
        let original = address.label
        tapSettledButton(app.buttons["next-message-alerts"], in: app, app: app, native: true)
        let entry = app.buttons["next-open-profile-backup"]
        XCTAssertTrue(entry.waitForExistence(timeout: 15), app.debugDescription)
        entry.tap()
        XCTAssertTrue(app.navigationBars["Private app backup"].waitForExistence(timeout: 15), app.debugDescription)
        let form = app.collectionViews["next-profile-backup-form"]
        XCTAssertTrue(form.waitForExistence(timeout: 15), app.debugDescription)
        let create = form.buttons["next-profile-export"], choose = form.buttons["next-profile-import"]
        let password = form.secureTextFields["next-profile-password"]
        reveal(password, in: form)
        XCTAssertTrue(password.exists, app.debugDescription)
        enterProfilePassword(password, value: "abcdefghijklmnopqrst", in: app)
        let keyboardDone = app.buttons["next-profile-done-typing"]
        XCTAssertTrue(keyboardDone.waitForExistence(timeout: 10), app.debugDescription)
        keyboardDone.tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10), app.debugDescription)
        let confirmation = form.secureTextFields["next-profile-confirm-password"]
        reveal(confirmation, in: form)
        XCTAssertTrue(confirmation.exists, app.debugDescription)
        enterProfilePassword(confirmation, value: "abcdefghijklmnopqrst", in: app)
        XCTAssertTrue(keyboardDone.waitForExistence(timeout: 10), app.debugDescription)
        keyboardDone.tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10), app.debugDescription)
        reveal(create, in: form)
        XCTAssertTrue(create.isHittable && create.isEnabled, app.debugDescription)
        tapSettledButton(create, in: form, app: app, native: true, explicitCenter: true)
        // This creates a real encrypted snapshot of the running disposable
        // simulator profile, including its open Python/SQLite databases.
        XCTAssertTrue(app.staticTexts["next-profile-backup-ready"].waitForExistence(timeout: 60), app.debugDescription)
        XCTAssertTrue(app.buttons["next-profile-backup-share"].isHittable, app.debugDescription)
        XCTAssertTrue(app.buttons["next-profile-backup-save"].isHittable, app.debugDescription)
        XCTAssertFalse(app.staticTexts["next-profile-error"].exists, app.debugDescription)
        // Exercise the actual native Files copy-export and import pickers.
        // A blank system share sheet must not block saving a private backup.
        // No test-only route or direct profile write bypasses either picker.
        app.buttons["next-profile-backup-save"].tap()
        let saveFile = app.navigationBars.buttons["Save"].firstMatch
        // A fresh simulator starts Files and its document providers here.
        // The retained compact-phone system log first displayed the remote
        // controller 31 seconds after the tap, beyond the old 20-second wait.
        // Keep a bounded cold-start wait and the real picker/save assertions.
        XCTAssertTrue(saveFile.waitForExistence(timeout: 60), "The system Files save picker must open")
        // Save to the actual local Files destination verified by the native
        // exporter diagnostic. No fixture writes the exported file for us.
        openLocalBackupDestination(in: app)
        XCTAssertTrue(saveFile.isHittable && saveFile.isEnabled, "The encrypted backup must have a writable local destination")
        saveFile.tap()
        XCTAssertTrue(app.staticTexts["next-profile-backup-saved"].waitForExistence(timeout: 20), "The real Files save must complete before leaving the backup")
        XCTAssertFalse(app.staticTexts["next-profile-backup-save-error"].exists)
        XCTAssertTrue(app.staticTexts["next-profile-backup-ready"].exists, "Saving through Files must return to the private backup")
        app.navigationBars["Private backup"].buttons["Done"].tap()
        XCTAssertTrue(app.navigationBars["Private app backup"].waitForExistence(timeout: 10), app.debugDescription)
        XCTAssertFalse(app.staticTexts["next-profile-pending"].exists)
        // Import that actual saved archive and prepare a cold restore.
        let importPassword = form.secureTextFields["next-profile-password"]
        reveal(importPassword, in: form, up: false)
        XCTAssertTrue(importPassword.isHittable)
        enterProfilePassword(importPassword, value: "abcdefghijklmnopqrst", in: app)
        XCTAssertTrue(keyboardDone.waitForExistence(timeout: 10)); keyboardDone.tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10), app.debugDescription)
        reveal(choose, in: form)
        XCTAssertTrue(choose.isHittable && choose.isEnabled); choose.tap()
        openLocalBackupDestination(in: app)
        let savedFile = app.cells.matching(NSPredicate(format: "label BEGINSWITH %@", "Meshchat-neXt-private")).firstMatch
        XCTAssertTrue(savedFile.waitForExistence(timeout: 15) && savedFile.isEnabled && savedFile.isHittable, "Select the actual encrypted archive saved through Files")
        XCTAssertTrue(savedFile.label.contains(".nxtbackup"), "The presented Files picker must identify the encrypted backup extension")
        // Files lays out a large cell whose center can land on the filename
        // editing area. Select its visible document icon, just as a user can,
        // rather than tapping that boundary during the grid transition.
        let documentIcon = savedFile.images.firstMatch
        XCTAssertTrue(documentIcon.waitForExistence(timeout: 10) && documentIcon.isHittable, "The saved backup must have a visible document icon")
        documentIcon.tap()
        let pickerClosed = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"), object: savedFile)
        XCTAssertEqual(XCTWaiter.wait(for: [pickerClosed], timeout: 20), .completed, "The real saved archive must be accepted by the system picker")
        let restore = form.buttons["next-profile-prepare-restore"]
        XCTAssertTrue(restore.waitForExistence(timeout: 60), "The saved backup must decrypt and validate through the real importer")
        reveal(restore, in: form)
        XCTAssertTrue(restore.isHittable && restore.isEnabled); restore.tap()
        let confirmationAlert = app.alerts["Restore this app backup?"]
        XCTAssertTrue(confirmationAlert.waitForExistence(timeout: 10))
        confirmationAlert.buttons["Prepare restore"].tap()
        XCTAssertTrue(app.staticTexts["next-profile-pending"].waitForExistence(timeout: 60), "The restore must be staged before restarting")
        app.terminate(); launchReady(app)
        XCTAssertTrue(address.waitForExistence(timeout: 120), "The restored runtime must reopen")
        XCTAssertEqual(address.label, original, "A full backup restore must retain the Reticulum identity")
        requireWebInterfaceReady(app)
        tapSettledButton(app.buttons["next-message-alerts"], in: app, app: app, native: true)
        XCTAssertTrue(entry.waitForExistence(timeout: 15)); entry.tap()
        XCTAssertTrue(app.navigationBars["Private app backup"].waitForExistence(timeout: 15))
        XCTAssertFalse(app.staticTexts["next-profile-pending"].exists, "Cold startup must have consumed the staged restore")
        // The sheet has its own native Form; do not snapshot buttons in the
        // running web interface behind it when checking the retained setup.
        let retained = form.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "Review setup saved")).firstMatch
        reveal(retained, in: form)
        XCTAssertTrue(retained.exists, "The original setup must remain available after the actual restore")
        XCTAssertFalse(app.staticTexts["next-profile-error"].exists)
        app.navigationBars["Private app backup"].buttons["Done"].tap()
        XCTAssertTrue(address.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertEqual(address.label, original)
    }

    private func openLocalBackupDestination(in app: XCUIApplication) {
        // Native diagnostics on the supported local provider verify that its
        // root accepts a real copy-export. New-folder creation is incidental
        // setup, not a prerequisite for the app's encrypted export/import.
        openLocalFilesRoot(in: app)
        let label = UIDevice.current.userInterfaceIdiom == .pad ? "On My iPad" : "On My iPhone"
        let directory = app.otherElements["DOC.browsingRoot Source: com.apple.FileProvider.LocalStorage, Title: " + label].firstMatch
        let bar = app.navigationBars[label]
        let title = app.navigationBars.staticTexts[label].firstMatch
        let selected = XCTNSPredicateExpectation(predicate: NSPredicate { _, _ in
            directory.exists || bar.exists || title.exists
        }, object: app)
        XCTAssertEqual(XCTWaiter.wait(for: [selected], timeout: 15), .completed,
                       "Export and import must use the same actual local Files destination")
    }

    private func openLocalFilesRoot(in app: XCUIApplication) {
        let label = UIDevice.current.userInterfaceIdiom == .pad ? "On My iPad" : "On My iPhone"
        let sidebar = app.cells["DOC.sidebar.item." + label].firstMatch
        let browse = app.tabBars["DOC.browsingModeTabBar"].buttons["Browse"].firstMatch
        let navigationBrowse = app.navigationBars.buttons["Browse"].firstMatch
        let parent = app.navigationBars.buttons[label].firstMatch
        let currentRoot = app.navigationBars[label]
        let currentTitle = app.navigationBars.staticTexts[label].firstMatch
        let localRoot = app.otherElements["DOC.browsingRoot Source: com.apple.FileProvider.LocalStorage, Title: " + label].firstMatch
        // Files exposes the current phone directory as a title inside a
        // controller-named bar as well as, on some OS builds, the bar label.
        // The original compact recording visibly reached On My iPhone while
        // the previous wait only searched for a root/back button or bar label.
        // Files can reopen the exact local root selected during export. The
        // root title is a navigation bar, not another back or Browse button.
        // A cold document provider first publishes an empty sheet. On iPad
        // its sidebar appears later without ever publishing a Browse tab.
        // The retained large-phone recording is already at On My iPhone,
        // while seven sequential queries for absent navigation variants use
        // the entire wait. Ask for any actual Files navigation in one snapshot;
        // require the selected destination and real action controls below.
        let navigationControl = app.descendants(matching: .any).matching(NSPredicate(
            format: "identifier IN %@ OR (elementType IN %@ AND label IN %@)",
            ["DOC.sidebar.item." + label,
             "DOC.browsingRoot Source: com.apple.FileProvider.LocalStorage, Title: " + label],
            [XCUIElement.ElementType.button.rawValue,
             XCUIElement.ElementType.navigationBar.rawValue,
             XCUIElement.ElementType.staticText.rawValue],
            [label, "Browse"])).firstMatch
        XCTAssertTrue(navigationControl.waitForExistence(timeout: 30),
                      "The real Files navigation must become available: \(app.debugDescription)")
        if (currentRoot.exists && currentRoot.isHittable)
            || (currentTitle.exists && currentTitle.isHittable) || localRoot.exists { return }
        if !sidebar.exists || !sidebar.isHittable {
            // On a compact phone, Browse reveals the same Locations list.
            if browse.exists && browse.isHittable { browse.tap() }
            else {
                if navigationBrowse.exists && navigationBrowse.isHittable { navigationBrowse.tap() }
                else {
                    if parent.exists && parent.isHittable { parent.tap(); return }
                }
            }
        }
        let local = fileAction(label, in: app)
        XCTAssertTrue(local.isHittable, "The system Files picker must offer a local destination without iCloud: \(label)")
        local.tap()
        if UIDevice.current.userInterfaceIdiom == .pad {
            let selected = XCTNSPredicateExpectation(
                predicate: NSPredicate(format: "selected == true"), object: sidebar
            )
            XCTAssertEqual(XCTWaiter.wait(for: [selected], timeout: 10), .completed, "The Files sidebar must finish selecting the local root")
        }
    }

    private func fileAction(_ label: String, in app: XCUIApplication) -> XCUIElement {
        let cell = app.cells.matching(NSPredicate(format: "label == %@ OR identifier == %@", label, "DOC.sidebar.item." + label)).firstMatch
        if cell.exists && cell.isHittable { return cell }
        let button = app.buttons.matching(identifier: label).firstMatch
        if button.waitForExistence(timeout: 3) { return button }
        let text = app.staticTexts.matching(identifier: label).firstMatch
        XCTAssertTrue(text.waitForExistence(timeout: 15), "The system file control must exist: \(label)")
        return text
    }

    func testNativeBotsCreateChatStopAndReopenWithSignedReplies() throws {
        executionTimeAllowance = 600
        continueAfterFailure = false
        let app = XCUIApplication(); app.terminate(); app.launchArguments = []; launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 120), app.debugDescription)
        let original = ownLXMFAddress(in: app).label
        func openBots() {
            requireWebInterfaceReady(app)
            let web = app.webViews.firstMatch
            let tools = web.links["Tools"].firstMatch
            let more = web.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "dots-horizontal More ")).firstMatch
            let navigation = web.otherElements.matching(NSPredicate(format: "label == %@ OR label == %@", "Primary, navigation", "Primary")).firstMatch
            // The original large-phone recording shows a closed drawer, while
            // WebKit still exposes its hidden navigation at x0. Its AX rectangle
            // therefore cannot establish the drawer state. Use the actual header
            // toggle: it is menu while closed and close while open. Desktop's
            // permanent sidebar has no visible menu toggle.
            let menu = web.buttons["menu"].firstMatch
            if menu.exists && menu.isHittable {
                tapSettledButton(menu, in: web, app: app)
                XCTAssertTrue(menu.waitForNonExistence(timeout: 15),
                              "Opening the drawer must change its visible menu toggle")
                let close = web.buttons["close"].firstMatch
                XCTAssertTrue(close.waitForExistence(timeout: 15) && close.isHittable,
                              "The mobile drawer must expose its Close control")
            }
            XCTAssertTrue(navigation.waitForExistence(timeout: 15), app.debugDescription)
            revealSidebarItem(more, in: web)
            expandMore(more, in: web, app: app)
            revealSidebarItem(tools, in: web); tools.tap()
            let card = web.links.matching(NSPredicate(format: "label BEGINSWITH %@", "robot LXMFy Bots")).firstMatch
            revealWebButton(card, in: web, maximumDrags: 20); card.tap()
            XCTAssertTrue(web.staticTexts["Bots run while neXt is active. iOS may pause them when the app is in the background."].firstMatch
                .waitForExistence(timeout: 20), app.debugDescription)
        }
        openBots()
        let web = app.webViews.firstMatch
        let template = web.staticTexts["Echo Bot"].firstMatch
        revealWebButton(template, in: web)
        tapSettledButton(template, in: web, app: app, native: true)
        XCTAssertTrue(web.staticTexts["New Bot"].waitForExistence(timeout: 15), app.debugDescription)
        let create = web.buttons.matching(NSPredicate(format: "label == %@ OR label == %@",
            "Create & Start", "robot-plus Create & Start")).firstMatch
        revealWebButton(create, in: web, leadingGutter: true)
        XCTAssertTrue(create.isEnabled, app.debugDescription); create.tap()
        let stop = web.buttons["Stop Bot"].firstMatch
        XCTAssertTrue(stop.waitForExistence(timeout: 30), app.debugDescription)
        let chat = web.buttons["Chat"].firstMatch
        revealWebButton(chat, in: web); chat.tap()
        let composer = web.textViews.firstMatch
        XCTAssertTrue(composer.waitForExistence(timeout: 20), app.debugDescription)
        let send = web.buttons.matching(NSPredicate(format: "label == %@ OR label BEGINSWITH %@", "Send", "Send (")).firstMatch
        func sendText(_ text: String) {
            // The retained iPad screens show the greeting delivered, followed
            // by a keyboard transition stalled at WebKit's element-relative
            // focus tap. Use the settled app-relative touch used for other web
            // controls, then type into this actual composer. Keep the visible
            // keyboard, exact draft and both signed reply requirements.
            retainScreen("Bot composer before typing")
            if !app.keyboards.firstMatch.exists {
                tapSettledButton(composer, in: web, app: app)
            }
            requireSoftwareKeyboard(app, timeout: 5)
            retainScreen("Bot composer keyboard ready")
            composer.typeText(text)
            let typed = web.textViews.matching(NSPredicate(format: "value == %@", text)).firstMatch
            XCTAssertTrue(typed.waitForExistence(timeout: 15), app.debugDescription)
            XCTAssertTrue(send.isEnabled && send.isHittable, app.debugDescription); send.tap()
            XCTAssertTrue(typed.waitForNonExistence(timeout: 15), "Sending must clear the actual draft")
        }
        // The unchanged template welcomes a new sender before processing its
        // later commands. Exercise that default instead of disabling it in a fixture.
        sendText("hello")
        XCTAssertTrue(web.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", "Hi! I'm an echo bot"))
            .firstMatch.waitForExistence(timeout: 30), app.debugDescription)
        sendText("echo Native iOS bot reply")
        let reply = web.staticTexts["Native iOS bot reply"].firstMatch
        XCTAssertTrue(reply.waitForExistence(timeout: 30), app.debugDescription)
        app.terminate(); launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 120), app.debugDescription)
        openBots()
        XCTAssertTrue(stop.waitForExistence(timeout: 20), app.debugDescription)
        revealWebButton(stop, in: web); stop.tap()
        let start = web.buttons["Start Bot"].firstMatch
        XCTAssertTrue(start.waitForExistence(timeout: 20), app.debugDescription)
        XCTAssertTrue(stop.waitForNonExistence(timeout: 15), app.debugDescription)
        app.terminate(); launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 120), app.debugDescription)
        openBots()
        XCTAssertTrue(start.waitForExistence(timeout: 20), app.debugDescription)
        XCTAssertFalse(stop.exists, "A stopped bot must remain stopped after reopening")
        revealWebButton(chat, in: web); chat.tap()
        XCTAssertTrue(reply.waitForExistence(timeout: 20), "The same bot's private conversation must survive restart")
        openBots()
        let delete = web.buttons["Delete Bot"].firstMatch
        revealWebButton(delete, in: web); delete.tap()
        let confirm = web.buttons["Confirm"].firstMatch
        XCTAssertTrue(confirm.waitForExistence(timeout: 10), app.debugDescription); confirm.tap()
        XCTAssertTrue(delete.waitForNonExistence(timeout: 20), app.debugDescription)
        XCTAssertEqual(ownLXMFAddress(in: app).label, original)
    }

    func testForwardingRulesCommitToggleAndSurviveReopen() throws {
        executionTimeAllowance = 600
        continueAfterFailure = false
        let app = XCUIApplication(); app.terminate(); app.launchArguments = []; launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 120), app.debugDescription)
        let original = ownLXMFAddress(in: app).label
        func openForwarder() {
            requireWebInterfaceReady(app)
            let web = app.webViews.firstMatch
            let tools = web.links["Tools"].firstMatch
            if !tools.exists || !tools.isHittable {
                let more = web.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "dots-horizontal More ")).firstMatch
                let navigation = web.otherElements.matching(NSPredicate(format: "label == %@ OR label == %@", "Primary, navigation", "Primary")).firstMatch
                let messages = navigation.links["Messages"].firstMatch
                // A collapsed More section does not establish that the drawer is closed.
                // Check visible controls before toggling its menu, then require the drawer
                // to open before attempting to scroll its links.
                if !(more.exists && more.isHittable) && !(messages.exists && messages.isHittable) {
                    let menu = web.buttons["menu"].firstMatch
                    tapSettledButton(menu, in: web, app: app)
                    let drawerOpen = XCTNSPredicateExpectation(
                        predicate: NSPredicate(format: "exists == true AND hittable == true"), object: messages)
                    XCTAssertEqual(XCTWaiter.wait(for: [drawerOpen], timeout: 15), .completed, app.debugDescription)
                }
                revealSidebarItem(more, in: web)
                expandMore(more, in: web, app: app)
            }
            revealSidebarItem(tools, in: web); tools.tap()
            let card = web.links.matching(NSPredicate(format: "label CONTAINS %@", "Forwarder")).firstMatch
            revealWebButton(card, in: web); card.tap()
            XCTAssertTrue(web.staticTexts.matching(NSPredicate(format: "label == %@", "Forward private messages while neXt is running. Pending forwards resume when you reopen the app. Location updates are never forwarded.")).firstMatch.waitForExistence(timeout: 20), app.debugDescription)
        }
        openForwarder()
        let web = app.webViews.firstMatch
        for (label, value) in [("Forwarding rule name", "Private UI forward"),
                               ("Forwarding destination", String(repeating: "ab", count: 16)),
                               ("Only from sender", String(repeating: "cd", count: 16))] {
            let field = web.textFields[label].firstMatch
            revealWebButton(field, in: web)
            // Use the text field's own activation after geometry settles;
            // the retained coordinate tap did not acquire keyboard focus.
            tapSettledButton(field, in: web, app: app, native: true)
            requireSoftwareKeyboard(app, timeout: 5)
            // Keyboard presentation can move this nested web form after its
            // initial focus tap. Keep the real field above the keyboard and
            // direct actual typing to it, rather than to the whole app.
            revealWebButton(field, in: web, leadingGutter: true, aboveKeyboard: true)
            retainScreen("Forwarder field ready: " + label)
            field.typeText(value)
            let typed = web.textFields.matching(NSPredicate(
                format: "label == %@ AND value == %@", label, value)).firstMatch
            XCTAssertTrue(typed.waitForExistence(timeout: 15), app.debugDescription)
            let done = app.toolbars.buttons["Done"].firstMatch
            let hide = app.keyboards.buttons["Hide keyboard"].firstMatch
            if done.exists && done.isHittable { done.tap() }
            else if hide.exists && hide.isHittable { hide.tap() }
            else { app.typeText("\n") }
            XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10), app.debugDescription)
            XCTAssertEqual(field.value as? String, value, app.debugDescription)
        }
        let add = web.buttons["Add forwarding rule"].firstMatch
        revealWebButton(add, in: web); add.tap()
        let name = web.staticTexts["Private UI forward"].firstMatch
        XCTAssertTrue(name.waitForExistence(timeout: 20), app.debugDescription)
        // On compact displays the success banner intercepts taps even
        // when WebKit reports the switch underneath as hittable. Wait for
        // it to leave before locating the switch. Never repeat a toggle.
        let added = web.descendants(matching: .any).matching(
            NSPredicate(format: "label CONTAINS[c] %@", "Forwarding rule added")).firstMatch
        XCTAssertTrue(added.waitForNonExistence(timeout: 20), app.debugDescription)
        let toggle = web.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "Toggle forwarding rule ")).firstMatch
        revealWebButton(toggle, in: web); toggle.tap()
        let disabled = web.staticTexts.matching(NSPredicate(format: "label ==[c] %@", "Disabled")).firstMatch
        XCTAssertTrue(disabled.waitForExistence(timeout: 20), app.debugDescription)
        app.terminate(); launchReady(app); openForwarder()
        XCTAssertTrue(name.waitForExistence(timeout: 20) && disabled.exists, app.debugDescription)
        revealWebButton(toggle, in: web); toggle.tap()
        XCTAssertTrue(disabled.waitForNonExistence(timeout: 20), app.debugDescription)
        let delete = web.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "Delete forwarding rule ")).firstMatch
        revealWebButton(delete, in: web); delete.tap()
        let confirm = web.buttons["Confirm"].firstMatch
        XCTAssertTrue(confirm.waitForExistence(timeout: 10), app.debugDescription); confirm.tap()
        XCTAssertTrue(name.waitForNonExistence(timeout: 20), app.debugDescription)
        XCTAssertEqual(ownLXMFAddress(in: app).label, original)
    }

    func testRepositorySharingRequiresStartAndReopensStopped() throws {
        executionTimeAllowance = 600
        continueAfterFailure = false
        let app = XCUIApplication(); app.terminate(); app.launchArguments = []; launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 120), app.debugDescription)
        let original = ownLXMFAddress(in: app).label
        func openRepository() {
            requireWebInterfaceReady(app)
            let web = app.webViews.firstMatch
            let tools = web.links["Tools"].firstMatch
            if !tools.exists || !tools.isHittable {
                let more = web.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "dots-horizontal More ")).firstMatch
                let navigation = web.otherElements.matching(NSPredicate(format: "label == %@ OR label == %@", "Primary, navigation", "Primary")).firstMatch
                let messages = navigation.links["Messages"].firstMatch
                // A collapsed More section does not establish that the drawer is closed.
                // Check visible controls before toggling its menu, then require the drawer
                // to open before attempting to scroll its links.
                if !(more.exists && more.isHittable) && !(messages.exists && messages.isHittable) {
                    let menu = web.buttons["menu"].firstMatch
                    tapSettledButton(menu, in: web, app: app)
                    let drawerOpen = XCTNSPredicateExpectation(
                        predicate: NSPredicate(format: "exists == true AND hittable == true"), object: messages)
                    XCTAssertEqual(XCTWaiter.wait(for: [drawerOpen], timeout: 15), .completed, app.debugDescription)
                }
                revealSidebarItem(more, in: web)
                expandMore(more, in: web, app: app)
            }
            revealSidebarItem(tools, in: web); tools.tap()
            let card = web.links.matching(NSPredicate(format: "label BEGINSWITH %@", "package-variant Repository server")).firstMatch
            revealWebButton(card, in: web); card.tap()
            XCTAssertTrue(web.staticTexts["Share files you choose over HTTP while neXt is running. Other devices can download them after you start the server."].firstMatch.waitForExistence(timeout: 20), app.debugDescription)
            XCTAssertTrue(web.staticTexts["rns-1.6.2-py3-none-any.whl"].firstMatch.waitForExistence(timeout: 20), app.debugDescription)
        }
        openRepository()
        let web = app.webViews.firstMatch
        let start = web.buttons.matching(NSPredicate(format: "label == %@ OR label == %@", "Start", "play Start")).firstMatch
        let stop = web.buttons.matching(NSPredicate(format: "label == %@ OR label == %@", "Stop", "stop Stop")).firstMatch
        XCTAssertTrue(start.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(
            predicate: NSPredicate(format: "enabled == true"), object: start
        )], timeout: 15), .completed, app.debugDescription)
        XCTAssertTrue(stop.exists && !stop.isEnabled, app.debugDescription)
        let port = web.textFields["Repository port"].firstMatch
        revealWebButton(port, in: web)
        XCTAssertEqual(port.value as? String, "8787", app.debugDescription)
        // The retained large-phone recording and field bounds agree on
        // this visible form, but inferred activation opened no keyboard.
        // Tap its verified app-relative center, then require the real
        // keyboard and unchanged exact port-value checks.
        tapSettledButton(port, in: web, app: app)
        requireSoftwareKeyboard(app, timeout: 10)
        retainScreen("Repository port keyboard ready")
        port.coordinate(withNormalizedOffset: CGVector(dx: 0.95, dy: 0.5)).tap()
        port.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 4) + "0")
        let done = app.toolbars.buttons["Done"].firstMatch
        let hide = app.keyboards.buttons["Hide keyboard"].firstMatch
        if done.exists && done.isHittable { done.tap() }
        else if hide.exists && hide.isHittable {
            // The retained iPad run left the numeric keyboard open after an
            // inferred tap. Press its visible hide glyph once; preserve the
            // keyboard-dismissal and exact port-value assertions below.
            hide.coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.5)).press(forDuration: 0.1)
        }
        else { port.typeText("\n") }
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10), app.debugDescription)
        XCTAssertEqual(port.value as? String, "0", app.debugDescription)
        revealWebButton(start, in: web); start.tap()
        let url = web.staticTexts.matching(NSPredicate(format: "label BEGINSWITH %@", "http://127.0.0.1:")).firstMatch
        XCTAssertTrue(url.waitForExistence(timeout: 20), app.debugDescription)
        XCTAssertTrue(stop.isEnabled && !start.isEnabled, app.debugDescription)
        stop.tap()
        XCTAssertTrue(url.waitForNonExistence(timeout: 20), app.debugDescription)
        XCTAssertTrue(start.isEnabled && !stop.isEnabled, app.debugDescription)
        XCTAssertEqual(ownLXMFAddress(in: app).label, original)
        app.terminate(); launchReady(app); openRepository()
        XCTAssertTrue(start.isEnabled && !stop.isEnabled, app.debugDescription)
        XCTAssertFalse(url.exists, app.debugDescription)
        XCTAssertEqual(ownLXMFAddress(in: app).label, original)
    }

    func testFileSyncControlsStartStopAndReopenWithoutChangingIdentity() throws {
        executionTimeAllowance = 600
        continueAfterFailure = false
        let app = XCUIApplication(); app.terminate(); app.launchArguments = []; launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 120), app.debugDescription)
        let original = ownLXMFAddress(in: app).label
        func reveal(_ element: XCUIElement, web: XCUIElement) {
            revealWebButton(element, in: web, timeout: 15)
        }
        func openFileSync() {
            requireWebInterfaceReady(app)
            let web = app.webViews.firstMatch
            let tools = web.links["Tools"].firstMatch
            if !tools.exists || !tools.isHittable {
                let more = web.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "dots-horizontal More ")).firstMatch
                let navigation = web.otherElements.matching(NSPredicate(format: "label == %@ OR label == %@", "Primary, navigation", "Primary")).firstMatch
                let messages = navigation.links["Messages"].firstMatch
                // A collapsed More section does not establish that the drawer is closed.
                // Check visible controls before toggling its menu, then require the drawer
                // to open before attempting to scroll its links.
                if !(more.exists && more.isHittable) && !(messages.exists && messages.isHittable) {
                    let menu = web.buttons["menu"].firstMatch
                    tapSettledButton(menu, in: web, app: app)
                    let drawerOpen = XCTNSPredicateExpectation(
                        predicate: NSPredicate(format: "exists == true AND hittable == true"), object: messages)
                    XCTAssertEqual(XCTWaiter.wait(for: [drawerOpen], timeout: 15), .completed, app.debugDescription)
                }
                // The retained large-phone recording shows More behind the fixed
                // identity footer. Scroll the actual navigation area before tapping.
                revealSidebarItem(more, in: web)
                XCTAssertTrue(more.waitForExistence(timeout: 15) && more.isHittable, app.debugDescription)
                expandMore(more, in: web, app: app)
            }
            // Expanding More can place its children below the fixed identity
            // footer. Reveal Tools inside the same navigation scroll area.
            revealSidebarItem(tools, in: web)
            XCTAssertTrue(tools.waitForExistence(timeout: 15) && tools.isHittable, app.debugDescription); tools.tap()
            let card = web.links.matching(NSPredicate(format: "label BEGINSWITH %@", "folder-sync File Sync")).firstMatch
            reveal(card, web: web); card.tap()
            XCTAssertTrue(web.staticTexts["Sync this app’s chosen folder over Reticulum while neXt is running."].firstMatch.waitForExistence(timeout: 20), app.debugDescription)
            let folderHelp = web.staticTexts["Browse a folder inside neXt or choose Default to use the main sync folder."].firstMatch
            XCTAssertTrue(folderHelp.waitForExistence(timeout: 15), app.debugDescription)
        }
        openFileSync()
        let web = app.webViews.firstMatch
        let start = web.buttons.matching(NSPredicate(format: "label == %@ OR label == %@", "Start syncing", "play Start syncing")).firstMatch
        reveal(start, web: web); XCTAssertTrue(start.isEnabled, app.debugDescription); start.tap()
        XCTAssertTrue(web.staticTexts.matching(NSPredicate(format: "label ==[c] %@", "Syncing")).firstMatch.waitForExistence(timeout: 30), app.debugDescription)
        let stop = web.buttons.matching(NSPredicate(format: "label == %@ OR label == %@", "Stop syncing", "stop Stop syncing")).firstMatch
        XCTAssertTrue(stop.waitForExistence(timeout: 20), app.debugDescription)
        // The compact layout hides the Open text and exposes the folder icon.
        // Keep the same action and verify the actual Files/empty-folder page.
        let open = web.buttons.matching(NSPredicate(format: "label == %@ OR label == %@",
            "folder Open", "folder")).firstMatch
        reveal(open, web: web); open.tap()
        XCTAssertTrue(web.buttons["upload Upload"].firstMatch.waitForExistence(timeout: 20), app.debugDescription)
        XCTAssertTrue(web.staticTexts["This folder is empty. Upload a file or create a subfolder."].firstMatch.waitForExistence(timeout: 20), app.debugDescription)
        let folder = web.buttons["Folder"].firstMatch
        reveal(folder, web: web); folder.tap()
        reveal(stop, web: web); stop.tap()
        XCTAssertTrue(start.waitForExistence(timeout: 30), app.debugDescription)
        XCTAssertTrue(web.staticTexts.matching(NSPredicate(format: "label ==[c] %@", "Stopped")).firstMatch.exists, app.debugDescription)
        XCTAssertEqual(ownLXMFAddress(in: app).label, original)
        app.terminate(); launchReady(app); openFileSync()
        XCTAssertTrue(start.waitForExistence(timeout: 20) && start.isEnabled, app.debugDescription)
        XCTAssertFalse(stop.exists, app.debugDescription)
        XCTAssertEqual(ownLXMFAddress(in: app).label, original)
    }

    func testRemoteCommandUsesNativeInterfaceAndKeepsItsResultAfterRestart() throws {
        executionTimeAllowance = 600
        continueAfterFailure = false
        let file = try XCTUnwrap(Bundle(for: Self.self).url(forResource: "peer", withExtension: "json"))
        let fixture = try JSONDecoder().decode(EchoFixture.self, from: Data(contentsOf: file))
        let destination = try XCTUnwrap(fixture.rnxAddress)
        let command = try XCTUnwrap(fixture.rnxCommand)
        let reply = try XCTUnwrap(fixture.rnxReply)
        XCTAssertTrue(command.hasPrefix("echo private-native-rnx-"))
        let app = XCUIApplication(); app.terminate(); app.launchArguments = []; launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 120), app.debugDescription)
        let original = ownLXMFAddress(in: app).label
        func openRNX() {
            requireWebInterfaceReady(app)
            let web = app.webViews.firstMatch
            let tools = web.links["Tools"].firstMatch
            if !tools.exists || !tools.isHittable {
                let more = web.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "dots-horizontal More ")).firstMatch
                let navigation = web.otherElements.matching(NSPredicate(format: "label == %@ OR label == %@", "Primary, navigation", "Primary")).firstMatch
                let messages = navigation.links["Messages"].firstMatch
                // A collapsed More section does not establish that the drawer is closed.
                // Check visible controls before toggling its menu, then require the drawer
                // to open before attempting to scroll its links.
                if !(more.exists && more.isHittable) && !(messages.exists && messages.isHittable) {
                    let menu = web.buttons["menu"].firstMatch
                    tapSettledButton(menu, in: web, app: app)
                    let drawerOpen = XCTNSPredicateExpectation(
                        predicate: NSPredicate(format: "exists == true AND hittable == true"), object: messages)
                    XCTAssertEqual(XCTWaiter.wait(for: [drawerOpen], timeout: 15), .completed, app.debugDescription)
                }
                XCTAssertTrue(more.waitForExistence(timeout: 15), app.debugDescription)
                if !tools.exists || !tools.isHittable {
                    // More must be inside the navigation viewport, above the fixed
                    // identity footer, before the actual expansion tap.
                    revealSidebarItem(more, in: web)
                    XCTAssertTrue(more.isHittable, app.debugDescription); expandMore(more, in: web, app: app)
                }
            }
            revealSidebarItem(tools, in: web)
            XCTAssertTrue(tools.waitForExistence(timeout: 15) && tools.isHittable, app.debugDescription)
            tools.tap()
            let card = web.links.matching(NSPredicate(format: "label BEGINSWITH %@", "console RNX")).firstMatch
            revealWebButton(card, in: web); card.tap()
            XCTAssertTrue(web.staticTexts.matching(NSPredicate(format: "label CONTAINS %@",
                "remote command may continue")).firstMatch.waitForExistence(timeout: 15), app.debugDescription)
            XCTAssertFalse(web.buttons.matching(NSPredicate(format: "label == %@ OR label == %@", "Listen", "access-point-network Listen")).firstMatch.exists, app.debugDescription)
        }
        openRNX()
        let web = app.webViews.firstMatch
        let execute = web.buttons.matching(NSPredicate(format: "label == %@ OR label == %@", "Execute", "lan-connect Execute")).firstMatch
        XCTAssertTrue(execute.waitForExistence(timeout: 15) && execute.isHittable, app.debugDescription)
        execute.tap()
        func enter(_ placeholder: String, _ value: String) {
            let field = web.textFields[placeholder].firstMatch
            revealWebButton(field, in: web); field.tap()
            requireSoftwareKeyboard(app, timeout: 10)
            app.typeText(value)
            // Return does not consistently dismiss an iPad floating keyboard.
            // Use the real visible system control before checking the value.
            let done = app.toolbars.buttons["Done"].firstMatch
            let hide = app.keyboards.buttons["Hide keyboard"].firstMatch
            if done.exists && done.isHittable { done.tap() }
            else if hide.exists && hide.isHittable { hide.tap() }
            else { app.typeText("\n") }
            XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10), app.debugDescription)
            XCTAssertEqual(field.value as? String, value, app.debugDescription)
        }
        enter("Remote uptime", "Private native RNX")
        enter("7a55144adf826958a9529a3bcf08b149", destination)
        enter("uname -a", command)
        let create = web.buttons.matching(NSPredicate(format: "label == %@ OR label == %@", "Create and start", "plus Create and start")).firstMatch
        revealWebButton(create, in: web); create.tap()
        let output = web.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", reply)).firstMatch
        func stoppedSession() -> XCUIElement {
            // The released page renders status inside its session-list button;
            // there is no independent Stopped text in the output pane. Open the
            // real Sessions drawer on narrow displays and require this exact
            // named session to be stopped, both before and after restarting.
            let saved = web.buttons.matching(NSPredicate(
                format: "label BEGINSWITH[c] %@", "Private native RNX Stopped "
            )).firstMatch
            if !saved.exists || !saved.isHittable {
                let sessions = web.buttons["Sessions"].firstMatch
                if sessions.exists && sessions.isHittable {
                    tapSettledButton(sessions, in: web, app: app)
                }
            }
            XCTAssertTrue(saved.waitForExistence(timeout: 15) && saved.isHittable, app.debugDescription)
            return saved
        }
        XCTAssertTrue(output.waitForExistence(timeout: 75), app.debugDescription)
        if UIDevice.current.userInterfaceIdiom == .pad {
            XCTAssertTrue(web.staticTexts.matching(NSPredicate(format: "label == %@", command)).firstMatch
                .waitForExistence(timeout: 15), "The command header must describe the accepted request")
        }
        _ = stoppedSession()
        XCTAssertEqual(ownLXMFAddress(in: app).label, original)
        app.terminate(); launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 120), app.debugDescription)
        openRNX()
        let saved = stoppedSession()
        revealWebButton(saved, in: web); saved.tap()
        XCTAssertTrue(output.waitForExistence(timeout: 20), app.debugDescription)
        if UIDevice.current.userInterfaceIdiom == .pad {
            XCTAssertTrue(web.staticTexts.matching(NSPredicate(format: "label == %@", command)).firstMatch
                .waitForExistence(timeout: 15), "The accepted command header must survive restart")
        }
        _ = stoppedSession()
        XCTAssertEqual(ownLXMFAddress(in: app).label, original)
    }

    private struct EchoFixture: Decodable {
        let message: String
        let address: String
        let port: Int
        let deleteMessage: String?
        let freshMessage: String?
        let locationReceipt: String?
        let nomadAddress: String?
        let nomadPage: String?
        let rnxAddress: String?
        let rnxCommand: String?
        let rnxReply: String?
        let startupReadyPort: Int?
        let startupReadyToken: String?
        let captureDialogue: [CaptureExchange]?
    }
    private struct CaptureExchange: Decodable { let message: String; let reply: String }

    func testContactCodeImportReviewsExistingContactWithoutRequestingCamera() throws {
        // The full cold-start/QR round trip completed in 274 seconds on Intel
        // before XCTest's shorter case budget interrupted the host. Keep all
        // readiness, camera, identity and per-operation assertions unchanged.
        executionTimeAllowance = 300
        continueAfterFailure = false
        let file = try XCTUnwrap(Bundle(for: Self.self).url(forResource: "peer", withExtension: "json"))
        let fixture = try JSONDecoder().decode(EchoFixture.self, from: Data(contentsOf: file))
        let app = XCUIApplication()
        app.terminate(); app.launchArguments = []; launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 60), app.debugDescription)
        requireWebInterfaceReady(app)
        let own = ownLXMFAddress(in: app).label
        let connectionControl = tcpConnections(in: app)
        XCTAssertEqual(connectionControl.label, "TCP connections")
        let headerViewport = app.frame
        for identifier in ["next-message-alerts", "next-rnode-settings", "next-meshcore-settings",
                           "next-calling-menu", "tcp-connections", "next-mailbox-settings",
                           "next-location-settings", "show-my-contact-qr", "share-my-lxmf-address"] {
            let control = app.buttons[identifier]
            XCTAssertTrue(control.exists && control.isHittable, identifier)
            let headerFrame = control.frame
            XCTAssertGreaterThanOrEqual(headerFrame.width, 44, identifier)
            XCTAssertGreaterThanOrEqual(headerFrame.height, 44, identifier)
            XCTAssertGreaterThanOrEqual(headerFrame.minX, headerViewport.minX, identifier)
            XCTAssertLessThanOrEqual(headerFrame.maxX, headerViewport.maxX, identifier)
        }
        // This is a full-display diagnostic, not an element snapshot. Capture
        // through the system service without asking WebKit's app to snapshot.
        let header = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        header.name = "Compact native header"
        header.lifetime = .keepAlways
        add(header)
        // The first interface paint can still settle native header geometry.
        // Use one tap at its stable visible frame, just as for web navigation.
        tapSettledButton(app.buttons["show-my-contact-qr"], in: app, app: app, native: true)
        let importing = app.buttons["next-import-contact"]
        XCTAssertTrue(importing.waitForExistence(timeout: 15), app.debugDescription)
        tapSettledButton(importing, in: app, app: app, native: true)
        XCTAssertTrue(app.collectionViews["next-contact-import-form"].waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertTrue(app.buttons["next-contact-import-photo"].exists)
        // Permission prompts belong to SpringBoard. Querying alerts through the
        // app also snapshots its covered WebView and can stall accessibility.
        XCTAssertFalse(XCUIApplication(bundleIdentifier: "com.apple.springboard").alerts.firstMatch.exists)
        let paste = app.buttons["next-contact-import-paste"]
        XCTAssertTrue(paste.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertTrue(paste.isEnabled && paste.isHittable, app.debugDescription)
        tapSettledButton(paste, in: app.collectionViews["next-contact-import-form"],
                         app: app, native: true, explicitCenter: true)
        let address = app.staticTexts["next-contact-import-address"]
        XCTAssertTrue(address.waitForExistence(timeout: 30), app.debugDescription)
        XCTAssertEqual(address.label, fixture.address)
        XCTAssertTrue(app.staticTexts["Already saved as Simulator Echo"].exists, app.debugDescription)
        XCTAssertFalse(app.buttons["next-contact-import-save"].exists)
        XCTAssertFalse(XCUIApplication(bundleIdentifier: "com.apple.springboard").alerts.firstMatch.exists)
        let importBar = app.navigationBars["Add Reticulum contact"]
        tapSettledButton(importBar.buttons["Cancel"], in: importBar, app: app, native: true)
        XCTAssertTrue(app.collectionViews["next-contact-import-form"].waitForNonExistence(timeout: 15), app.debugDescription)
        let qrBar = app.navigationBars["My contact QR"]
        tapSettledButton(qrBar.buttons["Done"], in: qrBar, app: app, native: true)
        XCTAssertTrue(app.navigationBars["My contact QR"].waitForNonExistence(timeout: 15), app.debugDescription)
        XCTAssertEqual(ownLXMFAddress(in: app).label, own)
    }

    func testNomadBrowserLoadsARealPageAndOffersTheReceivedFileForSaving() throws {
        executionTimeAllowance = 300
        continueAfterFailure = false
        let file = try XCTUnwrap(Bundle(for: Self.self).url(forResource: "peer", withExtension: "json"))
        let fixture = try JSONDecoder().decode(EchoFixture.self, from: Data(contentsOf: file))
        let address = try XCTUnwrap(fixture.nomadAddress)
        let text = try XCTUnwrap(fixture.nomadPage)
        let app = XCUIApplication()
        app.terminate(); app.launchArguments = []; launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 60), app.debugDescription)
        requireWebInterfaceReady(app)
        let own = ownLXMFAddress(in: app).label
        let web = app.webViews.firstMatch
        let browser = web.links["Nomad Network"].firstMatch
        if !browser.exists || !browser.isHittable {
            let menu = web.buttons["menu"].firstMatch
            XCTAssertTrue(menu.exists && menu.isHittable, app.debugDescription)
            menu.tap()
        }
        XCTAssertTrue(browser.waitForExistence(timeout: 20), app.debugDescription)
        let visible = NSPredicate(format: "exists == true AND hittable == true")
        expectation(for: visible, evaluatedWith: browser)
        waitForExpectations(timeout: 10)
        XCTAssertTrue(browser.isHittable, app.debugDescription)
        browser.tap()
        let entry = web.textFields["Enter a Nomadnet URL"].firstMatch
        XCTAssertTrue(entry.waitForExistence(timeout: 25), app.debugDescription)
        entry.tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 5), app.debugDescription)
        app.typeText(address + ":/page/index.mu\n")
        let page = web.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", text)).firstMatch
        XCTAssertTrue(page.waitForExistence(timeout: 75), app.debugDescription)
        let download = web.links["Download Nomad sample"].firstMatch
        XCTAssertTrue(download.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertTrue(download.isHittable, app.debugDescription)
        // The accessible name belongs to the link itself. Keep the real
        // hittability check and standard tap; never bypass a broken hit area.
        download.tap()
        let exported = app.staticTexts["export-attachment-name"]
        XCTAssertTrue(exported.waitForExistence(timeout: 60), app.debugDescription)
        XCTAssertEqual(exported.label, "nomad-test.txt")
        XCTAssertTrue(app.buttons["share-attachment"].exists, app.debugDescription)
        app.navigationBars["Attachment"].buttons["Done"].tap()
        XCTAssertTrue(exported.waitForNonExistence(timeout: 10), app.debugDescription)
        XCTAssertEqual(ownLXMFAddress(in: app).label, own)
    }

    func testPrivateServiceEditorsKeepOptionalAccountsDisabled() {
        exercisePrivateService(verifyMailboxSettings)
    }

    func testPersonalMailboxPushStaysOffWithoutAnAccount() {
        exercisePrivateService(verifyMailboxReceivingSettings)
    }

    func testRecipientMailboxAlertsRequireExplicitSaveAndCanBeRemoved() {
        exercisePrivateService(verifyRecipientMailboxAlertSettings)
    }

    func testMessagePermissionsCheckupKeepsServicesUnconfigured() {
        exercisePrivateService(verifyMessageAlertSettings)
    }

    func testSIPDraftRemainsUnsavableWithoutRegisteredAccount() {
        exercisePrivateService(verifySIPDraftFieldsWithoutSaving)
    }

    func testReticulumCallingStaysOffUntilEnabled() {
        exercisePrivateService(verifyReticulumCallingOff)
    }

    private func exercisePrivateService(_ check: (XCUIApplication) -> Void) {
        // Each independent editor journey keeps the existing ten-minute bound.
        // The retained Intel run was still saving a recipient route at expiry;
        // no message, field, permission or unavailable-account check is skipped.
        executionTimeAllowance = 600
        continueAfterFailure = false
        let app = XCUIApplication()
        app.terminate(); app.launchArguments = []; launchReady(app)
        defer { app.terminate() }
        let connections = tcpConnections(in: app)
        XCTAssertTrue(connections.waitForExistence(timeout: 60), app.debugDescription)
        check(app)
    }

    func testRadioEditorsPreserveProfilesWithoutConnecting() {
        executionTimeAllowance = 600
        continueAfterFailure = false
        let app = XCUIApplication()
        app.terminate(); app.launchArguments = []; launchReady(app)
        defer { app.terminate() }
        let connections = tcpConnections(in: app)
        XCTAssertTrue(connections.waitForExistence(timeout: 60), app.debugDescription)
        verifyRNodeEditor(app)
        verifyMeshCoreSettings(app)
        app.terminate(); launchReady(app)
        XCTAssertTrue(connections.waitForExistence(timeout: 60), app.debugDescription)
        verifySavedRNodeEditor(app)
    }

    func testTCPPeerEditsPreservePrimaryAfterRestart() throws {
        let url = try XCTUnwrap(Bundle(for: Self.self).url(forResource: "peer", withExtension: "json"))
        let fixture = try JSONDecoder().decode(EchoFixture.self, from: Data(contentsOf: url))
        executionTimeAllowance = 600
        continueAfterFailure = false
        let app = XCUIApplication()
        app.terminate(); app.launchArguments = []; launchReady(app)
        defer { app.terminate() }
        let connections = tcpConnections(in: app)
        XCTAssertTrue(connections.waitForExistence(timeout: 60), app.debugDescription)
        connections.tap()
        let form = app.collectionViews["next-tcp-form"]
        XCTAssertTrue(form.waitForExistence(timeout: 10))
        XCTAssertTrue(app.webViews.textViews.firstMatch.waitForNonExistence(timeout: 10),
                      "The inactive page must not be accessible behind the native form")
        waitUntilLoaded(app)
        let primary = app.textFields["tcp-peer-port-peer-0"]
        reveal(primary, in: form, up: false)
        XCTAssertEqual(primary.value as? String, String(fixture.port))
        let add = app.buttons["add-tcp-peer"]
        reveal(add, in: form)
        add.tap()
        let customHost = app.textFields.matching(NSPredicate(
            format: "identifier BEGINSWITH %@ AND identifier != %@", "tcp-peer-host-", "tcp-peer-host-peer-0"
        )).firstMatch
        reveal(customHost, in: form)
        replace(customHost, with: "127.0.0.1", in: app)
        let identifier = String(customHost.identifier.dropFirst("tcp-peer-host-".count))
        let customPort = app.textFields["tcp-peer-port-" + identifier]
        reveal(customPort, in: form)
        replace(customPort, with: "45454", in: app)
        saveConnections(app, form: form)
        reveal(customPort, in: form, up: false)
        replace(customPort, with: "45455", in: app)
        let enabled = app.switches["tcp-peer-enabled-" + identifier]
        reveal(enabled, in: form)
        XCTAssertEqual(enabled.value as? String, "0")
        enabled.tap()
        saveConnections(app, form: form)
        reveal(enabled, in: form)
        enabled.tap()
        saveConnections(app, form: form)
        app.navigationBars["TCP connections"].buttons["Done"].tap()
        app.terminate()
        launchReady(app)
        XCTAssertTrue(tcpConnections(in: app).waitForExistence(timeout: 60), app.debugDescription)
        tcpConnections(in: app).tap()
        let restoredForm = app.collectionViews["next-tcp-form"]
        waitUntilLoaded(app)
        let restoredPort = app.textFields["tcp-peer-port-" + identifier]
        reveal(restoredPort, in: restoredForm)
        XCTAssertEqual(restoredPort.value as? String, "45455")
        let restoredEnabled = app.switches["tcp-peer-enabled-" + identifier]
        reveal(restoredEnabled, in: restoredForm, up: false)
        XCTAssertEqual(restoredEnabled.value as? String, "0")
        let restoredPrimary = app.textFields["tcp-peer-port-peer-0"]
        reveal(restoredPrimary, in: restoredForm, up: false)
        XCTAssertEqual(restoredPrimary.value as? String, String(fixture.port))
        app.navigationBars["TCP connections"].buttons["Done"].tap()
    }

    func testConversationSendsAndReceivesSignedLXMF() throws {
        let url = try XCTUnwrap(Bundle(for: Self.self).url(forResource: "peer", withExtension: "json"))
        let fixture = try JSONDecoder().decode(EchoFixture.self, from: Data(contentsOf: url))
        executionTimeAllowance = 900
        continueAfterFailure = false
        let app = XCUIApplication()
        app.terminate(); app.launchArguments = []; launchReady(app)
        defer { app.terminate() }
        let connections = tcpConnections(in: app)
        XCTAssertTrue(connections.waitForExistence(timeout: 60), app.debugDescription)
        // Exercise a real background/foreground transition before sending.
        // The same saved conversation must remain usable after listener resume.
        XCUIDevice.shared.press(.home)
        app.activate()
        XCTAssertTrue(tcpConnections(in: app).waitForExistence(timeout: 30), app.debugDescription)
        let web = app.webViews.firstMatch
        let composer = web.textViews.firstMatch
        XCTAssertTrue(composer.waitForExistence(timeout: 60), app.debugDescription)
        composer.tap()
        if !app.keyboards.firstMatch.waitForExistence(timeout: 3) { composer.tap() }
        requireSoftwareKeyboard(app, timeout: 5)
        // Keep typing attached to the keyboard focus already established.
        // Retargeting a WebKit field can move focus during viewport updates.
        app.typeText(fixture.message)
        let typed = web.textViews.matching(NSPredicate(format: "value == %@", fixture.message)).firstMatch
        XCTAssertTrue(typed.waitForExistence(timeout: 15), app.debugDescription)
        let send = web.buttons.matching(NSPredicate(format: "label == %@ OR label BEGINSWITH %@", "Send", "Send (")).firstMatch
        XCTAssertTrue(send.waitForExistence(timeout: 10), app.debugDescription)
        XCTAssertTrue(send.isEnabled, app.debugDescription)
        send.tap()
        XCTAssertTrue(web.staticTexts["Echo: " + fixture.message].waitForExistence(timeout: 105), app.debugDescription)
        // First retain every original real signed-message and file-export
        // assertion. The extra private dialogue then gives the listing a
        // readable conversation rather than a viewport-sized test pixel.
        verifyAttachmentExport(app)
        let dialogue = try XCTUnwrap(fixture.captureDialogue)
        XCTAssertEqual(dialogue.count, 9)
        for exchange in dialogue {
            composer.tap()
            if !app.keyboards.firstMatch.waitForExistence(timeout: 3) { composer.tap() }
            requireSoftwareKeyboard(app, timeout: 5)
            app.typeText(exchange.message)
            let draft = web.textViews.matching(NSPredicate(format: "value == %@", exchange.message)).firstMatch
            XCTAssertTrue(draft.waitForExistence(timeout: 15), app.debugDescription)
            XCTAssertTrue(send.isEnabled && send.isHittable, app.debugDescription)
            send.tap()
            XCTAssertTrue(draft.waitForNonExistence(timeout: 15), "Sending must clear the actual draft")
            XCTAssertTrue(web.staticTexts[exchange.reply].waitForExistence(timeout: 105), app.debugDescription)
        }
        let finalReply = try XCTUnwrap(dialogue.last).reply
        verifyOwnContactQR(app)
        revealConversationText(finalReply, in: app)
        retainCleanListingCapture(app, named: "Signed private conversation light")
        verifyProfilePreferences(app, reply: finalReply)
    }

    func testIncomingCallAlertsRemainOffInPersonalPreview() {
        executionTimeAllowance = 180
        continueAfterFailure = false
        let app = XCUIApplication()
        app.terminate(); app.launchArguments = []; launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 60), app.debugDescription)
        requireWebInterfaceReady(app)
        let address = ownLXMFAddress(in: app).label
        app.buttons["next-calling-menu"].tap()
        let open = app.buttons["next-call-alert-settings"]
        XCTAssertTrue(open.waitForExistence(timeout: 15), app.debugDescription)
        open.tap()
        XCTAssertTrue(app.collectionViews["next-call-alert-form"].waitForExistence(timeout: 15), app.debugDescription)
        let off = app.staticTexts.matching(NSPredicate(format: "identifier == %@ AND label == %@",
            "next-call-alert-status", "Off")).firstMatch
        XCTAssertTrue(off.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertTrue(app.staticTexts["next-call-alert-unavailable"].exists, app.debugDescription)
        let enable = app.buttons["next-call-alert-enable"]
        reveal(enable, in: app.collectionViews["next-call-alert-form"])
        XCTAssertTrue(enable.exists)
        XCTAssertFalse(enable.isEnabled, "A personal preview cannot register for Apple call pushes.")
        XCTAssertFalse(app.alerts.firstMatch.exists)
        app.navigationBars["Incoming call alerts"].buttons["Done"].tap()
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertEqual(ownLXMFAddress(in: app).label, address)
    }

    func testLocationControlsRequireExplicitRecipientsAndDefaultToForeground() {
        executionTimeAllowance = 180
        continueAfterFailure = false
        let app = XCUIApplication()
        app.terminate(); app.launchArguments = []; launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 60), app.debugDescription)
        requireWebInterfaceReady(app)
        let address = ownLXMFAddress(in: app).label
        let control = app.buttons["next-location-settings"]
        XCTAssertTrue(control.waitForExistence(timeout: 30) && control.isHittable, app.debugDescription)
        control.tap()
        XCTAssertTrue(app.navigationBars["Location sharing"].waitForExistence(timeout: 15), app.debugDescription)
        let background = app.switches["next-location-background"]
        XCTAssertTrue(background.waitForExistence(timeout: 20), app.debugDescription)
        XCTAssertEqual(background.value as? String, "0", app.debugDescription)
        let start = app.buttons["next-location-start"]
        XCTAssertTrue(start.waitForExistence(timeout: 10), app.debugDescription)
        XCTAssertFalse(start.isEnabled, "No recipient was selected; opening this screen must not start GPS or sending.")
        closeLocationSettings(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertEqual(ownLXMFAddress(in: app).label, address)
        XCTAssertTrue(app.webViews.firstMatch.waitForExistence(timeout: 20), app.debugDescription)
    }

    func testZNativeLocationUsesPrivateReticulumAndStops() throws {
        executionTimeAllowance = 240
        continueAfterFailure = false
        let file = try XCTUnwrap(Bundle(for: Self.self).url(forResource: "peer", withExtension: "json"))
        let fixture = try JSONDecoder().decode(EchoFixture.self, from: Data(contentsOf: file))
        let receipt = try XCTUnwrap(fixture.locationReceipt)
        let app = XCUIApplication()
        app.terminate()
        app.resetAuthorizationStatus(for: .location)
        app.launchArguments = []
        app.launchEnvironment["NEXT_PROBE_LOCATION_FIXTURE"] = "1"
        launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 60), app.debugDescription)
        requireWebInterfaceReady(app)
        app.buttons["next-location-settings"].tap()
        let form = app.collectionViews["next-location-form"]
        // Earlier bot tests intentionally retain their ordinary conversations.
        // Row order is by destination, so the first row may be a stopped bot.
        // Select the fixture's one named peer before requesting any location.
        // Native location controls use the saved contact alias, also verified
        // by the QR review case, rather than the peer's announce display name.
        let peerName = "Simulator Echo"
        let recipients = app.switches.matching(NSPredicate(
            format: "identifier == %@ AND label CONTAINS %@", "next-location-recipient", peerName))
        let recipient = recipients.firstMatch
        XCTAssertTrue(recipient.waitForExistence(timeout: 20), app.debugDescription)
        XCTAssertEqual(recipients.count, 1, "The private fixture recipient must be unambiguous")
        reveal(recipient, in: form)
        XCTAssertEqual(recipient.value as? String, "0")
        // A custom SwiftUI Toggle exposes both the whole label row and its
        // UISwitch. The row's midpoint is whitespace, not the switch thumb.
        let selector = recipient.switches.firstMatch
        XCTAssertTrue(selector.waitForExistence(timeout: 10), app.debugDescription)
        selector.tap()
        let selected = app.switches.matching(NSPredicate(
            format: "identifier == %@ AND label CONTAINS %@ AND value == %@",
            "next-location-recipient", peerName, "1")).firstMatch
        XCTAssertTrue(selected.waitForExistence(timeout: 15), app.debugDescription)
        let start = app.buttons["next-location-start"]
        reveal(start, in: form)
        XCTAssertTrue(start.isEnabled, app.debugDescription)
        start.tap()
        // Approve only the expected location request, after explicit Start.
        // Other permission explanations remain unapproved and fully tested.
        let system = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        let allow = system.alerts.buttons["Allow While Using App"]
        XCTAssertTrue(allow.waitForExistence(timeout: 15), system.debugDescription)
        allow.tap()
        let current = app.buttons["Stop all sharing"]
        XCTAssertTrue(current.waitForExistence(timeout: 20), app.debugDescription)
        closeLocationSettings(app)
        let web = app.webViews.firstMatch
        XCTAssertTrue(web.staticTexts["Sharing location with " + peerName].waitForExistence(timeout: 20),
                      "The real sharing banner must identify the intended private peer")
        // Receipt is created only after the private peer verifies the real
        // LXMF signature and the exact fresh synthetic CoreLocation telemetry.
        XCTAssertTrue(web.staticTexts[receipt].waitForExistence(timeout: 105), app.debugDescription)
        let stop = web.buttons["Stop sharing"].firstMatch
        XCTAssertTrue(stop.waitForExistence(timeout: 20), app.debugDescription)
        stop.tap()
        XCTAssertTrue(stop.waitForNonExistence(timeout: 20), app.debugDescription)
        app.buttons["next-location-settings"].tap()
        XCTAssertTrue(app.navigationBars["Location sharing"].waitForExistence(timeout: 15))
        XCTAssertTrue(app.switches["next-location-recipient"].firstMatch.waitForExistence(timeout: 20))
        XCTAssertFalse(app.buttons["Stop all sharing"].exists, app.debugDescription)
        closeLocationSettings(app)
        app.terminate()
        app.resetAuthorizationStatus(for: .location)
    }

    func testConversationDeletionKeepsContactAndAllowsFreshSignedReply() throws {
        executionTimeAllowance = 600
        continueAfterFailure = false
        let file = try XCTUnwrap(Bundle(for: Self.self).url(forResource: "peer", withExtension: "json"))
        let fixture = try JSONDecoder().decode(EchoFixture.self, from: Data(contentsOf: file))
        let app = XCUIApplication()
        app.terminate()
        app.launchArguments = []
        app.terminate(); launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 60), app.debugDescription)
        requireWebInterfaceReady(app)
        let ownAddress = ownLXMFAddress(in: app).label
        let web = app.webViews.firstMatch
        func sendPrivateMessage(_ text: String) -> String {
            let composer = web.textViews.firstMatch
            XCTAssertTrue(composer.waitForExistence(timeout: 60), app.debugDescription)
            composer.tap()
            if !app.keyboards.firstMatch.waitForExistence(timeout: 3) { composer.tap() }
            XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 5), app.debugDescription)
            app.typeText(text)
            let typed = web.textViews.matching(NSPredicate(format: "value == %@", text)).firstMatch
            XCTAssertTrue(typed.waitForExistence(timeout: 15), app.debugDescription)
            // Finish the real keyboard interaction before asking WebKit for
            // the send target. The failure recording retained the unsent text
            // after a tap during keyboard/composer layout changes.
            let keyboardDone = app.toolbars.buttons["Done"].firstMatch
            if keyboardDone.exists && keyboardDone.isHittable {
                keyboardDone.tap()
                XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10), app.debugDescription)
            }
            let send = web.buttons.matching(NSPredicate(format: "label == %@ OR label BEGINSWITH %@", "Send", "Send (")).firstMatch
            XCTAssertTrue(send.waitForExistence(timeout: 10) && send.isEnabled && send.isHittable, app.debugDescription)
            send.tap()
            XCTAssertTrue(typed.waitForNonExistence(timeout: 15), "Sending must clear the actual composer before waiting for the signed reply")
            let reply = "Echo: " + text
            XCTAssertTrue(web.staticTexts[reply].waitForExistence(timeout: 105), app.debugDescription)
            return reply
        }
        let deletedReply = sendPrivateMessage(try XCTUnwrap(fixture.deleteMessage))
        // The chat back button is visible on both layouts; the sidebar
        // Messages item is a Link and may be collapsed on a phone.
        let back = web.buttons["arrow-left"].firstMatch
        XCTAssertTrue(back.waitForExistence(timeout: 15), app.debugDescription)
        back.tap()
        // A verified peer announce can refresh the conversation's display
        // name independently of its saved phonebook label. Identify this
        // exact conversation by its freshly verified, nonce-bearing reply.
        let conversation = web.staticTexts[deletedReply].firstMatch
        XCTAssertTrue(conversation.waitForExistence(timeout: 15), app.debugDescription)
        // Use the real selection control on both layouts. A phone long press
        // selects a row; the same explicit control is available on iPad.
        let selection = web.buttons.matching(NSPredicate(format: "label == %@ OR label == %@",
            "Selection mode", "checkbox-multiple-marked-outline")).firstMatch
        XCTAssertTrue(selection.waitForExistence(timeout: 10), app.debugDescription)
        selection.tap()
        XCTAssertTrue(web.staticTexts["0 selected"].waitForExistence(timeout: 10), app.debugDescription)
        // Bot checks intentionally preserve their ordinary conversation history.
        // The original iPad recording therefore has two rows: selecting all is
        // wrong even in this disposable profile. Scope the real row checkbox
        // to this exact signed, nonce-bearing preview instead of its position.
        let preserveBotPreview = web.staticTexts["Native iOS bot reply"].firstMatch.exists
        let matchingRows = web.otherElements.containing(.staticText, identifier: deletedReply)
            .allElementsBoundByIndex.filter { $0.switches.count == 1 }
        XCTAssertEqual(matchingRows.count, 1, app.debugDescription)
        let row = try XCTUnwrap(matchingRows.first)
        let selectConversation = row.switches.firstMatch
        XCTAssertTrue(selectConversation.exists && selectConversation.isHittable, app.debugDescription)
        selectConversation.tap()
        XCTAssertTrue(web.staticTexts["1 selected"].waitForExistence(timeout: 10), app.debugDescription)
        let delete = web.buttons["Delete"].firstMatch
        XCTAssertTrue(delete.waitForExistence(timeout: 10), app.debugDescription)
        delete.tap()
        let question = web.staticTexts["Delete these conversations? All messages will be lost."]
        XCTAssertTrue(question.waitForExistence(timeout: 10), app.debugDescription)
        tapSettledWebButton(web.buttons["Confirm"].firstMatch, in: web, app: app)
        // The modal hides the underlying row from accessibility before the
        // delete action completes. Require its dismissal and the actual
        // server-acknowledged success notice before terminating the app.
        XCTAssertTrue(question.waitForNonExistence(timeout: 15), app.debugDescription)
        XCTAssertTrue(web.staticTexts["Conversations deleted"].waitForExistence(timeout: 10), app.debugDescription)
        XCTAssertTrue(conversation.waitForNonExistence(timeout: 15), app.debugDescription)
        if preserveBotPreview {
            XCTAssertTrue(web.staticTexts["Native iOS bot reply"].firstMatch.exists,
                "Deleting the selected test conversation must preserve unrelated bot history")
        }
        app.terminate()
        launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 60), app.debugDescription)
        requireWebInterfaceReady(app)
        XCTAssertEqual(ownLXMFAddress(in: app).label, ownAddress)
        XCTAssertTrue(web.textViews.firstMatch.waitForExistence(timeout: 60), app.debugDescription)
        XCTAssertTrue(web.staticTexts[deletedReply].waitForNonExistence(timeout: 15), app.debugDescription)
        // The actual send API requires the saved contact after history was
        // removed. A fresh signed reply proves the contact remains usable.
        let freshReply = sendPrivateMessage(try XCTUnwrap(fixture.freshMessage))
        XCTAssertTrue(web.staticTexts[deletedReply].waitForNonExistence(timeout: 15), app.debugDescription)
        app.terminate()
        launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 60), app.debugDescription)
        requireWebInterfaceReady(app)
        XCTAssertEqual(ownLXMFAddress(in: app).label, ownAddress)
        XCTAssertTrue(web.staticTexts[freshReply].waitForExistence(timeout: 60), app.debugDescription)
        XCTAssertTrue(web.staticTexts[deletedReply].waitForNonExistence(timeout: 15), app.debugDescription)
    }

    private func verifySIPDraftFieldsWithoutSaving(_ app: XCUIApplication) {
        app.buttons["next-calling-menu"].tap()
        let open = app.buttons["next-sip-settings"]
        XCTAssertTrue(open.waitForExistence(timeout: 10)); open.tap()
        let form = app.collectionViews["next-sip-form"]
        XCTAssertTrue(form.waitForExistence(timeout: 15))
        let entries = [("next-sip-label", "Private SIP test"), ("next-sip-extension", "9001"),
                       ("next-sip-host", "example.invalid"), ("next-sip-port", "55162")]
        for (identifier, value) in entries {
            let field = app.textFields[identifier]
            reveal(field, in: form)
            replace(field, with: value, in: app)
        }
        // replace() has already used the real Done typing action for the
        // final field. Require dismissal without tapping a vanished accessory.
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10))
        // SwiftUI can virtualize earlier rows. Reveal each actual field before
        // requiring its complete retained value; do not mistake off-screen
        // accessibility for lost input.
        for (identifier, expected) in entries {
            let field = app.textFields[identifier]
            reveal(field, in: form, up: false)
            XCTAssertEqual(field.value as? String, expected)
        }
        let save = app.buttons["next-sip-save"]
        reveal(save, in: form)
        XCTAssertFalse(save.isEnabled, "A new account still needs its password")
        let show = app.switches["Show password"]
        reveal(show, in: form, up: false)
        XCTAssertEqual(show.value as? String, "0")
        // SwiftUI exposes a labeled row around the actual UISwitch. Its
        // inferred row activation can leave the switch unchanged; operate
        // the visible control and require the real binding to change first.
        let nativeSwitch = show.switches.firstMatch
        let control = nativeSwitch.exists ? nativeSwitch : show
        XCTAssertTrue(control.isEnabled && control.isHittable, app.debugDescription)
        control.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
        let shown = app.switches.matching(NSPredicate(
            format: "label == %@ AND value == %@", "Show password", "1"
        )).firstMatch
        XCTAssertTrue(shown.waitForExistence(timeout: 10), app.debugDescription)
        XCTAssertEqual(show.value as? String, "1")
        let password = app.textFields["next-sip-password"]
        reveal(password, in: form, up: false)
        replace(password, with: "fixture-only", in: app)
        XCTAssertEqual(password.value as? String, "fixture-only")
        reveal(save, in: form)
        XCTAssertFalse(save.isEnabled, "Even a complete draft must not save credentials or connect in the isolated profile")
        // No Save or Call action: an invalid test provider must receive nothing.
        app.navigationBars["SIP accounts"].buttons["Done"].tap()
        XCTAssertTrue(app.buttons["next-calling-menu"].waitForExistence(timeout: 15))
    }

    private func verifyReticulumCallingOff(_ app: XCUIApplication) {
        app.buttons["next-calling-menu"].tap()
        XCTAssertTrue(app.buttons["next-sip-settings"].waitForExistence(timeout: 10))
        app.buttons["next-reticulum-calling"].tap()
        let form = app.collectionViews["next-voice-form"]
        XCTAssertTrue(form.waitForExistence(timeout: 15), app.debugDescription)
        let off = app.staticTexts.matching(NSPredicate(format: "identifier == %@ AND label == %@", "next-voice-status", "Reticulum calling off")).firstMatch
        XCTAssertTrue(off.waitForExistence(timeout: 15), app.debugDescription)
        let enabled = app.switches["next-voice-enabled"]
        XCTAssertEqual(enabled.value as? String, "0")
        let target = app.textFields["next-voice-target"]
        reveal(target, in: form)
        replace(target, with: String(repeating: "a", count: 32), in: app)
        XCTAssertFalse(app.buttons["next-voice-call"].isEnabled)
        app.navigationBars["Reticulum calling"].buttons["Done"].tap()
    }

    private func verifyMailboxSettings(_ app: XCUIApplication) {
        let mailbox = app.buttons["next-mailbox-settings"]
        XCTAssertTrue(mailbox.waitForExistence(timeout: 15), app.debugDescription)
        // XCTest can subtract fractional screen coordinates as
        // 43.99999999999997 for an exact 44-point frame.
        let minimumTouch = 44.0 - 0.001
        XCTAssertGreaterThanOrEqual(mailbox.frame.width, minimumTouch)
        XCTAssertGreaterThanOrEqual(mailbox.frame.height, minimumTouch)
        let qr = app.buttons["show-my-contact-qr"]
        XCTAssertGreaterThanOrEqual(qr.frame.width, minimumTouch)
        XCTAssertGreaterThanOrEqual(qr.frame.height, minimumTouch)
        // Wait for the actual native header geometry to settle. The retained
        // large-phone run sent its inferred tap into the embedded page below.
        tapSettledButton(mailbox, in: app, app: app, native: true, explicitCenter: true)
        let form = app.collectionViews["next-mailbox-form"]
        XCTAssertTrue(form.waitForExistence(timeout: 15), app.debugDescription)
        let off = app.staticTexts.matching(NSPredicate(format: "identifier == %@ AND label == %@", "next-mailbox-status", "Off")).firstMatch
        XCTAssertTrue(off.waitForExistence(timeout: 15), app.debugDescription)
        let fallback = app.switches["next-mailbox-fallback"]
        XCTAssertEqual(fallback.value as? String, "0")
        XCTAssertTrue(fallback.isEnabled)
        XCTAssertTrue(fallback.isHittable)
        // XCTest chose the rounded corner (310,468) for a 309,467,61,28
        // switch frame. Target its center; retain the exact value assertion.
        fallback.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
        let enabledFallback = app.switches.matching(NSPredicate(
            format: "identifier == %@ AND value == %@", "next-mailbox-fallback", "1"
        )).firstMatch
        XCTAssertTrue(enabledFallback.waitForExistence(timeout: 5), app.debugDescription)
        XCTAssertEqual(fallback.value as? String, "1")
        let field = app.textFields["next-mailbox-address"]
        replace(field, with: "not-a-propagation-address", in: app)
        XCTAssertFalse(app.buttons["next-mailbox-save"].isEnabled)
        XCTAssertFalse(app.buttons["next-mailbox-sync"].isEnabled)
        // Dismiss the invalid unsaved draft. It must never select a relay.
        XCTAssertFalse(app.alerts.firstMatch.exists)
        let mailboxDone = app.navigationBars["Offline mailbox"].buttons["Done"]
        XCTAssertTrue(mailboxDone.isEnabled, "A background read must not disable Done")
        XCTAssertTrue(mailboxDone.isHittable)
        mailboxDone.tap()
        let mailboxDismissed = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"), object: form)
        XCTAssertEqual(XCTWaiter.wait(for: [mailboxDismissed], timeout: 10), .completed, app.debugDescription)
        XCTAssertTrue(tcpConnections(in: app).isHittable)
        XCTAssertTrue(app.buttons["next-mailbox-settings"].isHittable)
        tapSettledButton(mailbox, in: app, app: app, native: true, explicitCenter: true)
        XCTAssertTrue(off.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertEqual(app.switches["next-mailbox-fallback"].value as? String, "0")
        XCTAssertFalse(app.buttons["next-mailbox-sync"].isEnabled)
        app.navigationBars["Offline mailbox"].buttons["Done"].tap()
    }

    private func openOptionalMailbox(_ app: XCUIApplication) -> XCUIElement {
        let mailbox = app.buttons["next-mailbox-settings"]
        XCTAssertTrue(mailbox.waitForExistence(timeout: 15), app.debugDescription)
        tapSettledButton(mailbox, in: app, app: app, native: true, explicitCenter: true)
        let form = app.collectionViews["next-mailbox-form"]
        XCTAssertTrue(form.waitForExistence(timeout: 15), app.debugDescription)
        return form
    }

    private func verifyMailboxReceivingSettings(_ app: XCUIApplication) {
        let form = openOptionalMailbox(app)
        let receiving = app.buttons["next-push-settings"]
        reveal(receiving, in: form)
        receiving.tap()
        XCTAssertTrue(app.collectionViews["next-push-form"].waitForExistence(timeout: 15), app.debugDescription)
        let receivingOff = app.staticTexts.matching(NSPredicate(
            format: "identifier == %@ AND label == %@", "next-push-status", "Off"
        )).firstMatch
        XCTAssertTrue(receivingOff.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertTrue(app.staticTexts["next-push-unavailable"].exists)
        XCTAssertFalse(app.buttons["next-push-enable"].isEnabled)
        XCTAssertFalse(app.alerts.firstMatch.exists, "Opening optional settings must not request Apple permission")
        app.navigationBars["Mailbox push alerts"].buttons["Done"].tap()
        XCTAssertTrue(app.collectionViews["next-push-form"].waitForNonExistence(timeout: 15), app.debugDescription)
        XCTAssertTrue(app.navigationBars["Offline mailbox"].buttons["Done"].isHittable, app.debugDescription)
        app.navigationBars["Offline mailbox"].buttons["Done"].tap()
    }

    private func verifyRecipientMailboxAlertSettings(_ app: XCUIApplication) {
        let form = openOptionalMailbox(app)
        let recipients = app.buttons["next-recipient-alerts"]
        reveal(recipients, in: form)
        recipients.tap()
        let recipientForm = app.collectionViews["next-recipient-alert-form"]
        XCTAssertTrue(recipientForm.waitForExistence(timeout: 15), app.debugDescription)
        let routeOff = app.staticTexts.matching(NSPredicate(
            format: "identifier == %@ AND label == %@", "next-recipient-alert-status", "Off"
        )).firstMatch
        XCTAssertTrue(routeOff.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertFalse(app.buttons["next-recipient-alert-save"].isEnabled)
        for (identifier, value) in [
            ("next-recipient-alert-provider", "https://alerts.example.invalid"),
            ("next-recipient-alert-audience", "private simulator test"),
            ("next-recipient-alert-relay", String(repeating: "b", count: 32))
        ] {
            let field = app.textFields[identifier]
            reveal(field, in: recipientForm)
            replace(field, with: value, in: app)
        }
        let save = app.buttons["next-recipient-alert-save"]
        reveal(save, in: recipientForm)
        XCTAssertTrue(save.isEnabled, app.debugDescription)
        save.tap()
        let saved = app.staticTexts.matching(NSPredicate(
            format: "identifier == %@ AND label == %@", "next-recipient-alert-status", "Recipient alerts saved"
        )).firstMatch
        reveal(saved, in: recipientForm, up: false)
        XCTAssertTrue(saved.waitForExistence(timeout: 15), app.debugDescription)
        let remove = app.buttons["next-recipient-alert-remove"]
        reveal(remove, in: recipientForm)
        XCTAssertTrue(remove.isEnabled, app.debugDescription)
        remove.tap()
        reveal(routeOff, in: recipientForm, up: false)
        XCTAssertTrue(routeOff.waitForExistence(timeout: 15), app.debugDescription)
        app.navigationBars["Recipient alerts"].buttons["Done"].tap()
        app.navigationBars["Offline mailbox"].buttons["Done"].tap()
    }

    private func waitForNativeTheme(_ theme: String, in app: XCUIApplication) {
        // Evaluate identifier and value together in XCTest's remote query.
        // A KVC polling expectation can time out while taking a full WebKit
        // snapshot even when the native header already has the saved value.
        let header = app.staticTexts.matching(NSPredicate(
            format: "identifier == %@ AND value == %@", "next-native-brand", theme
        )).firstMatch
        XCTAssertTrue(header.waitForExistence(timeout: 60), app.debugDescription)
    }

    private func verifyMeshCoreSettings(_ app: XCUIApplication) {
        let button = app.buttons["next-meshcore-settings"]
        XCTAssertTrue(button.exists)
        button.tap()
        let web = app.webViews.firstMatch
        // This native route starts a fresh WebKit document. Keep the actual
        // MeshCore heading assertion, with the same bounded startup allowance
        // as the initial interface instead of treating a cold load as a tap.
        XCTAssertTrue(web.staticTexts["MeshCore settings"].waitForExistence(timeout: 75), app.debugDescription)
        XCTAssertTrue(web.staticTexts["Disconnected"].waitForExistence(timeout: 10), app.debugDescription)
        // Viewing an unconfigured radio must not request Bluetooth or transmit.
        XCTAssertFalse(app.alerts.firstMatch.exists, app.debugDescription)
        button.tap()
        requireWebInterfaceReady(app)
        XCTAssertTrue(web.textViews.firstMatch.waitForExistence(timeout: 20), app.debugDescription)
    }

    private func verifyRNodeEditor(_ app: XCUIApplication) {
        // Settle the native toolbar and let any system banner clear first.
        // Send one real tap; retain the existing sheet and saved-value waits.
        tapSettledButton(app.buttons["next-rnode-settings"], in: app, app: app, native: true)
        let form = app.collectionViews["next-rnode-form"]
        XCTAssertTrue(form.waitForExistence(timeout: 15), app.debugDescription)
        let status = app.staticTexts["next-rnode-status"]
        XCTAssertEqual(status.label, "Off")
        XCTAssertEqual(app.switches["next-rnode-enabled"].value as? String, "0")
        let transport = app.segmentedControls["next-rnode-transport"]
        transport.buttons["Wi-Fi"].tap()
        let endpoint = app.textFields["next-rnode-endpoint"]
        XCTAssertTrue(endpoint.waitForExistence(timeout: 10))
        replace(endpoint, with: "127.0.0.1", in: app)
        let frequency = app.textFields["next-rnode-frequency"]
        reveal(frequency, in: form); replace(frequency, with: "915", in: app)
        let bandwidth = app.textFields["next-rnode-bandwidth"]
        reveal(bandwidth, in: form); replace(bandwidth, with: "250", in: app)
        XCTAssertEqual(endpoint.value as? String, "127.0.0.1")
        XCTAssertEqual(frequency.value as? String, "915")
        // The shared typing helper already dismissed the actual keyboard.
        // Check its absence before Save rather than tapping that accessory twice.
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10), app.debugDescription)
        // Save belongs to the fixed navigation bar, not the scrolling Form.
        // Require its actual visible toolbar control; scrolling the form cannot
        // move a toolbar button below the bar's own bottom edge.
        let save = app.navigationBars["RNode"].buttons["next-rnode-save"]
        XCTAssertTrue(save.waitForExistence(timeout: 10) && save.isHittable, app.debugDescription)
        XCTAssertTrue(save.isEnabled)
        save.tap()
        XCTAssertTrue(app.staticTexts["RNode settings saved"].waitForExistence(timeout: 10), app.debugDescription)
        // Saved disabled radio profiles must never trigger Bluetooth or RF.
        XCTAssertEqual(app.switches["next-rnode-enabled"].value as? String, "0")
        app.navigationBars["RNode"].buttons["Done"].tap()
        XCTAssertTrue(tcpConnections(in: app).exists)
    }

    private func verifySavedRNodeEditor(_ app: XCUIApplication) {
        // Settle the native toolbar and let any system banner clear first.
        // Send one real tap; retain the existing sheet and saved-value waits.
        tapSettledButton(app.buttons["next-rnode-settings"], in: app, app: app, native: true)
        let endpoint = app.textFields["next-rnode-endpoint"]
        XCTAssertTrue(endpoint.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertEqual(endpoint.value as? String, "127.0.0.1")
        XCTAssertEqual(app.textFields["next-rnode-frequency"].value as? String, "915")
        XCTAssertEqual(app.textFields["next-rnode-bandwidth"].value as? String, "250")
        XCTAssertEqual(app.switches["next-rnode-enabled"].value as? String, "0")
        app.navigationBars["RNode"].buttons["Done"].tap()
    }

    private func verifyMessageAlertSettings(_ app: XCUIApplication) {
        tapSettledButton(app.buttons["next-message-alerts"], in: app, app: app, native: true)
        let navigation = app.navigationBars["Message alerts"]
        XCTAssertTrue(navigation.waitForExistence(timeout: 10), app.debugDescription)
        XCTAssertTrue(app.buttons["Allow message alerts"].exists || app.buttons["Open neXt settings"].exists)
        let limit = app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH %@", "iOS may pause neXt")).firstMatch
        XCTAssertTrue(limit.exists, app.debugDescription)
        navigation.buttons["Done"].tap()
        XCTAssertTrue(navigation.waitForNonExistence(timeout: 10), app.debugDescription)
        XCTAssertTrue(tcpConnections(in: app).exists)
        tapSettledButton(app.buttons["next-message-alerts"], in: app, app: app, native: true)
        let checkup = app.buttons["next-open-permission-checkup"]
        reveal(checkup, in: app.collectionViews.firstMatch)
        checkup.tap()
        verifyPermissionSteps(app)
        XCTAssertTrue(tcpConnections(in: app).exists)
    }

    func testRecipientCallAlertsRequireExplicitSaveAndCanBeRemoved() {
        // The retained iPad result completed every assertion in 261 seconds,
        // but XCTest had already expired the four-minute case budget. Keep
        // the full save/remove/identity journey and the bounded default used
        // by the harness, including cold system-notice/accessibility delays.
        executionTimeAllowance = 600
        continueAfterFailure = false
        let app = XCUIApplication()
        app.terminate(); app.launchArguments = []; launchReady(app)
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 60), app.debugDescription)
        requireWebInterfaceReady(app)
        let address = ownLXMFAddress(in: app).label
        app.buttons["next-calling-menu"].tap()
        let open = app.buttons["next-recipient-call-alert-settings"]
        XCTAssertTrue(open.waitForExistence(timeout: 15), app.debugDescription)
        open.tap()
        let form = app.collectionViews["next-recipient-call-alert-form"]
        XCTAssertTrue(form.waitForExistence(timeout: 15), app.debugDescription)
        let status = app.staticTexts.matching(NSPredicate(format: "identifier == %@ AND label == %@",
            "next-recipient-call-alert-status", "Off")).firstMatch
        XCTAssertTrue(status.waitForExistence(timeout: 20), app.debugDescription)
        let save = app.buttons["next-recipient-call-alert-save"]
        XCTAssertFalse(save.isEnabled)
        let provider = app.textFields["next-recipient-call-alert-provider"]
        reveal(provider, in: form); replace(provider, with: "https://example.invalid", in: app)
        let audience = app.textFields["next-recipient-call-alert-audience"]
        reveal(audience, in: form); replace(audience, with: "private-calls", in: app)
        // replace() already taps the real Done typing control and verifies
        // keyboard dismissal. Do not require its focus-only button a second
        // time after focus has intentionally been removed.
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 5), app.debugDescription)
        XCTAssertEqual(provider.value as? String, "https://example.invalid")
        XCTAssertEqual(audience.value as? String, "private-calls")
        reveal(save, in: form)
        XCTAssertTrue(save.isEnabled, app.debugDescription)
        save.tap()
        let saved = app.staticTexts["Recipient call alerts saved."]
        // Form rows are virtualized on iPad. The actual saved state was visible
        // above, while the confirmation row remained below the sheet's bounds.
        reveal(saved, in: form)
        XCTAssertTrue(saved.waitForExistence(timeout: 20), app.debugDescription)
        let remove = app.buttons["next-recipient-call-alert-remove"]
        reveal(remove, in: form); XCTAssertTrue(remove.isEnabled)
        remove.tap()
        let removed = app.staticTexts["Recipient call alerts removed."]
        reveal(removed, in: form)
        XCTAssertTrue(removed.waitForExistence(timeout: 20), app.debugDescription)
        reveal(status, in: form, up: false)
        XCTAssertTrue(status.waitForExistence(timeout: 10), app.debugDescription)
        app.navigationBars["Recipient call alerts"].buttons["Done"].tap()
        XCTAssertTrue(ownLXMFAddress(in: app).waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertEqual(ownLXMFAddress(in: app).label, address)
    }

    func testSetupPermissionCheckupDoesNotRequestOptionalAccess() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.terminate()
        app.resetAuthorizationStatus(for: .location)
        app.launchArguments = ["--review-setup-permissions"]
        app.launch()
        let review = app.buttons["next-setup-permission-checkup"]
        XCTAssertTrue(review.waitForExistence(timeout: 30), app.debugDescription)
        review.tap()
        verifyPermissionSteps(app)
        XCTAssertTrue(review.exists, app.debugDescription)
        app.terminate()
    }

    private func verifyPermissionSteps(_ app: XCUIApplication) {
        let guide = app.navigationBars["Permission checkup"]
        XCTAssertTrue(guide.waitForExistence(timeout: 10), app.debugDescription)
        for index in 1...8 {
            XCTAssertEqual(app.staticTexts["next-permission-step"].label, "Step \(index) of 8")
            // Reviewing explanations must not request access, scan or connect.
            XCTAssertFalse(app.alerts.firstMatch.exists, app.debugDescription)
            if index < 8 { app.buttons["Next"].tap() }
        }
        app.buttons["Finish checkup"].tap()
        XCTAssertTrue(guide.waitForNonExistence(timeout: 10), app.debugDescription)
    }

    private func verifyAttachmentExport(_ app: XCUIApplication) {
        let web = app.webViews.firstMatch
        let files = web.buttons.matching(NSPredicate(format: "label CONTAINS %@", "next-test.txt"))
        let composer = web.textViews.firstMatch
        let sharing = web.buttons.matching(NSPredicate(format: "label CONTAINS %@", "Share my location once")).firstMatch
        XCTAssertTrue(composer.waitForExistence(timeout: 20) && sharing.exists, app.debugDescription)
        var visibleFile: XCUIElement?
        for _ in 0..<8 {
            // WebKit exposes overscanned rows as hittable even behind sticky
            // controls. Require a whole button inside the actual chat viewport.
            let top = sharing.frame.maxY + 12
            let bottom = composer.frame.minY - 12
            visibleFile = files.allElementsBoundByIndex.reversed().first { element in
                let frame = element.frame
                return element.isHittable && frame.height > 0 && frame.minY >= top && frame.maxY <= bottom
            }
            if visibleFile != nil { break }
            XCTAssertGreaterThan(bottom - top, 80, app.debugDescription)
            let origin = app.coordinate(withNormalizedOffset: CGVector(dx: 0, dy: 0))
            let start = origin.withOffset(CGVector(dx: composer.frame.midX, dy: bottom - 12))
            let end = origin.withOffset(CGVector(dx: composer.frame.midX, dy: max(top + 20, bottom - 180)))
            start.press(forDuration: 0.05, thenDragTo: end)
        }
        XCTAssertNotNil(visibleFile, app.debugDescription)
        visibleFile?.tap()
        let name = app.staticTexts["export-attachment-name"]
        XCTAssertTrue(name.waitForExistence(timeout: 30), app.debugDescription)
        XCTAssertEqual(name.label, "next-test.txt")
        XCTAssertTrue(app.buttons["share-attachment"].exists)
        app.navigationBars["Attachment"].buttons["Done"].tap()
        XCTAssertTrue(tcpConnections(in: app).exists)
    }

    private func verifyProfilePreferences(_ app: XCUIApplication, reply: String) {
        let ownAddress = ownLXMFAddress(in: app).label
        let web = app.webViews.firstMatch
        let settings = web.buttons["Settings"].firstMatch
        XCTAssertTrue(settings.waitForExistence(timeout: 15), app.debugDescription)
        tapSettledWebButton(settings, in: web, app: app)
        let name = web.textFields["Display Name"]
        XCTAssertTrue(name.waitForExistence(timeout: 15), app.debugDescription)
        name.tap()
        // The iPad recording shows hardware Command-A leaving the caret at
        // the start of a WebKit field. Use the visible iOS edit menu instead.
        name.press(forDuration: 1.2)
        let selectAll = app.descendants(matching: .any).matching(NSPredicate(
            format: "label == %@ AND (elementType == %d OR elementType == %d)",
            "Select All", Int(XCUIElement.ElementType.button.rawValue),
            Int(XCUIElement.ElementType.menuItem.rawValue)
        )).firstMatch
        XCTAssertTrue(selectAll.waitForExistence(timeout: 10), app.debugDescription)
        // The failure recording shows this menu remaining visible while
        // XCTest repeatedly stalls resolving MenuItem.tap(). Use the visible
        // element's current frame, without a second accessibility resolution.
        let menuFrame = selectAll.frame
        let appFrame = app.frame
        XCTAssertGreaterThan(menuFrame.width, 0)
        XCTAssertGreaterThan(menuFrame.height, 0)
        XCTAssertTrue(appFrame.contains(menuFrame), app.debugDescription)
        app.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(
            dx: menuFrame.midX - appFrame.minX,
            dy: menuFrame.midY - appFrame.minY
        )).tap()
        // Type into the current keyboard focus, without retargeting the field
        // after the menu has selected its contents.
        app.typeText(XCUIKeyboardKey.delete.rawValue)
        let cleared = name.value as? String ?? ""
        XCTAssertTrue(cleared.isEmpty || cleared == "Display Name", app.debugDescription)
        // The field is now empty, so retargeting it cannot disturb a
        // selection. Keep the keyboard event attached to the intended input
        // and wait for WebKit's settled accessibility value before comparing.
        name.typeText("Simulator profile")
        let completeName = web.textFields.matching(NSPredicate(
            format: "placeholderValue == %@ AND value == %@", "Display Name", "Simulator profile"
        )).firstMatch
        XCTAssertTrue(completeName.waitForExistence(timeout: 30), app.debugDescription)
        XCTAssertEqual(name.value as? String, "Simulator profile", app.debugDescription)
        tapSettledWebButton(settings, in: web, app: app)
        // Allow the released UI's 600 ms debounce to finish. The saved name
        // is asserted after terminating and reopening the app below, rather
        // than depending on a short-lived toast being exposed to XCTest.
        Thread.sleep(forTimeInterval: 1)
        let dark = web.descendants(matching: .any).matching(NSPredicate(format: "label == %@", "weather-night Dark Theme")).firstMatch
        revealWebButton(dark, in: web)
        dark.tap()
        // Stop at the native header instead of asking WebKit to resolve every
        // Settings element for each polling sample. Large web accessibility
        // snapshots can exceed the wait even after the theme has applied.
        waitForNativeTheme("dark", in: app)
        app.terminate()
        launchReady(app)
        XCTAssertTrue(tcpConnections(in: app).waitForExistence(timeout: 60), app.debugDescription)
        requireWebInterfaceReady(app)
        XCTAssertEqual(ownLXMFAddress(in: app).label, ownAddress)
        XCTAssertTrue(web.staticTexts[reply].waitForExistence(timeout: 60), app.debugDescription)
        waitForNativeTheme("dark", in: app)
        revealConversationText(reply, in: app)
        retainCleanListingCapture(app, named: "Signed private conversation dark after restart")
        tapSettledWebButton(settings, in: web, app: app)
        XCTAssertTrue(name.waitForExistence(timeout: 15))
        let restoredName = XCTNSPredicateExpectation(predicate: NSPredicate(format: "value == %@", "Simulator profile"), object: name)
        XCTAssertEqual(XCTWaiter.wait(for: [restoredName], timeout: 15), .completed, app.debugDescription)
        let light = web.descendants(matching: .any).matching(NSPredicate(format: "label == %@", "weather-sunny Light Theme")).firstMatch
        revealWebButton(light, in: web)
        light.tap()
        waitForNativeTheme("light", in: app)
    }

    private func tapSettledWebButton(_ button: XCUIElement, in web: XCUIElement, app: XCUIApplication) {
        tapSettledButton(button, in: web, app: app)
    }

    private func tapSettledButton(_ button: XCUIElement, in container: XCUIElement, app: XCUIApplication, native: Bool = false, explicitCenter: Bool = false) {
        XCTAssertTrue(button.waitForExistence(timeout: 15), app.debugDescription)
        // A cold WebKit page can expose the button before the native header's
        // final geometry settles. Keep the real one-tap navigation assertion,
        // but use a stable, wholly visible frame rather than a stale AX point.
        var previous = CGRect.zero
        var stableSamples = 0
        var target: CGRect?
        // A WebKit accessibility round trip can itself take longer than
        // ten seconds on a busy runner. Sample only the frame until stable,
        // then resolve hit testing and the containing views once. Retain all
        // four matching samples and the real one-tap navigation below.
        let deadline = Date().addingTimeInterval(60)
        // A fresh simulator can announce Apple Intelligence while this toolbar
        // is open. App-only hit testing ignores that SpringBoard banner. Wait
        // for it to uncover the control, rather than tapping the banner or
        // retrying a failed navigation. Do not change notification permissions.
        let banner: XCUIElement? = native ? XCUIApplication(bundleIdentifier: "com.apple.springboard")
            .descendants(matching: .any).matching(identifier: "NotificationShortLookView").firstMatch : nil
        let intelligenceReady = native ? XCUIApplication(bundleIdentifier: "com.apple.springboard")
            .staticTexts["Ready for Apple Intelligence"].firstMatch : nil
        while Date() < deadline {
            // The retained large-phone recording shows this one-time Settings
            // banner while WebKit field snapshots stall. Dismiss only that
            // visible system interruption with its normal upward gesture,
            // before querying the field again. App alerts remain untouched.
            if let intelligenceReady, intelligenceReady.exists, intelligenceReady.isHittable {
                let system = XCUIApplication(bundleIdentifier: "com.apple.springboard")
                intelligenceReady.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5))
                    .press(forDuration: 0.05,
                           thenDragTo: system.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.005)),
                           withVelocity: .fast, thenHoldForDuration: 0.05)
                let dismissed = XCTNSPredicateExpectation(
                    predicate: NSPredicate(format: "exists == false OR hittable == false"), object: intelligenceReady)
                XCTAssertEqual(XCTWaiter.wait(for: [dismissed], timeout: 10), .completed,
                               "The known system banner must be visibly dismissed without opening Settings")
                stableSamples = 0; previous = .zero
                continue
            }
            let frame = button.frame.integral
            if let banner, banner.exists, banner.frame.intersects(frame) {
                stableSamples = 0; previous = .zero
                Thread.sleep(forTimeInterval: 0.15)
                continue
            }
            if frame.width > 0 && frame.height > 0 {
                stableSamples = frame == previous ? stableSamples + 1 : 0
                previous = frame
                if stableSamples >= 3 && button.isHittable &&
                    container.frame.contains(frame) && app.frame.contains(frame) {
                    target = frame
                    break
                }
            } else { stableSamples = 0 }
            Thread.sleep(forTimeInterval: 0.15)
        }
        XCTAssertNotNil(target, app.debugDescription)
        guard let frame = target else { return }
        if explicitCenter {
            // Retained recordings show inferred activation staying on export
            // or entering the sidebar's hold-to-reorder mode. Send one short
            // press to the verified center; all resulting screen assertions stay.
            button.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5))
                .press(forDuration: 0.1)
            return
        }
        if native {
            // The retained iPad recording shows a short center press
            // highlighting the bell without invoking its action. Its callers
            // now choose XCTest's normal button tap, as the QR journey does.
            // Send one activation only; every real sheet/import assertion stays.
            button.tap()
            return
        }
        // Use the verified frame already captured above. An element-relative
        // coordinate re-queries WebKit accessibility during event synthesis;
        // the retained compact-phone recording stalled there without opening
        // More. The app-relative point still targets this same visible control.
        let origin = app.frame.origin
        app.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(
            dx: frame.midX - origin.x, dy: frame.midY - origin.y
        )).tap()
    }

    private func retainScreen(_ name: String) {
        // XCTest left its video attachment pending after the keyboard timeout.
        // Keep an actual screen image as well as AX snapshots in this disposable
        // simulator; these contain only the synthetic test profile.
        let image = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        image.name = name
        image.lifetime = .keepAlways
        add(image)
    }

    private func requireSoftwareKeyboard(_ app: XCUIApplication, timeout: TimeInterval) {
        // iPadOS can retain its collapsed assistant bar after native file export
        // or Done. Expand that visible system control before requiring real
        // keyboard focus; never substitute direct value injection for typing.
        if !app.keyboards.firstMatch.waitForExistence(timeout: 2) {
            let assistant = app.otherElements["inputAssistantView"].firstMatch
            let keyboard = assistant.buttons["Keyboard"].firstMatch
            if keyboard.exists && keyboard.isHittable {
                tapSettledButton(keyboard, in: app, app: app, native: true)
                let show = app.buttons.matching(NSPredicate(format: "label == %@ OR label == %@",
                    "Show Keyboard", "Show keyboard")).firstMatch
                if show.waitForExistence(timeout: 2) && show.isHittable { show.tap() }
            }
        }
        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: timeout), app.debugDescription)
    }

    private func expandMore(_ more: XCUIElement, in web: XCUIElement, app: XCUIApplication) {
        // The retained ARM iPad run leaves More collapsed after XCTest's
        // explicit 0.1-second press. Use the helper's normal app-relative tap
        // on its verified stable frame, avoiding a long-press gesture and a
        // second WebKit hit-point query. Keep one activation and both checks.
        // A child below the viewport does not mean More should be collapsed.
        if more.label.hasSuffix("chevron-down") {
            tapSettledButton(more, in: web, app: app)
        }
        let expanded = XCTNSPredicateExpectation(
            predicate: NSPredicate(format: "label ENDSWITH %@", "chevron-up"), object: more)
        XCTAssertEqual(XCTWaiter.wait(for: [expanded], timeout: 15), .completed, app.debugDescription)
        XCTAssertFalse(web.staticTexts["Reorder sidebar"].firstMatch.exists,
                       "Opening More must not enter the sidebar's hold-to-reorder mode")
    }

    private func revealSidebarItem(_ item: XCUIElement, in web: XCUIElement) {
        let app = XCUIApplication()
        let navigation = web.otherElements.matching(NSPredicate(
            format: "label == %@ OR label == %@", "Primary, navigation", "Primary"
        )).firstMatch
        XCTAssertTrue(navigation.waitForExistence(timeout: 10), app.debugDescription)
        // The retained large-phone run leaves More at y805 below the visible
        // y285...785 navigation after eight inferred swipes. Start a short drag
        // in the actual visible gutter, away from nested link hit points and
        // the fixed identity footer. Reverse if a saved scroll puts an item above.
        for _ in 0..<8 {
            let visible = navigation.frame.intersection(web.frame).intersection(app.frame)
            guard visible.width > 60 && visible.height > 80 else {
                XCTFail("The sidebar must have a visible scroll area: \(app.debugDescription)")
                return
            }
            let target = item.exists ? item.frame : .zero
            if item.exists && item.isHittable && visible.contains(target) { return }
            guard !target.isEmpty else { Thread.sleep(forTimeInterval: 0.15); continue }
            let up = target.maxY > visible.maxY
            let gap = up ? target.maxY - visible.maxY : visible.minY - target.minY
            guard gap > 0 else { Thread.sleep(forTimeInterval: 0.15); continue }
            let travel = min(min(300, visible.height * 0.6), max(60, gap + 24))
            let x = visible.minX + min(8, visible.width * 0.04)
            let startY = up ? visible.maxY - 24 : visible.minY + 24
            let endY = min(visible.maxY - 12, max(visible.minY + 12, startY + (up ? -travel : travel)))
            let origin = app.frame.origin
            let base = app.coordinate(withNormalizedOffset: .zero)
            let start = base.withOffset(CGVector(dx: x - origin.x, dy: startY - origin.y))
            let end = base.withOffset(CGVector(dx: x - origin.x, dy: endY - origin.y))
            start.press(forDuration: 0.05, thenDragTo: end, withVelocity: .slow, thenHoldForDuration: 0.15)
        }
        let visible = navigation.frame.intersection(web.frame).intersection(app.frame)
        XCTAssertTrue(item.waitForExistence(timeout: 10) && item.isHittable && visible.contains(item.frame),
                      "The sidebar item must be inside its own visible scroll area: \(app.debugDescription)")
    }

    private func revealWebButton(_ button: XCUIElement, in web: XCUIElement, timeout: TimeInterval = 10, maximumDrags: Int = 8, leadingGutter: Bool = false, aboveKeyboard: Bool = false) {
        let app = XCUIApplication()
        XCTAssertTrue(button.waitForExistence(timeout: timeout), app.debugDescription)
        let main = web.otherElements.matching(NSPredicate(format: "label == %@", "main")).firstMatch
        func visibleArea(for target: CGRect) -> CGRect {
            var visibleWeb = web.frame.intersection(app.frame)
            if aboveKeyboard {
                let keyboard = app.keyboards.firstMatch
                guard keyboard.exists else { return .zero }
                // Include the prediction bar and accessory, which extend above
                // the keyboard's reported rectangle on the compact iPhone.
                let bottom = min(visibleWeb.maxY, keyboard.frame.minY - 88)
                visibleWeb = CGRect(x: visibleWeb.minX, y: visibleWeb.minY,
                                    width: visibleWeb.width, height: max(0, bottom - visibleWeb.minY))
            }
            return main.exists && target.minX >= main.frame.minX && target.maxX <= main.frame.maxX
                ? main.frame.intersection(visibleWeb) : visibleWeb
        }
        // The Bots card is below the other tools. Its scoped 20-drag bound
        // covers the retained 3,848-point compact layout at <=360 points/drag.
        // Other controls retain eight drags and every case keeps its deadline.
        for _ in 0..<maximumDrags {
            let target = button.frame
            // Keep tool-page drags out of the fixed sidebar. A modal control
            // outside main's horizontal bounds still uses its own WebView.
            let area = visibleArea(for: target)
            if button.isHittable && area.contains(target) { return }
            guard !target.isEmpty && !area.isEmpty else {
                Thread.sleep(forTimeInterval: 0.15)
                continue
            }
            // The retained compact recordings scrolled past RNX/Repository.
            // Recheck the actual frame after each short, slow drag and reverse
            // direction when necessary. Hold briefly to avoid inertial flings.
            let up = target.maxY > area.maxY
            let gap = up ? target.maxY - area.maxY : area.minY - target.minY
            if gap <= 0 {
                Thread.sleep(forTimeInterval: 0.15)
                continue
            }
            let travel = min(min(360, area.height * 0.6), max(60, gap + 24))
            // Bot setup contains its own 7,447-icon scroll grid. The retained
            // recording moved that grid while the form's name stayed fixed.
            // Its page gutter remains inside the full-width form scroll area
            // and outside the nested picker; other controls keep their path.
            let x = leadingGutter ? area.minX + min(8, area.width * 0.02)
                : min(max(target.midX, area.minX + 24), area.maxX - 24)
            let startY = up ? area.maxY - 24 : area.minY + 24
            let endY = startY + (up ? -travel : travel)
            let origin = app.coordinate(withNormalizedOffset: .zero)
            let start = origin.withOffset(CGVector(dx: x - app.frame.minX, dy: startY - app.frame.minY))
            let end = origin.withOffset(CGVector(dx: x - app.frame.minX, dy: endY - app.frame.minY))
            start.press(forDuration: 0.05, thenDragTo: end, withVelocity: .slow, thenHoldForDuration: 0.15)
        }
        XCTAssertTrue(button.isHittable && visibleArea(for: button.frame).contains(button.frame), app.debugDescription)
    }

    private func revealConversationText(_ text: String, in app: XCUIApplication) {
        let web = app.webViews.firstMatch
        let message = web.staticTexts[text].firstMatch
        let composer = web.textViews.firstMatch
        let sharing = web.buttons.matching(NSPredicate(format: "label CONTAINS %@", "Share my location once")).firstMatch
        XCTAssertTrue(message.waitForExistence(timeout: 30) && composer.exists && sharing.exists, app.debugDescription)
        for _ in 0..<8 {
            let top = sharing.frame.maxY + 12, bottom = composer.frame.minY - 12
            let frame = message.frame
            if message.isHittable && frame.height > 0 && frame.minY >= top && frame.maxY <= bottom { return }
            XCTAssertGreaterThan(bottom - top, 80, app.debugDescription)
            let origin = app.coordinate(withNormalizedOffset: .zero)
            let start = origin.withOffset(CGVector(dx: composer.frame.midX, dy: bottom - 12))
            let end = origin.withOffset(CGVector(dx: composer.frame.midX, dy: max(top + 20, bottom - 180)))
            start.press(forDuration: 0.05, thenDragTo: end)
        }
        XCTFail("The actual signed reply must be visible before retaining a full-display capture")
    }

    private func retainCleanListingCapture(_ app: XCUIApplication, named name: String) {
        // Retain the actual full display only after the existing signed-message,
        // restart/theme or QR assertions passed. Never synthesize or crop UI.
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 15), app.debugDescription)
        let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        XCTAssertFalse(springboard.alerts.firstMatch.exists, "A system permission alert must not cover a listing capture")
        let banner = springboard.descendants(matching: .any)
            .matching(identifier: "NotificationShortLookView").firstMatch
        XCTAssertTrue(banner.waitForNonExistence(timeout: 45), "A system notification must not cover a listing capture")
        let capture = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        capture.name = name
        capture.lifetime = .keepAlways
        add(capture)
    }

    private func verifyOwnContactQR(_ app: XCUIApplication) {
        let address = ownLXMFAddress(in: app)
        XCTAssertTrue(address.waitForExistence(timeout: 10))
        let expected = "lxmf://" + address.label.lowercased()
        let show = app.buttons["show-my-contact-qr"]
        XCTAssertTrue(show.waitForExistence(timeout: 10))
        show.tap()
        let image = app.images["my-lxmf-qr-image"]
        XCTAssertTrue(image.waitForExistence(timeout: 10), app.debugDescription)
        guard let captured = CIImage(data: image.screenshot().pngRepresentation),
              let detector = CIDetector(ofType: CIDetectorTypeQRCode, context: nil,
                                       options: [CIDetectorAccuracy: CIDetectorAccuracyHigh]) else {
            XCTFail("Could not decode the displayed contact QR")
            return
        }
        let payloads = detector.features(in: captured).compactMap { ($0 as? CIQRCodeFeature)?.messageString }
        XCTAssertEqual(payloads, [expected], "The displayed QR must contain this device's actual messaging address")
        retainCleanListingCapture(app, named: "Verified own contact QR")
        app.buttons["Family contact"].tap()
        let familyImage = app.images["my-family-qr-image"]
        XCTAssertTrue(familyImage.waitForExistence(timeout: 20), app.debugDescription)
        guard let familyScreenshot = CIImage(data: familyImage.screenshot().pngRepresentation) else {
            XCTFail("Could not read the displayed Family contact QR"); return
        }
        let familyPayloads = detector.features(in: familyScreenshot).compactMap { ($0 as? CIQRCodeFeature)?.messageString }
        XCTAssertEqual(familyPayloads.count, 1)
        if let text = familyPayloads.first, let data = text.data(using: .utf8),
           let card = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
            XCTAssertEqual(card["format"] as? String, "next-family-contact")
            XCTAssertEqual((card["addresses"] as? [String: String])?["lxmf"], address.label.lowercased())
            XCTAssertEqual((card["identityPublicKey"] as? String)?.count, 128)
            XCTAssertNil(card["identityPrivateKey"])
            XCTAssertNil(card["password"])
        } else { XCTFail("The displayed Family QR must decode to a contact card") }
        app.navigationBars["My contact QR"].buttons["Done"].tap()
        XCTAssertTrue(tcpConnections(in: app).exists)
    }

    private func waitUntilLoaded(_ app: XCUIApplication) {
        let save = app.buttons["save-tcp-peers"]
        XCTAssertTrue(save.waitForExistence(timeout: 10))
        let ready = XCTNSPredicateExpectation(predicate: NSPredicate(format: "enabled == true"), object: save)
        XCTAssertEqual(XCTWaiter.wait(for: [ready], timeout: 15), .completed, app.debugDescription)
    }

    private func reveal(_ element: XCUIElement, in form: XCUIElement, up: Bool = true) {
        XCTAssertTrue(form.waitForExistence(timeout: 10), XCUIApplication().debugDescription)
        let app = XCUIApplication()
        let bounds = form.frame
        // A Form's AX bounds include the area behind its navigation bar. The
        // retained iPad failure exposed a field there as hittable, but its tap
        // landed in the bar. Scroll clear of the actual bar before interacting.
        let navigation = app.navigationBars.firstMatch
        let navigationBottom = navigation.exists ? navigation.frame.maxY + 12 : bounds.minY + 12
        let top = max(bounds.minY + 12, navigationBottom)
        let bottom = min(bounds.maxY - 16, app.frame.maxY - 52)
        func fullyVisible() -> Bool {
            guard element.exists else { return false }
            let frame = element.frame
            // Off-screen virtualized fields can throw while XCTest resolves
            // their activation point. Scroll them into the visible form before
            // asking for hittability; require both before interacting.
            guard frame.width > 0, frame.height > 0,
                  frame.minY >= top, frame.maxY <= bottom else { return false }
            return element.isHittable
        }
        for _ in 0..<12 {
            if fullyVisible() { break }
            // AX can report a cell below the form's visible bottom as hittable.
            // Require the whole control above the home indicator before tapping.
            // Keep gestures short and inside the form so they cannot pull the
            // sheet itself closed.
            let start = form.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: up ? 0.7 : 0.4))
            let end = form.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: up ? 0.4 : 0.7))
            start.press(forDuration: 0.05, thenDragTo: end)
        }
        XCTAssertTrue(element.waitForExistence(timeout: 10) && fullyVisible(), XCUIApplication().debugDescription)
    }

    private func enterProfilePassword(_ field: XCUIElement, value: String, in app: XCUIApplication) {
        XCTAssertTrue(field.waitForExistence(timeout: 10) && field.isEnabled && field.isHittable,
                      app.debugDescription)
        // A Form's first touch after scrolling can stop deceleration without
        // focusing its secure field. The retained large-iPhone recording has
        // no keyboard after that tap. Require the actual keyboard before
        // sending text; never turn a failed typing event into a passing test.
        field.tap()
        if !app.keyboards.firstMatch.waitForExistence(timeout: 3) { field.tap() }
        // The retained iPad recording shows its focused secure field with
        // the collapsed system input assistant. Expand that visible keyboard
        // control as in the other native editors before entering real text.
        requireSoftwareKeyboard(app, timeout: 10)
        field.typeText(value)
    }

    private func focusEmptyField(_ field: XCUIElement, in app: XCUIApplication) {
        // The retained native decimal check cleared its value, then lost focus
        // before the next typing event. Refocus that same empty field through
        // its visible control; never type into an unfocused application.
        field.tap()
        if !app.keyboards.firstMatch.waitForExistence(timeout: 3) { field.tap() }
        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 5), app.debugDescription)
        let placeholder = field.placeholderValue ?? ""
        let empty = app.textFields.matching(NSPredicate(
            format: "identifier == %@ AND (value == nil OR value == '' OR value == %@)",
            field.identifier, placeholder)).firstMatch
        XCTAssertTrue(empty.waitForExistence(timeout: 5), app.debugDescription)
    }

    private func moveCaretToEnd(_ field: XCUIElement, in app: XCUIApplication) {
        let keyboard = app.keyboards.firstMatch
        XCTAssertTrue(keyboard.waitForExistence(timeout: 5), app.debugDescription)
        let form = app.collectionViews.containing(.textField, identifier: field.identifier).firstMatch
        XCTAssertTrue(form.waitForExistence(timeout: 5), app.debugDescription)
        // Leave space for the system suggestion bar and the app's Done toolbar.
        // A center tap can place the caret inside a longer hostname. Scroll the
        // actual field clear of those controls, then tap its trailing edge.
        for _ in 0..<6 {
            let top = max(form.frame.minY + 12, app.navigationBars.firstMatch.frame.maxY + 12)
            let bottom = keyboard.frame.minY - 88
            let frame = field.frame
            if frame.minY >= top && frame.maxY <= bottom { break }
            XCTAssertGreaterThan(bottom - top, 80, app.debugDescription)
            let upward = frame.maxY > bottom
            let lower = bottom - 12
            let upper = max(top + 12, lower - 100)
            let origin = app.coordinate(withNormalizedOffset: .zero)
            let start = origin.withOffset(CGVector(dx: form.frame.midX, dy: upward ? lower : upper))
            let end = origin.withOffset(CGVector(dx: form.frame.midX, dy: upward ? upper : lower))
            start.press(forDuration: 0.05, thenDragTo: end)
        }
        let frame = field.frame
        XCTAssertTrue(field.isHittable && frame.width > 16 && frame.height > 0 &&
                      frame.minY >= app.navigationBars.firstMatch.frame.maxY + 12 &&
                      frame.maxY <= keyboard.frame.minY - 88, app.debugDescription)
        field.coordinate(withNormalizedOffset: CGVector(dx: 1, dy: 0.5))
            .withOffset(CGVector(dx: -8, dy: 0)).tap()
        XCTAssertTrue(keyboard.exists, app.debugDescription)
    }

    private func replace(_ field: XCUIElement, with value: String, in app: XCUIApplication) {
        XCTAssertTrue(field.waitForExistence(timeout: 10))
        let placeholder = field.placeholderValue ?? ""
        let reported = field.value as? String ?? ""
        let previous = reported == placeholder ? "" : reported
        XCTAssertTrue(field.isEnabled, app.debugDescription)
        field.tap()
        // The first touch after scrolling may stop deceleration rather than
        // focus the field. Require the real keyboard before sending any text.
        if !app.keyboards.firstMatch.waitForExistence(timeout: 3) { field.tap() }
        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 5), app.debugDescription)
        if !previous.isEmpty {
            moveCaretToEnd(field, in: app)
            // The ordinary keyboard can clear a focused synthetic field
            // without depending on iOS's changing Select All menu. Require the
            // actual empty value before entering any replacement; Save, restart
            // and exact-value checks below remain unchanged.
            app.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue,
                                count: previous.utf16.count))
            let cleared = app.textFields.matching(NSPredicate(
                format: "identifier == %@ AND (value == nil OR value == '' OR value == %@)",
                field.identifier, placeholder
            )).firstMatch
            XCTAssertTrue(cleared.waitForExistence(timeout: 20), app.debugDescription)
        }
        // A new blank row has nothing to delete. Do not poll its placeholder
        // through a block predicate that repeatedly requests full AX snapshots.
        // The exact replacement and saved values below remain mandatory.
        focusEmptyField(field, in: app)
        field.typeText(value)
        // The video shows the complete hostname before accessibility finishes
        // publishing it. Wait for the exact value, never accept a prefix.
        // Match on the remote accessibility server rather than polling a
        // KVC property that repeatedly snapshots the entire embedded page.
        let updated = app.textFields.matching(NSPredicate(
            format: "identifier == %@ AND value == %@", field.identifier, value
        )).firstMatch
        XCTAssertTrue(updated.waitForExistence(timeout: 30), app.debugDescription)
        XCTAssertEqual(field.value as? String, value, app.debugDescription)
        // The recipient editor keeps its dismissal control in the native
        // navigation bar, independent of the OS keyboard accessory's lifetime.
        let routeDone = app.buttons["next-recipient-alert-done-typing"]
        let mailboxDone = app.buttons["next-mailbox-done-typing"]
        let profileDone = app.buttons["next-profile-done-typing"]
        let sipDone = app.buttons["next-sip-done-typing"]
        let done = sipDone.exists ? sipDone : (profileDone.exists ? profileDone : (routeDone.exists ? routeDone : (mailboxDone.exists ? mailboxDone : app.buttons["Done typing"])))
        XCTAssertTrue(done.waitForExistence(timeout: 5), app.debugDescription)
        let dismissingSIP = sipDone.exists
        if dismissingSIP {
            // The retained iPad recording has an invalid inferred hit point.
            // Use the actual center press verified by both native fixtures;
            // first require an enabled button wholly inside its navigation bar.
            let navigation = app.navigationBars["SIP accounts"]
            let frame = sipDone.frame
            XCTAssertTrue(sipDone.isEnabled && frame.width > 0 && frame.height > 0 &&
                          navigation.frame.contains(frame) && app.frame.contains(frame), app.debugDescription)
            sipDone.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5))
                .press(forDuration: 0.1)
        } else {
            done.tap()
        }
        dismissSimulatorSystemNotice()
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 5), app.debugDescription)
        if dismissingSIP {
            XCTAssertTrue(sipDone.waitForNonExistence(timeout: 5),
                          "Done typing must clear the actual SIP field focus")
        }
    }

    private func requireWebInterfaceReady(_ app: XCUIApplication) {
        // The retained first-launch iPad recording shows this OS banner over
        // the loading app. Remove only that known simulator notice before
        // querying readiness; retain the real interface and retry assertions.
        dismissSimulatorSystemNotice()
        // A predicate on accessibility value can request WebKit's remote
        // snapshot before the page is ready. Wait on the visible native loading
        // label first, then retain the exact ready-state and retry assertions.
        let loading = app.staticTexts["next-web-loading"]
        XCTAssertTrue(loading.waitForNonExistence(timeout: 75), app.debugDescription)
        XCTAssertEqual(ownLXMFAddress(in: app).value as? String,
                       "Interface ready", app.debugDescription)
        XCTAssertFalse(app.buttons["next-web-retry"].exists, app.debugDescription)
    }

    private func closeLocationSettings(_ app: XCUIApplication) {
        // The system permission prompt can rebuild the toolbar item without
        // retaining SwiftUI's test identifier. Use the actual visible Done
        // action within this native navigation bar, never a background view.
        let navigation = app.navigationBars["Location sharing"]
        XCTAssertTrue(navigation.waitForExistence(timeout: 20), app.debugDescription)
        let done = navigation.buttons["Done"]
        // Active sharing can be visible before the explicit save completes.
        // Wait for the actual control instead of tapping a disabled button.
        let ready = NSPredicate(format: "exists == true AND enabled == true AND hittable == true")
        expectation(for: ready, evaluatedWith: done)
        waitForExpectations(timeout: 20)
        // The toolbar can finish its sheet transition after becoming hittable.
        // Settle its frame and send exactly one tap; never retry dismissal.
        tapSettledButton(done, in: app, app: app)
        XCTAssertTrue(app.navigationBars["Location sharing"].waitForNonExistence(timeout: 20), app.debugDescription)
        XCTAssertTrue(app.collectionViews["next-location-form"].waitForNonExistence(timeout: 5), app.debugDescription)
    }

    private func dismissSimulatorSystemNotice() {
        // The retained recording shows a swipe on this small banner opening
        // Siri settings instead of dismissing it. Return through Home only
        // for this exact simulator notice; never tap its title or change Siri
        // settings, notifications, permissions, or the app's saved state.
        let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        let notice = springboard.staticTexts["Ready for Apple Intelligence"].firstMatch
        if notice.waitForExistence(timeout: 1) {
            XCUIDevice.shared.press(.home)
            let app = XCUIApplication()
            app.activate()
            // The retained large-phone recording has returned to the RNode
            // form, but SpringBoard still reports the preceding background
            // state during activation. Wait for the real foreground handoff;
            // do not treat activate() returning as completion of that handoff.
            XCTAssertTrue(app.wait(for: .runningForeground, timeout: 10), app.debugDescription)
            XCTAssertTrue(notice.waitForNonExistence(timeout: 10), springboard.debugDescription)
        }
    }

    private func saveConnections(_ app: XCUIApplication, form: XCUIElement) {
        let save = app.buttons["save-tcp-peers"]
        XCTAssertTrue(save.isEnabled)
        save.tap()
        let saved = app.staticTexts["tcp-peers-saved"]
        reveal(saved, in: form)
        waitUntilLoaded(app)
    }

}
