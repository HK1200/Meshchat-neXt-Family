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
        // Use ordinary backspace on the focused field. The empty-value,
        // replacement, focus dismissal and saved visible value remain required.
        app.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue,
                            count: original.utf16.count))
        let placeholder = field.placeholderValue ?? ""
        let empty = app.textFields.matching(NSPredicate(
            format: "identifier == %@ AND (value == nil OR value == '' OR value == %@)",
            identifier, placeholder)).firstMatch
        XCTAssertTrue(empty.waitForExistence(timeout: 10), app.debugDescription)
        app.typeText(replacement)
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
