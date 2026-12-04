// SPDX-License-Identifier: 0BSD
import Foundation
import UniformTypeIdentifiers

/// Read only item providers delivered by Apple's explicit Paste button. No
/// background pasteboard access or copied text is retained in diagnostics.
@MainActor
enum NextContactPaste {
    enum Failure: LocalizedError {
        case oneCode, unsupported, unreadable, tooLarge, timedOut
        var errorDescription: String? {
            switch self {
            case .oneCode: "Copy and paste one Reticulum contact code at a time."
            case .unsupported: "The copied item is not a contact code. Copy its text or choose a QR image."
            case .unreadable: "The copied contact code could not be read. Copy it again or choose a QR image."
            case .tooLarge: "The copied text is too large for a contact code. Copy only the contact code."
            case .timedOut: "Reading the copied code timed out. Copy it again or choose a QR image."
            }
        }
    }

    static func read(_ providers: [NSItemProvider], timeout: Duration = .seconds(15)) async throws -> String {
        guard providers.count == 1, let provider = providers.first else { throw Failure.oneCode }
        return try await Reader().read(provider, timeout: timeout)
    }

    @MainActor
    final class Reader {
        var continuation: CheckedContinuation<String, Error>?
        private var result: Result<String, Error>?
        var provider: NSItemProvider?
        var progress: Progress?
        var deadline: Task<Void, Never>?

        func read(_ provider: NSItemProvider, timeout: Duration) async throws -> String {
            try Task.checkCancellation()
            if let result { return try result.get() }
            let utf8 = provider.hasItemConformingToTypeIdentifier(UTType.utf8PlainText.identifier)
            let strings = provider.canLoadObject(ofClass: NSString.self)
            guard utf8 || strings || provider.canLoadObject(ofClass: NSURL.self) else { throw Failure.unsupported }
            // The explicit Paste action supplied this item. Keep its remote
            // representation owner alive until completion or cancellation.
            self.provider = provider
            return try await withTaskCancellationHandler {
                try Task.checkCancellation()
                return try await withCheckedThrowingContinuation { continuation in
                    // Cancellation can reach the main actor before this
                    // continuation is installed. Retain and deliver it once.
                    if let result {
                        continuation.resume(with: result)
                        return
                    }
                    self.continuation = continuation
                    guard !Task.isCancelled else {
                        finish(.failure(CancellationError()))
                        return
                    }
                    deadline = Task { [weak self] in
                        do { try await Task.sleep(for: timeout) } catch { return }
                        self?.finish(.failure(Failure.timedOut))
                    }
                    if utf8 {
                        // The native pasteboard advertises UTF-8 directly.
                        // Read that representation without an NSString bridge.
                        progress = provider.loadDataRepresentation(forTypeIdentifier: UTType.utf8PlainText.identifier) { [weak self] data, error in
                            let failed = error != nil
                            Task { @MainActor in self?.received(data, failed: failed) }
                        }
                    } else if strings {
                        progress = provider.loadObject(ofClass: NSString.self) { [weak self] object, error in
                            let value = object as? String
                            let failed = error != nil
                            Task { @MainActor in self?.received(value, failed: failed) }
                        }
                    } else {
                        progress = provider.loadObject(ofClass: NSURL.self) { [weak self] object, error in
                            let value = (object as? URL)?.absoluteString
                            let failed = error != nil
                            Task { @MainActor in self?.received(value, failed: failed) }
                        }
                    }
                }
            } onCancel: {
                Task { @MainActor in self.finish(.failure(CancellationError())) }
            }
        }

        func received(_ data: Data?, failed: Bool) {
            guard !failed, let data, !data.isEmpty else { finish(.failure(Failure.unreadable)); return }
            guard data.count <= 16_384 else { finish(.failure(Failure.tooLarge)); return }
            guard let value = String(data: data, encoding: .utf8) else { finish(.failure(Failure.unreadable)); return }
            received(value, failed: false)
        }

        func received(_ value: String?, failed: Bool) {
            guard !failed, let value, !value.isEmpty else { finish(.failure(Failure.unreadable)); return }
            guard value.utf8.count <= 16_384 else { finish(.failure(Failure.tooLarge)); return }
            finish(.success(value))
        }

        func finish(_ result: Result<String, Error>) {
            guard self.result == nil else { return }
            self.result = result
            let pending = continuation
            continuation = nil
            deadline?.cancel(); deadline = nil
            progress?.cancel(); progress = nil
            provider = nil
            pending?.resume(with: result)
        }
    }
}
