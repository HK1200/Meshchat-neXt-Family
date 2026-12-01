import SwiftUI

struct NextMyContactQR: View {
    private enum Format: Hashable { case lxmf, family }
    let address: String
    let base: URL?
    @Environment(\.dismiss) private var dismiss
    @State private var format: Format = .lxmf
    @State private var familyPayload: String?
    @State private var loading = false
    @State private var error = ""
    @State private var importing = false
    @StateObject private var preview = NextContactQRPreview()
    @State private var cardRequest = UUID()

    private var payload: String? {
        guard address.range(of: "^[a-fA-F0-9]{32}$", options: .regularExpression) != nil else { return nil }
        return format == .lxmf ? "lxmf://" + address.lowercased() : familyPayload
    }
    private var image: UIImage? { preview.renderedPayload == payload ? preview.image : nil }
    private var renderError: String { preview.problem ?? "" }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 16) {
                    Picker("Contact code format", selection: $format) {
                        Text("Reticulum messaging").tag(Format.lxmf)
                        Text("Family contact").tag(Format.family)
                    }
                    .pickerStyle(.segmented)
                    .accessibilityIdentifier("my-contact-code-format")
                    if let image, let payload {
                        Image(uiImage: image)
                            .interpolation(.none)
                            .resizable()
                            .scaledToFit()
                            .frame(width: 240, height: 240)
                            .padding(24)
                            .background(.white)
                            .accessibilityLabel(format == .lxmf ? "Reticulum messaging contact QR code" : "Family Reticulum contact QR code")
                            .accessibilityIdentifier(format == .lxmf ? "my-lxmf-qr-image" : "my-family-qr-image")
                        Text(format == .lxmf
                             ? "Scan this code on the other device to add your Reticulum messaging address. In Family, use Guardian settings to review and approve the contact."
                             : "In Family, scan this code in Guardian settings to add your device name and Reticulum messaging address. It also adds your voice address when Reticulum calling is enabled. The guardian reviews and approves the contact.")
                            .multilineTextAlignment(.center)
                        Text(address)
                            .font(.caption.monospaced())
                            .textSelection(.enabled)
                        ShareLink(item: payload) {
                            Label("Share contact code", systemImage: "square.and.arrow.up")
                        }
                    } else if loading || preview.preparing || (payload != nil && renderError.isEmpty) {
                        ProgressView("Preparing contact card…")
                    } else {
                        ContentUnavailableView("Contact code unavailable", systemImage: "qrcode",
                            description: Text(error.isEmpty ? (renderError.isEmpty ? "Wait for your Reticulum identity, then try again." : renderError) : error))
                        Button("Try again") {
                            if format == .family { Task { await loadFamilyCard() } }
                            else { preview.load(payload) }
                        }
                    }
                }
                .padding()
                .frame(maxWidth: .infinity)
            }
            .navigationTitle("My contact QR")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    if base != nil {
                        Button("Add contact", systemImage: "person.badge.plus") { importing = true }
                            .accessibilityIdentifier("next-import-contact")
                    }
                }
                ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } }
            }
            .sheet(isPresented: $importing) { if let base { NextContactImport(base: base) } }
            .task(id: format) {
                if format == .family { await loadFamilyCard() }
            }
            .onAppear { preview.load(payload) }
            .onChange(of: payload) { _, selected in preview.load(selected) }
            .onChange(of: format) { _, selected in
                if selected != .family { cardRequest = UUID(); loading = false }
            }
            .onDisappear { preview.cancel() }
        }
    }

    @MainActor private func loadFamilyCard() async {
        let request = UUID(); cardRequest = request
        familyPayload = nil; error = ""; loading = true
        defer { if cardRequest == request { loading = false } }
        do {
            guard let base, var components = URLComponents(url: base, resolvingAgainstBaseURL: false) else {
                throw URLError(.notConnectedToInternet)
            }
            components.path = "/api/v1/preview/contact-card"
            components.query = nil; components.fragment = nil
            guard let endpoint = components.url else { throw URLError(.badURL) }
            let (data, response) = try await NextHTTP.shared.data(from: endpoint)
            guard (response as? HTTPURLResponse)?.statusCode == 200 else { throw URLError(.badServerResponse) }
            let card = try NextFamilyCard.payload(from: data, expectedAddress: address)
            guard !Task.isCancelled, cardRequest == request, format == .family else { return }
            familyPayload = card
        } catch {
            guard !Task.isCancelled, cardRequest == request, format == .family else { return }
            self.error = "The contact card could not be loaded. Your plain Reticulum messaging code is still available."
        }
    }
}
