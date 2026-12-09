// SPDX-License-Identifier: 0BSD
import XCTest
import UIKit

final class FilesPickerChecks: XCTestCase {
    @MainActor func testObserveRealFolderCommitActions() throws {
        executionTimeAllowance = 900
        continueAfterFailure = false
        let method = "local-root-export"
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
        // Saving at the selected local root exercises the same real export
        // without making incidental folder-creation UI a prerequisite.
        // This remains a synthetic diagnostic, not backup qualification.
        let opened = localRoot.exists || localTitle.exists
        capture(method + " before save")
        let writable = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == true AND enabled == true"), object: save)
        let ready = opened && XCTWaiter.wait(for: [writable], timeout: 15) == .completed
        let enabled = save.exists && save.isEnabled
        let hittable = save.exists && save.isHittable
        if ready && hittable { save.tap() }
        let exported = app.staticTexts["fixture-saved"].waitForExistence(timeout: 15)
        capture(method + " after action")
        let observation: [String: Any] = ["method": method, "actual_local_root_selected": opened, "save_enabled": enabled, "save_hittable": hittable, "real_export_callback": exported, "folder_creation_exercised": false]
        let data = try JSONSerialization.data(withJSONObject: ["diagnostic_only": true, "encryption_or_restore_not_qualified": true, "observations": [observation]], options: [.prettyPrinted, .sortedKeys])
        let result = XCTAttachment(data: data, uniformTypeIdentifier: "public.json")
        result.name = "Files commit observations"; result.lifetime = .keepAlways; add(result)
        print(String(decoding: data, as: UTF8.self))
        app.terminate()
        XCTAssertTrue(opened && exported, "The real local-root Files export callback must complete; this does not qualify encrypted app backups or restore")
    }
}
