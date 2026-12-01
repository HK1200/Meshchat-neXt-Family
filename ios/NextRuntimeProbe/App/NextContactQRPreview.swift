// SPDX-License-Identifier: 0BSD
import Combine
import Foundation
import UIKit

/// Own the render until the contact sheet disappears. SwiftUI may cancel a
/// presentation task while the sheet is settling; that must not strand a spinner.
@MainActor
final class NextContactQRPreview: ObservableObject {
    typealias Render = @Sendable (String) async -> Data?
    @Published private(set) var image: UIImage?
    @Published private(set) var renderedPayload: String?
    @Published private(set) var preparing = false
    @Published private(set) var problem: String?
    private let render: Render
    private var requestedPayload: String?
    private var generation: UInt64 = 0
    private var worker: Task<Void, Never>?

    init(render: @escaping Render = { await FamilyContactQRRenderer.shared.image(for: $0) }) {
        self.render = render
    }

    func load(_ payload: String?) {
        guard let payload, !payload.isEmpty else { cancel(); return }
        if requestedPayload == payload && (preparing || (renderedPayload == payload && image != nil)) { return }
        cancel()
        requestedPayload = payload
        preparing = true
        let current = generation
        let render = self.render
        worker = Task { @MainActor [weak self] in
            let png = await render(payload)
            guard !Task.isCancelled, let self, self.generation == current else { return }
            self.worker = nil
            self.preparing = false
            guard let png, let image = UIImage(data: png) else {
                self.problem = "Could not generate the contact QR. Try again."
                return
            }
            self.image = image
            self.renderedPayload = payload
        }
    }

    func cancel() {
        generation &+= 1
        worker?.cancel()
        worker = nil
        requestedPayload = nil
        image = nil
        renderedPayload = nil
        preparing = false
        problem = nil
    }
}
