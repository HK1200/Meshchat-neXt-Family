// SPDX-License-Identifier: 0BSD
import XCTest

final class NativeTextEntryTests: XCTestCase {
    func testHostnameCanBeSelectedClearedAndReplaced() { exercise("host", original: "127.0.0.1", replacement: "example.invalid") }
    func testDecimalCanBeSelectedClearedAndReplaced() { exercise("decimal", original: "914.875", replacement: "915") }
    func testNumberCanBeSelectedClearedAndReplaced() { exercise("number", original: "55162", replacement: "45455") }

    func testFormattedDecimalCanBeSelectedClearedAndReplaced() {
        exercise("formatted-decimal", original: "914.875", replacement: "915")
    }

    func testLongHostnameClearsFromAnInteriorCaret() {
        exercise("long-host", original: "premium.hamsoverip.com", replacement: "127.0.0.1")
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

    private func exercise(_ identifier: String, original: String, replacement: String) {
        continueAfterFailure = false
        let app = XCUIApplication()
        if identifier == "formatted-decimal" { app.launchArguments = ["--formatted-value"] }
        app.launch()
        app.buttons["open-form"].tap()
        let field = app.textFields[identifier]
        XCTAssertTrue(field.waitForExistence(timeout: 15), app.debugDescription)
        XCTAssertEqual(field.value as? String, original)
        field.tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 10), app.debugDescription)
        if identifier == "long-host" {
            // Start inside the existing value, reproducing the full SIP form's
            // failure rather than relying on an initially end-positioned caret.
            field.coordinate(withNormalizedOffset: CGVector(dx: 0.1, dy: 0.5)).tap()
        }
        moveCaretToEnd(field, in: app)
        // Use ordinary backspace on the focused field. The empty-value,
        // replacement, focus dismissal and saved visible value remain required.
        app.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue,
                            count: original.utf16.count))
        let placeholder = field.placeholderValue ?? ""
        let empty = app.textFields.matching(NSPredicate(
            format: "identifier == %@ AND (value == nil OR value == '' OR value == %@)",
            identifier, placeholder)).firstMatch
        XCTAssertTrue(empty.waitForExistence(timeout: 10), app.debugDescription)
        focusEmptyField(field, in: app)
        field.typeText(replacement)
        XCTAssertEqual(field.value as? String, replacement)
        let done = app.buttons["done-typing"]
        XCTAssertTrue(done.waitForExistence(timeout: 5) && done.isEnabled, app.debugDescription)
        let frame = done.frame
        XCTAssertTrue(frame.width > 0 && frame.height > 0 && app.frame.contains(frame), app.debugDescription)
        done.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).press(forDuration: 0.1)
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 10), app.debugDescription)
        XCTAssertTrue(done.waitForNonExistence(timeout: 10), app.debugDescription)
        XCTAssertEqual(field.value as? String, replacement)
        let capture = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        capture.name = "Synthetic field replaced - " + identifier
        capture.lifetime = .keepAlways; add(capture)
    }
}
