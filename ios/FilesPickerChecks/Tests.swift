// SPDX-License-Identifier: 0BSD
import XCTest
import UIKit

final class FilesPickerChecks: XCTestCase {
    func testObserveRealFolderCommitActions() throws {
        executionTimeAllowance = 900
        continueAfterFailure = false
        var observations: [[String: Any]] = []
        for (index, method) in ["return", "keyboard-done", "icon-tap", "content-tap", "save-toolbar"].enumerated() {
            let app = XCUIApplication()
            app.launchEnvironment["FILES_CHECK_METHOD"] = method
            app.launch()
            let open = app.buttons["open-fixture-settings"]
            XCTAssertTrue(open.waitForExistence(timeout: 20)); open.tap()
            let prepare = app.buttons["prepare-fixture"]
            XCTAssertTrue(prepare.waitForExistence(timeout: 15)); prepare.tap()
            let saveFixture = app.buttons["save-fixture"]
            XCTAssertTrue(saveFixture.waitForExistence(timeout: 15)); saveFixture.tap()
            let save = app.navigationBars.buttons["Save"].firstMatch
            XCTAssertTrue(save.waitForExistence(timeout: 60), app.debugDescription)
            let local = app.cells["DOC.sidebar.item.On My iPad"]
            XCTAssertTrue(local.waitForExistence(timeout: 20) && local.isHittable, app.debugDescription)
            local.tap()
            let create = app.navigationBars.buttons["New Folder"].firstMatch
            XCTAssertTrue(create.waitForExistence(timeout: 15) && create.isHittable, app.debugDescription)
            create.tap()
            let tip = app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH %@", "Speed up your typing by sliding your finger")).firstMatch
            if tip.exists { app.buttons["Continue"].tap() }
            let editor = app.textViews["DOC.inlineRenameField"]
            XCTAssertTrue(editor.waitForExistence(timeout: 15), app.debugDescription)
            let name = "NextCheck\(index)"
            let old = editor.value as? String ?? ""
            app.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: old.count))
            editor.typeText(name)
            XCTAssertEqual(editor.value as? String, name)
            let cell = app.cells.containing(.textView, identifier: "DOC.inlineRenameField").firstMatch
            let icon = cell.images.firstMatch
            let before = XCTAttachment(screenshot: app.screenshot()); before.name = "\(method) before commit"; before.lifetime = .keepAlways; add(before)
            var actionAvailable = true
            switch method {
            case "return": editor.typeText("\n")
            case "keyboard-done":
                let done = app.keyboards.buttons.matching(identifier: "Done").firstMatch
                if done.exists && done.isHittable { done.tap() } else { actionAvailable = false }
            case "icon-tap":
                XCTAssertTrue(icon.exists && cell.isHittable)
                let i = icon.frame, c = cell.frame
                XCTAssertTrue(c.contains(i))
                cell.coordinate(withNormalizedOffset: CGVector(dx: (i.midX-c.minX)/c.width, dy: (i.midY-c.minY)/c.height)).tap()
            case "content-tap":
                let view = app.collectionViews["FileView"].firstMatch
                if view.exists && view.isHittable {
                    view.coordinate(withNormalizedOffset: CGVector(dx: 0.85, dy: 0.75)).tap()
                } else { actionAvailable = false }
            case "save-toolbar": XCTAssertTrue(save.isHittable); save.tap()
            default: XCTFail("Unknown explicit diagnostic action")
            }
            let committed = editor.waitForNonExistence(timeout: 10)
            if committed && !app.staticTexts["fixture-saved"].exists {
                let current = app.otherElements["DOC.browsingRoot Source: com.apple.FileProvider.LocalStorage, Title: " + name].firstMatch
                let title = app.navigationBars[name]
                if !current.exists && !title.exists {
                    let folder = app.cells.matching(NSPredicate(format: "label == %@ OR label BEGINSWITH %@", name, name + ",")).firstMatch
                    if folder.exists && folder.isHittable {
                        let image = folder.images.firstMatch
                        if image.exists {
                            let i = image.frame, c = folder.frame
                            folder.coordinate(withNormalizedOffset: CGVector(dx: (i.midX-c.minX)/c.width, dy: (i.midY-c.minY)/c.height)).tap()
                        }
                    }
                }
                if save.exists && save.isEnabled && save.isHittable { save.tap() }
            }
            let exported = app.staticTexts["fixture-saved"].waitForExistence(timeout: committed ? 15 : 1)
            let after = XCTAttachment(screenshot: app.screenshot()); after.name = "\(method) after action"; after.lifetime = .keepAlways; add(after)
            observations.append(["method": method, "folder": name, "action_available": actionAvailable, "editor_closed": committed, "real_export_callback": exported])
            app.terminate()
        }
        let data = try JSONSerialization.data(withJSONObject: ["diagnostic_only": true, "encryption_or_restore_not_qualified": true, "observations": observations], options: [.prettyPrinted, .sortedKeys])
        let result = XCTAttachment(data: data, uniformTypeIdentifier: "public.json")
        result.name = "Files commit observations"; result.lifetime = .keepAlways; add(result)
        print(String(data: data, encoding: .utf8)!)
        XCTAssertTrue(observations.contains { ($0["editor_closed"] as? Bool) == true && ($0["real_export_callback"] as? Bool) == true }, "At least one real native commit/export path must complete; this does not qualify app backups")
    }
}
