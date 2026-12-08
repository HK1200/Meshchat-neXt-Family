// SPDX-License-Identifier: 0BSD
import Foundation
import UniformTypeIdentifiers

// Item-provider cancellation can execute provider-owned handlers. Keep that
// external cleanup off the UI actor and retain its owner until cleanup ends.
// This immutable handoff is used by exactly one background task.
private final class NextContactPasteCleanup: @unchecked Sendable {
    let provider: NSItemProvider?
    let progresses: [Progress]

    init(provider: NSItemProvider?, progresses: [Progress]) {
        self.provider = provider
        self.progresses = progresses
    }

    func cancel() {
        for progress in progresses { progress.cancel() }
        withExtendedLifetime(provider) {}
    }
}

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
        var fallbackProgress: Progress?
        private var fallback: Task<Void, Never>?
        typealias DataLoad = (NSItemProvider, @escaping (Data?, Bool) -> Void) -> Progress
        typealias StringLoad = (NSItemProvider, @escaping (String?, Bool) -> Void) -> Progress
        private let dataLoad: DataLoad
        private let stringLoad: StringLoad
        private let fallbackDelay: Duration

        init(fallbackDelay: Duration = .seconds(1),
             dataLoad: @escaping DataLoad = { provider, completion in
                 provider.loadDataRepresentation(forTypeIdentifier: UTType.utf8PlainText.identifier) { data, error in
                     completion(data, error != nil)
                 }
             },
             stringLoad: @escaping StringLoad = { provider, completion in
                 provider.loadObject(ofClass: NSString.self) { object, error in
                     completion(object as? String, error != nil)
                 }
             }) {
            self.fallbackDelay = fallbackDelay
            self.dataLoad = dataLoad
            self.stringLoad = stringLoad
        }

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
                        progress = dataLoad(provider) { [weak self] data, failed in
                            Task { @MainActor in self?.received(data, failed: failed) }
                        }
                        if strings {
                            // Some explicit text providers stall in conversion
                            // to Data. Ask the same item for its native string;
                            // the original deadline and size checks still apply.
                            fallback = Task { [weak self] in
                                guard let delay = self?.fallbackDelay else { return }
                                do { try await Task.sleep(for: delay) } catch { return }
                                guard let self, !Task.isCancelled, self.result == nil,
                                      let provider = self.provider else { return }
                                self.fallbackProgress = self.stringLoad(provider) { [weak self] value, failed in
                                    Task { @MainActor in self?.receivedFallback(value, failed: failed) }
                                }
                            }
                        }
                    } else if strings {
                        progress = stringLoad(provider) { [weak self] value, failed in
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

        private func receivedFallback(_ value: String?, failed: Bool) {
            // An unavailable alternative must not discard a still-pending
            // primary read. Only a valid bounded string can win that race.
            guard !failed, let value, !value.isEmpty, value.utf8.count <= 16_384 else { return }
            received(value, failed: false)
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
            fallback?.cancel(); fallback = nil
            let cleanup = NextContactPasteCleanup(provider: provider,
                progresses: [progress, fallbackProgress].compactMap { $0 })
            progress = nil; fallbackProgress = nil; provider = nil
            // Deliver the bounded result before provider-owned cleanup. A slow
            // cancellation handler must not freeze Paste, Cancel or rendering.
            pending?.resume(with: result)
            Task.detached(priority: .utility) { cleanup.cancel() }
        }
    }
}
