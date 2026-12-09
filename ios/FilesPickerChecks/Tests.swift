// SPDX-License-Identifier: 0BSD
import XCTest
import UIKit

final class FilesPickerChecks: XCTestCase {
    @MainActor func testObserveRealFolderCommitActions() throws {
        executionTimeAllowance = 900
        continueAfterFailure = false
        var observations: [[String: Any]] = []
        func capture(_ app: XCUIApplication, _ name: String) {
            let shot = XCTAttachment(screenshot: app.screenshot())
            shot.name = name; shot.lifetime = .keepAlways; add(shot)
            let tree = XCTAttachment(string: app.debugDescription)
            tree.name = name + " hierarchy"; tree.lifetime = .keepAlways; add(tree)
        }
        defer {
            if let data = try? JSONSerialization.data(withJSONObject: ["diagnostic_only": true, "encryption_or_restore_not_qualified": true, "observations": observations], options: [.prettyPrinted, .sortedKeys]) {
                let result = XCTAttachment(data: data, uniformTypeIdentifier: "public.json")
                result.name = "Files commit observations"; result.lifetime = .keepAlways; add(result)
                print(String(decoding: data, as: UTF8.self))
            }
        }
        for (index, method) in ["icon-double-tap"].enumerated() {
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
            let localRoot = app.otherElements["DOC.browsingRoot Source: com.apple.FileProvider.LocalStorage, Title: On My iPad"].firstMatch
            guard localRoot.waitForExistence(timeout: 15) else {
                capture(app, method + " local root unavailable")
                observations.append(["method": method, "setup_error": "actual_local_root_not_open"])
                app.terminate(); continue
            }
            let create = app.navigationBars.buttons["New Folder"].firstMatch
            XCTAssertTrue(create.waitForExistence(timeout: 15) && create.isHittable, app.debugDescription)
            create.tap()
            let tip = app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH %@", "Speed up your typing by sliding your finger")).firstMatch
            if tip.exists { app.buttons["Continue"].tap() }
            let editor = app.textViews["DOC.inlineRenameField"]
            guard editor.waitForExistence(timeout: 15) else {
                capture(app, method + " folder editor unavailable")
                observations.append(["method": method, "setup_error": "actual_folder_editor_not_open"])
                app.terminate(); continue
            }
            let name = "NextCheck\(index)"
            let old = editor.value as? String ?? ""
            app.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: old.count))
            editor.typeText(name)
            XCTAssertEqual(editor.value as? String, name)
            let cell = app.cells.containing(.textView, identifier: "DOC.inlineRenameField").firstMatch
            func openIcon(_ target: XCUIElement) {
                let image = target.images.firstMatch
                XCTAssertTrue(image.exists && target.isHittable)
                let i = image.frame, c = target.frame
                XCTAssertTrue(c.contains(i))
                target.coordinate(withNormalizedOffset: CGVector(dx: (i.midX-c.minX)/c.width, dy: (i.midY-c.minY)/c.height)).doubleTap()
            }
            capture(app, method + " before commit")
            var available = true
            switch method {
            case "icon-double-tap": openIcon(cell)
            case "content-tap":
                let view = app.collectionViews["FileView"].firstMatch
                if view.exists && view.isHittable {
                    view.coordinate(withNormalizedOffset: CGVector(dx: 0.85, dy: 0.75)).tap()
                } else { available = false }
            case "save-toolbar": XCTAssertTrue(save.isHittable); save.tap()
            default: XCTFail("Unknown explicit diagnostic action")
            }
            let directory = app.otherElements["DOC.browsingRoot Source: com.apple.FileProvider.LocalStorage, Title: " + name].firstMatch
            var opened = directory.waitForExistence(timeout: 10)
            var followedNamedFolder = false
            if !opened && !app.staticTexts["fixture-saved"].exists {
                let folder = app.cells.matching(NSPredicate(format: "label == %@ OR label BEGINSWITH %@", name, name + ",")).firstMatch
                if folder.exists && folder.isHittable {
                    followedNamedFolder = true; openIcon(folder)
                    opened = directory.waitForExistence(timeout: 10)
                }
            }
            let writable = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == true AND enabled == true"), object: save)
            let destinationReady = opened && XCTWaiter.wait(for: [writable], timeout: 15) == .completed
            let saveEnabled = save.exists && save.isEnabled
            let saveHittable = save.exists && save.isHittable
            if destinationReady && saveHittable { save.tap() }
            let exported = app.staticTexts["fixture-saved"].waitForExistence(timeout: 15)
            capture(app, method + " after action")
            let observation: [String: Any] = ["method": method, "folder": name, "action_available": available, "actual_named_folder_opened": opened, "followup_named_folder_double_tap": followedNamedFolder, "inline_editor_still_in_tree": editor.exists, "save_enabled": saveEnabled, "save_hittable": saveHittable, "real_export_callback": exported]
            observations.append(observation)
            print("Files diagnostic observation: \(observation)")
            app.terminate()
        }
        XCTAssertTrue(observations.contains { ($0["actual_named_folder_opened"] as? Bool) == true && ($0["real_export_callback"] as? Bool) == true }, "A real named-folder navigation and native export callback must complete; this does not qualify app backups")
    }
}
