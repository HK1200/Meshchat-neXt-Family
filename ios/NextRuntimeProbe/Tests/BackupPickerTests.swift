// SPDX-License-Identifier: 0BSD
import XCTest
import UniformTypeIdentifiers
import UIKit

@MainActor final class BackupPickerTests: XCTestCase {
    func testBackupPickerImportsACopyWithoutRequestingInPlaceEditing() {
        let coordinator = NextProfileBackupPicker.Coordinator { _ in }
        let picker = NextProfileBackupPicker.controller(coordinator: coordinator)
        XCTAssertEqual(picker.documentPickerMode, .import)
        XCTAssertFalse(picker.allowsMultipleSelection)
        // File-provider display options are checked after presentation by
        // the real Files journey, not before UIKit creates its browser.
        XCTAssertTrue(picker.delegate === coordinator)
    }
    func testBackupExportRequestsCopyModeAndKeepsTheEncryptedOriginal() throws {
        let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString).appendingPathExtension("nxtbackup")
        let original = Data("encrypted-fixture-original".utf8)
        try original.write(to: file)
        defer { try? FileManager.default.removeItem(at: file) }
        let coordinator = NextProfileBackupPicker.Coordinator { _ in }
        let picker = NextProfileBackupExportPicker.controller(file: file, coordinator: coordinator)
        XCTAssertEqual(picker.documentPickerMode, .exportToService)
        XCTAssertTrue(picker.delegate === coordinator)
        XCTAssertEqual(try Data(contentsOf: file), original)
    }
    func testBackupPickerReturnsOneSelectedFileWithoutOpeningOrChangingIt() throws {
        var results: [Result<URL, Error>] = []
        let coordinator = NextProfileBackupPicker.Coordinator { results.append($0) }
        let picker = UIDocumentPickerViewController(forOpeningContentTypes: [.item])
        let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString).appendingPathExtension("nxtbackup")
        coordinator.documentPicker(picker, didPickDocumentsAt: [file])
        coordinator.documentPickerWasCancelled(picker)
        XCTAssertEqual(results.count, 1)
        XCTAssertEqual(try results[0].get(), file)
        XCTAssertFalse(FileManager.default.fileExists(atPath: file.path))
    }
    func testBackupPickerCancellationAndNonFileSelectionCannotImport() throws {
        for urls in [[], [try XCTUnwrap(URL(string: "https://example.invalid/backup.nxtbackup"))], [URL(fileURLWithPath: "/a"), URL(fileURLWithPath: "/b")]] {
            var results: [Result<URL, Error>] = []
            let coordinator = NextProfileBackupPicker.Coordinator { results.append($0) }
            let picker = UIDocumentPickerViewController(forOpeningContentTypes: [.item])
            coordinator.documentPicker(picker, didPickDocumentsAt: urls)
            XCTAssertEqual(results.count, 1)
            XCTAssertThrowsError(try results[0].get())
        }
        var canceled: Result<URL, Error>?
        let coordinator = NextProfileBackupPicker.Coordinator { canceled = $0 }
        coordinator.documentPickerWasCancelled(UIDocumentPickerViewController(forOpeningContentTypes: [.item]))
        let result = try XCTUnwrap(canceled)
        XCTAssertThrowsError(try result.get())
    }
}
