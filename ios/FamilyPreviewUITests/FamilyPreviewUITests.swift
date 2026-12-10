import XCTest

final class FamilyPreviewUITests: XCTestCase {
    func testBundledPreviewOpensConversation() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launch()
        waitForSampleInterface(app)

        XCTAssertTrue(app.staticTexts["iOS preview · Sample data only"].exists)
        let webView = app.webViews.firstMatch
        let textButton = webView.buttons["Text Mom"]
        XCTAssertTrue(textButton.waitForExistence(timeout: 30))
        let night = webView.buttons["Switch to night mode"]
        let day = webView.buttons["Switch to day mode"]
        let wasNight = day.exists
        let originalThemeButton = wasNight ? day : night
        let updatedThemeButton = wasNight ? night : day
        XCTAssertTrue(originalThemeButton.waitForExistence(timeout: 10))
        originalThemeButton.tap()
        if !updatedThemeButton.waitForExistence(timeout: 5), originalThemeButton.isHittable {
            originalThemeButton.tap()
        }
        XCTAssertTrue(updatedThemeButton.waitForExistence(timeout: 10), app.debugDescription)
        app.terminate()
        app.launch()
        waitForSampleInterface(app)
        XCTAssertTrue((wasNight ? night : day).waitForExistence(timeout: 30))
        let reopenedView = app.webViews.firstMatch
        let reopenedTextButton = reopenedView.buttons["Text Mom"]
        let message = reopenedView.textFields["Message"]
        XCTAssertTrue(reopenedTextButton.waitForExistence(timeout: 15))
        reopenedTextButton.tap()
        if !message.waitForExistence(timeout: 5), reopenedTextButton.isHittable {
            reopenedTextButton.tap()
        }
        XCTAssertTrue(message.waitForExistence(timeout: 10), app.debugDescription)
        XCTAssertTrue(app.staticTexts["iOS preview · Sample data only"].exists)
    }

    private func waitForSampleInterface(_ app: XCUIApplication) {
        // Stop at the native status before requesting the still-starting web
        // accessibility tree. Every actual theme/restart/chat check remains.
        let ready = app.staticTexts.matching(identifier: "family-preview-interface-ready").firstMatch
        XCTAssertTrue(ready.waitForExistence(timeout: 180), app.debugDescription)
        XCTAssertFalse(app.staticTexts["family-preview-interface-error"].exists, app.debugDescription)
    }
}
