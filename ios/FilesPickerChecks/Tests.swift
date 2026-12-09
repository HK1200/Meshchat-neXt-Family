// SPDX-License-Identifier: 0BSD
import XCTest
import UIKit

final class FilesPickerChecks: XCTestCase {
    @MainActor func testObserveRealFolderCommitActions() throws {
        executionTimeAllowance = 900
        continueAfterFailure = false
        let method = "blank-grid-commit"
        let app = XCUIApplication()
        app.launchEnvironment["FILES_CHECK_METHOD"] = method
        app.launch()
        func capture(_ name: String) {
            let shot = XCTAttachment(screenshot: app.screenshot())
            shot.name = name; shot.lifetime = .keepAlways; add(shot)
            let tree = XCTAttachment(string: app.debugDescription)
            tree.name = name + " hierarchy"; tree.lifetime = .keepAlways; add(tree)
        }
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
        let localTitle = app.navigationBars["On My iPad"]
        XCTAssertTrue(localRoot.waitForExistence(timeout: 15) || localTitle.exists, app.debugDescription)
        let create = app.navigationBars.buttons["New Folder"].firstMatch
        XCTAssertTrue(create.waitForExistence(timeout: 15) && create.isHittable, app.debugDescription)
        create.tap()
        let tip = app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH %@", "Speed up your typing by sliding your finger")).firstMatch
        if tip.exists { app.buttons["Continue"].tap() }
        let editor = app.textViews["DOC.inlineRenameField"]
        let alert = app.alerts.firstMatch
        let name = "NextCheck0"
        let deadline = Date().addingTimeInterval(15)
        while Date() < deadline && !editor.exists && !alert.textFields.firstMatch.exists {
            Thread.sleep(forTimeInterval: 0.15)
        }
        XCTAssertTrue(editor.exists || alert.textFields.firstMatch.exists, "Files must present its actual name editor: \(app.debugDescription)")
        let inline = editor.exists
        let field = inline ? editor : alert.textFields.firstMatch
        let old = field.value as? String ?? ""
        if !old.isEmpty && old != field.placeholderValue {
            app.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: old.count))
        }
        field.typeText(name)
        XCTAssertEqual(field.value as? String, name)
        capture(method + " before commit")
        let committed: Bool
        if inline {
            let cell = app.cells.containing(.textView, identifier: "DOC.inlineRenameField").firstMatch
            // The retained iOS 26 tree identifies the real collection as
            // "File View". A nonexistent "FileView" exercised no grid touch.
            let grid = app.collectionViews["File View"].firstMatch
            XCTAssertTrue(grid.waitForExistence(timeout: 10), app.debugDescription)
            // Files exposes this as a container, not a touch receiver. On
            // iOS 18 its isHittable is false while its real empty area is
            // visible. Touch the validated point and require the actual
            // rename and native export callback to complete below.
            let frame = grid.frame
            let offset = CGVector(dx: 0.85, dy: 0.45)
            let point = CGPoint(x: frame.minX + frame.width * offset.dx,
                                y: frame.minY + frame.height * offset.dy)
            XCTAssertTrue(frame.width > 100 && frame.height > 100 && frame.contains(point))
            XCTAssertFalse(cell.frame.contains(point), "Commit on real empty Files space, outside the folder and its name")
            XCTAssertFalse(editor.frame.contains(point))
            if app.keyboards.firstMatch.exists { XCTAssertFalse(app.keyboards.firstMatch.frame.contains(point)) }
            grid.coordinate(withNormalizedOffset: offset).tap()
            committed = editor.waitForNonExistence(timeout: 10)
        } else {
            // Older supported iOS versions use the system New Folder alert.
            // Exercise its real Create action; never write a destination here.
            let createFolder = alert.buttons["Create"]
            XCTAssertTrue(createFolder.exists && createFolder.isEnabled && createFolder.isHittable)
            createFolder.tap()
            committed = alert.waitForNonExistence(timeout: 10)
        }
        let directory = app.otherElements["DOC.browsingRoot Source: com.apple.FileProvider.LocalStorage, Title: " + name].firstMatch
        let directoryTitle = app.navigationBars[name]
        var opened = directory.exists || directoryTitle.exists
        if committed && !opened {
            let folder = app.cells.matching(NSPredicate(format: "label == %@ OR label BEGINSWITH %@", name, name + ",")).firstMatch
            XCTAssertTrue(folder.waitForExistence(timeout: 15) && folder.isHittable)
            let image = folder.images.firstMatch
            XCTAssertTrue(image.exists)
            let imageFrame = image.frame, owner = folder.frame
            XCTAssertTrue(owner.contains(imageFrame))
            folder.coordinate(withNormalizedOffset: CGVector(dx: (imageFrame.midX-owner.minX)/owner.width, dy: (imageFrame.midY-owner.minY)/owner.height)).tap()
            let enteredDeadline = Date().addingTimeInterval(15)
            while Date() < enteredDeadline && !directory.exists && !directoryTitle.exists {
                Thread.sleep(forTimeInterval: 0.15)
            }
            opened = directory.exists || directoryTitle.exists
        }
        let writable = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == true AND enabled == true"), object: save)
        let ready = opened && XCTWaiter.wait(for: [writable], timeout: 15) == .completed
        let enabled = save.exists && save.isEnabled
        let hittable = save.exists && save.isHittable
        if ready && hittable { save.tap() }
        let exported = app.staticTexts["fixture-saved"].waitForExistence(timeout: 15)
        capture(method + " after action")
        let observation: [String: Any] = ["method": method, "folder": name, "inline_editor_used": inline, "real_editor_closed": committed, "actual_named_folder_opened": opened, "save_enabled": enabled, "save_hittable": hittable, "real_export_callback": exported]
        let data = try JSONSerialization.data(withJSONObject: ["diagnostic_only": true, "encryption_or_restore_not_qualified": true, "observations": [observation]], options: [.prettyPrinted, .sortedKeys])
        let result = XCTAttachment(data: data, uniformTypeIdentifier: "public.json")
        result.name = "Files commit observations"; result.lifetime = .keepAlways; add(result)
        print(String(decoding: data, as: UTF8.self))
        app.terminate()
        XCTAssertTrue(committed && opened && exported, "Actual rename, named-folder navigation and native export callback must all complete; this does not qualify encrypted app backups")
    }
}
