import SwiftUI
import Foundation

struct FamilyOwnContactQR: View {
    @ObservedObject var family: FamilyModel
    @State private var code: UIImage?
    @State private var payload: String?
    @State private var error: String?

    var body: some View {
        ScrollView {
            if family.unlocked {
                VStack(spacing: 16) {
                    if let code, let payload {
                        Image(uiImage: code)
                            .interpolation(.none)
                            .resizable()
                            .scaledToFit()
                            .frame(maxWidth: 320)
                            .padding(20)
                            .background(.white)
                            .accessibilityLabel("My contact QR code")
                            .accessibilityIdentifier("family-own-contact-qr")
                        Text("On the other device, open Guardian settings and scan this code to review the contact.")
                            .multilineTextAlignment(.center)
                        if let address = family.state?.address, !address.isEmpty {
                            Text(address)
                                .font(.caption.monospaced())
                                .textSelection(.enabled)
                                .accessibilityIdentifier("family-own-lxmf-address")
                        }
                        ShareLink(item: payload) { Label("Share contact code", systemImage: "square.and.arrow.up") }
                    } else if let error {
                        Text(error)
                        Button("Try again") { Task { await loadCode() } }
                    } else {
                        ProgressView("Preparing contact QR")
                    }
                }
                .frame(maxWidth: .infinity)
                .padding()

            }
        }
        .navigationTitle("My contact QR")
        // Keep loading attached to the screen, not to the conditional loading/
        // image content. Ordinary model refreshes must not restart that work.
        .task(id: family.unlocked) {
            if family.unlocked { await loadCode() }
            else { code = nil; payload = nil; error = nil }
        }
    }

    private func trace(_ phase: String) {
        #if DEBUG
        // Synthetic-test diagnostics contain no payload, name, address or key.
        if ProcessInfo.processInfo.arguments.contains("--isolated-family-test") {
            NSLog("Family own-contact QR phase: %@", phase)
        }
        #endif
    }

    @MainActor private func loadCode() async {
        error = nil; code = nil; payload = nil
        do {
            trace("requesting card")
            guard let text = try await family.ownContactCard() else {
                trace("card unavailable")
                if !Task.isCancelled, family.unlocked {
                    error = "Contact details are not ready. Try again."
                }
                return
            }
            trace("rendering code")
            let png = await FamilyContactQRRenderer.shared.image(for: text)
            guard !Task.isCancelled, family.unlocked else {
                trace("cancelled before display")
                return
            }
            guard let png, let image = UIImage(data: png) else {
                trace("render failed")
                error = "Could not generate the contact QR."
                return
            }
            code = image
            payload = text
            trace("ready")
        } catch {
            trace("request failed")
            if !Task.isCancelled, family.unlocked { self.error = error.localizedDescription }
        }
    }
}
