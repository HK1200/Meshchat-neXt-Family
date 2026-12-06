// SPDX-License-Identifier: 0BSD
import SwiftUI

struct NextOfflinePageSettings: View {
    let base: URL
    @Environment(\.dismiss) private var dismiss
    @State private var enabled = false
    @State private var original = false
    @State private var state: NextOfflinePageState?
    @State private var saving = false
    @State private var message = ""
    @State private var failure = ""

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    if let state {
                        Text(state.status).accessibilityIdentifier("next-offline-pages-status")
                        LabeledContent("Pages waiting", value: String(state.queued))
                        LabeledContent("Nodes declining archiving", value: String(state.optOuts))
                        if !state.lastResult.isEmpty { Text(state.lastResult).foregroundStyle(.secondary) }
                    }
                    if !message.isEmpty { Text(message) }
                    if !failure.isEmpty { Text(failure).foregroundStyle(.red) }
                    Toggle("Save discovered pages automatically", isOn: $enabled)
                        .accessibilityIdentifier("next-offline-pages-enabled")
                        .disabled(state?.available != true || saving)
                } header: {
                    Text("Offline Nomad pages")
                } footer: {
                    Text("Off by default. Saves small pages from discovered nearby nodes while neXt can run. Uses your network or radio. Page requests do not share your contact identity. Stops automatic requests when turned off. Existing saved pages are kept in Archives.")
                }
                Section {
                    Text("One request per node each day, up to six requests per hour. Uses existing routes within four hops and skips slow links. A node’s no-archive preference is remembered.")
                        .foregroundStyle(.secondary)
                }
            }
            .navigationTitle("Offline pages")
            .accessibilityIdentifier("next-offline-pages-form")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(enabled == original ? "Done" : "Cancel") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Save") { Task { await save() } }
                        .disabled(state?.available != true || saving)
                        .accessibilityIdentifier("next-offline-pages-save")
                }
            }
            .task {
                while !Task.isCancelled {
                    do {
                        let value = try await fetch()
                        if state == nil || enabled == original {
                            enabled = value.enabled; original = value.enabled
                        }
                        state = value
                        failure = ""
                    } catch {
                        if state == nil { failure = "Offline page settings are unavailable. Check that neXt is running." }
                    }
                    do { try await Task.sleep(for: .seconds(3)) } catch { return }
                }
            }
        }
    }

    @MainActor private func save() async {
        saving = true; failure = ""; message = ""
        let submitted = enabled
        defer { saving = false }
        do {
            let value = try await fetch(enabled: submitted)
            state = value; original = value.enabled
            if enabled == submitted { enabled = value.enabled }
            message = "Offline page settings saved"
        } catch { failure = "The setting could not be saved. Check the connection and try again." }
    }

    private func fetch(enabled: Bool? = nil) async throws -> NextOfflinePageState {
        guard let endpoint = URL(string: "/api/v1/preview/nomad-crawler", relativeTo: base) else { throw URLError(.badURL) }
        var request = URLRequest(url: endpoint)
        request.timeoutInterval = 10
        request.cachePolicy = .reloadIgnoringLocalCacheData
        if let enabled {
            struct Token: Decodable { let csrf_token: String }
            let tokenURL = URL(string: "/api/v1/auth/csrf", relativeTo: base)!
            var tokenRequest = URLRequest(url: tokenURL)
            tokenRequest.timeoutInterval = 10
            let (data, response) = try await NextHTTP.shared.data(for: tokenRequest)
            guard (response as? HTTPURLResponse)?.statusCode == 200,
                  let port = base.port else { throw URLError(.badServerResponse) }
            let token = try JSONDecoder().decode(Token.self, from: data).csrf_token
            request.httpMethod = "POST"
            request.setValue("http://127.0.0.1:\(port)", forHTTPHeaderField: "Origin")
            request.setValue(token, forHTTPHeaderField: "X-CSRF-Token")
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try JSONEncoder().encode(["enabled": enabled])
        }
        let (data, response) = try await NextHTTP.shared.data(for: request)
        guard (response as? HTTPURLResponse)?.statusCode == 200 else { throw URLError(.badServerResponse) }
        return try NextOfflinePageState.decode(data)
    }
}
