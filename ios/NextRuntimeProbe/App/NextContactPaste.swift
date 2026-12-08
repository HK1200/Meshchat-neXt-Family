// SPDX-License-Identifier: 0BSD
import CoreTransferable
import Foundation
import UniformTypeIdentifiers

/// Let the system Paste button authorize and transfer the selected item's
/// text or URL before invoking the UI. Proxy conversions do no I/O and retain
/// only a bounded value; oversized data becomes a visible validation result.
struct NextContactPastePayload: Transferable, Sendable {
    enum Content: Sendable { case text(String), unreadable, tooLarge }
    let content: Content

    init(text: String) {
        if text.isEmpty { content = .unreadable }
        else if text.utf8.count > 16_384 { content = .tooLarge }
        else { content = .text(text) }
    }
    init(url: URL) { self.init(text: url.absoluteString) }

    static var transferRepresentation: some TransferRepresentation {
        ProxyRepresentation(importing: { (text: String) in Self(text: text) })
        ProxyRepresentation(importing: { (url: URL) in Self(url: url) })
    }
}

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

    /// Validate only values already delivered by the explicit system Paste
    /// control. This performs no pasteboard read or provider conversion.
    static func readTransferred(_ values: [NextContactPastePayload]) throws -> String {
        guard values.count == 1, let value = values.first else { throw Failure.oneCode }
        switch value.content {
        case .text(let code): return code
        case .unreadable: throw Failure.unreadable
        case .tooLarge: throw Failure.tooLarge
        }
    }

    /// Start the provider request inside the explicit system Paste action.
    /// Waiting for its result can happen later, without deferring the initial
    /// request past the action that supplied and authorized the item.
    static func begin(_ providers: [NSItemProvider], timeout: Duration = .seconds(15)) throws -> Reader {
        guard providers.count == 1, let provider = providers.first else { throw Failure.oneCode }
        let reader = Reader()
        try reader.start(provider, timeout: timeout)
        return reader
    }

    static func read(_ providers: [NSItemProvider], timeout: Duration = .seconds(15)) async throws -> String {
        let reader = try begin(providers, timeout: timeout)
        return try await reader.value()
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
        private var started = false
        private var allowsStringFallback = false
        private var fallbackStarted = false
        private var primaryUnavailable = false
        private var fallbackFailure: Failure?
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
            try start(provider, timeout: timeout)
            return try await value()
        }

        func start(_ provider: NSItemProvider, timeout: Duration) throws {
            try Task.checkCancellation()
            guard !started, result == nil else { return }
            let utf8 = provider.hasItemConformingToTypeIdentifier(UTType.utf8PlainText.identifier)
            let strings = provider.canLoadObject(ofClass: NSString.self)
            guard utf8 || strings || provider.canLoadObject(ofClass: NSURL.self) else { throw Failure.unsupported }
            // The explicit Paste action supplied this item. Keep its remote
            // representation owner alive until completion or cancellation.
            started = true
            self.provider = provider
            allowsStringFallback = utf8 && strings
            deadline = Task { [weak self] in
                do { try await Task.sleep(for: timeout) } catch { return }
                self?.finish(.failure(Failure.timedOut))
            }
            if utf8 {
                progress = dataLoad(provider) { [weak self] data, failed in
                    Task { @MainActor in self?.received(data, failed: failed) }
                }
                if allowsStringFallback {
                    fallback = Task { [weak self] in
                        guard let delay = self?.fallbackDelay else { return }
                        do { try await Task.sleep(for: delay) } catch { return }
                        guard !Task.isCancelled else { return }
                        self?.startStringFallback()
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

        func value() async throws -> String {
            try await withTaskCancellationHandler {
                if Task.isCancelled { finish(.failure(CancellationError())) }
                if let result { return try result.get() }
                guard started else { throw Failure.unreadable }
                return try await withCheckedThrowingContinuation { continuation in
                    // An immediate provider response or cancellation can arrive
                    // before the caller begins waiting. Deliver it exactly once.
                    if let result { continuation.resume(with: result); return }
                    self.continuation = continuation
                    if Task.isCancelled { finish(.failure(CancellationError())) }
                }
            } onCancel: {
                Task { @MainActor in self.finish(.failure(CancellationError())) }
            }
        }

        private func startStringFallback() {
            guard allowsStringFallback, !fallbackStarted, result == nil,
                  let provider else { return }
            fallbackStarted = true
            fallback?.cancel(); fallback = nil
            fallbackProgress = stringLoad(provider) { [weak self] value, failed in
                Task { @MainActor in self?.receivedFallback(value, failed: failed) }
            }
        }

        private func receivedFallback(_ value: String?, failed: Bool) {
            guard result == nil else { return }
            guard !failed, let value, !value.isEmpty else {
                fallbackFailure = .unreadable
                if primaryUnavailable { finish(.failure(Failure.unreadable)) }
                return
            }
            guard value.utf8.count <= 16_384 else {
                fallbackFailure = .tooLarge
                if primaryUnavailable { finish(.failure(Failure.tooLarge)) }
                return
            }
            received(value, failed: false)
        }

        private func unavailableData() {
            guard result == nil else { return }
            guard allowsStringFallback else { finish(.failure(Failure.unreadable)); return }
            primaryUnavailable = true
            if let fallbackFailure { finish(.failure(fallbackFailure)); return }
            // An unavailable data conversion must not cancel the same explicit
            // item's valid string representation before it has been requested.
            startStringFallback()
        }

        func received(_ data: Data?, failed: Bool) {
            guard result == nil else { return }
            guard !failed, let data, !data.isEmpty else { unavailableData(); return }
            guard data.count <= 16_384 else { finish(.failure(Failure.tooLarge)); return }
            guard let value = String(data: data, encoding: .utf8) else { unavailableData(); return }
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
