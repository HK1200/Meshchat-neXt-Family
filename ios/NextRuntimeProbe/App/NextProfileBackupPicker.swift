// SPDX-License-Identifier: 0BSD
import SwiftUI
import UIKit
import UniformTypeIdentifiers

/// Use the system document picker without relying on a file provider's custom
/// type registration. The importer still authenticates and validates the file
/// before it can become a separately confirmed restore candidate.
struct NextProfileBackupPicker: UIViewControllerRepresentable {
    let selected: (Result<URL, Error>) -> Void

    func makeCoordinator() -> Coordinator { Coordinator(selected: selected) }
    func makeUIViewController(context: Context) -> UIDocumentPickerViewController {
        Self.controller(coordinator: context.coordinator)
    }
    static func controller(coordinator: Coordinator) -> UIDocumentPickerViewController {
        // Backups are imported into private staging; never request editing of
        // an external original or depend on a provider's in-place bookmark.
        let picker = UIDocumentPickerViewController(forOpeningContentTypes: [.item], asCopy: true)
        picker.allowsMultipleSelection = false
        picker.shouldShowFileExtensions = true
        picker.delegate = coordinator
        return picker
    }
    func updateUIViewController(_ controller: UIDocumentPickerViewController, context: Context) {}

    @MainActor final class Coordinator: NSObject, UIDocumentPickerDelegate {
        private let selected: (Result<URL, Error>) -> Void
        private var completed = false
        init(selected: @escaping (Result<URL, Error>) -> Void) { self.selected = selected }
        private func finish(_ result: Result<URL, Error>) {
            guard !completed else { return }
            completed = true
            selected(result)
        }
        func documentPicker(_ controller: UIDocumentPickerViewController, didPickDocumentsAt urls: [URL]) {
            guard urls.count == 1, let url = urls.first, url.isFileURL else {
                finish(.failure(CocoaError(.fileReadUnsupportedScheme))); return
            }
            finish(.success(url))
        }
        func documentPickerWasCancelled(_ controller: UIDocumentPickerViewController) {
            finish(.failure(CocoaError(.userCancelled)))
        }
    }
}

/// Saving a backup must not depend on the availability of share-sheet activities.
/// The system copies the encrypted file; the original stays in private staging.
struct NextProfileBackupExportPicker: UIViewControllerRepresentable {
    let file: URL
    let selected: (Result<URL, Error>) -> Void

    func makeCoordinator() -> NextProfileBackupPicker.Coordinator {
        NextProfileBackupPicker.Coordinator(selected: selected)
    }
    func makeUIViewController(context: Context) -> UIDocumentPickerViewController {
        Self.controller(file: file, coordinator: context.coordinator)
    }
    static func controller(file: URL, coordinator: NextProfileBackupPicker.Coordinator) -> UIDocumentPickerViewController {
        let picker = UIDocumentPickerViewController(forExporting: [file], asCopy: true)
        picker.delegate = coordinator
        return picker
    }
    func updateUIViewController(_ controller: UIDocumentPickerViewController, context: Context) {}
}
