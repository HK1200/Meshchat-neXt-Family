// SPDX-License-Identifier: 0BSD
import XCTest

final class NativeTextEntryTests: XCTestCase {
    func testHostnameCanBeSelectedClearedAndReplaced() { exercise("host", original: "127.0.0.1", replacement: "example.invalid") }
    func testDecimalCanBeSelectedClearedAndReplaced() { exercise("decimal", original: "914.875", replacement: "915") }
    func testNumberCanBeSelectedClearedAndReplaced() { exercise("number", original: "55162", replacement: "45455") }

    func testFormattedDecimalCanBeSelectedClearedAndReplaced() {
        exercise("formatted-decimal", original: "914.875", replacement: "915")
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
        // Use the real native editing menu, not a hardware Select All shortcut.
        // Match the full app: operate the visible leading text rather than
        // the blank center of a full-width numeric field.
        field.coordinate(withNormalizedOffset: CGVector(dx: 0, dy: 0.5))
            .withOffset(CGVector(dx: 8, dy: 0)).press(forDuration: 1.2)
        let item = app.menuItems["Select All"]
        let button = app.buttons["Select All"]
        if item.waitForExistence(timeout: 3) {
            item.tap()
        } else {
            XCTAssertTrue(button.waitForExistence(timeout: 8), app.debugDescription)
            button.tap()
        }
        field.typeText(XCUIKeyboardKey.delete.rawValue)
        let placeholder = field.placeholderValue ?? ""
        let empty = app.textFields.matching(NSPredicate(
            format: "identifier == %@ AND (value == nil OR value == '' OR value == %@)",
            identifier, placeholder)).firstMatch
        XCTAssertTrue(empty.waitForExistence(timeout: 10), app.debugDescription)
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
