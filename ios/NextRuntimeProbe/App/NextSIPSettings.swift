import SwiftUI
import UIKit

struct NextSIPSettings: View {
    let base: URL
    @Environment(\.dismiss) private var dismiss
    @State private var state: Snapshot?
    @State private var draft = NextSIPAccountDraft()
    @State private var target = ""
    @State private var showPassword = false
    @State private var busy = false
    @State private var error = ""
    @State private var message = ""
    private enum Field: Hashable { case target, label, user, host, port, password }
    @FocusState private var typing: Field?

    private struct Account: Decodable, Identifiable {
        let id: String; let label: String; let `extension`: String
        let host: String; let port: Int; let allowed_networks: [String]; let save_password: Bool
    }
    private struct Snapshot: Decodable {
        let account_management_available: Bool; let registered: Bool; let state: String
        let selected: String?; let accounts: [Account]; let error: String?
        let calling_available: Bool; let call_state: String; let call_id: String?
        let peer: String?; let muted: Bool?; let speaker: Bool?; let microphone_permission: String?
    }

    var body: some View {
        NavigationStack {
            Form {
                Section("SIP account") {
                    Text(state?.registered == true ? "SIP registered" : state?.state.replacingOccurrences(of: "_", with: " ").capitalized ?? "Loading…")
                        .accessibilityIdentifier("next-sip-status")
                    if state?.calling_available == false {
                        Text("Calling is not available in this build.").foregroundStyle(.secondary)
                    }
                    if let permission = state?.microphone_permission {
                        LabeledContent("Microphone", value: permission == "granted" ? "Allowed" : permission == "denied" ? "Allow in device settings" : "Requested when you place or answer a call")
                    }
                    if let problem = state?.error, !problem.isEmpty { Text(problem).foregroundStyle(.red) }
                    if !error.isEmpty { Text(error).foregroundStyle(.red) }
                    if !message.isEmpty { Text(message) }
                }
                if let state, state.calling_available {
                    Section("SIP call") {
                        if state.call_state == "idle" {
                            TextField("Extension or sip:user@provider", text: $target)
                                .textInputAutocapitalization(.never).autocorrectionDisabled().focused($typing, equals: .target)
                                .accessibilityIdentifier("next-sip-target")
                            Button("Call via SIP") { command(["op": "call", "target": target]) }
                                .disabled(busy || !state.registered || target.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                                .accessibilityIdentifier("next-sip-call")
                        } else {
                            LabeledContent("Call", value: state.call_state.capitalized)
                            Text(state.peer ?? "SIP call").textSelection(.enabled)
                            if state.call_state == "incoming" {
                                Button("Answer") { command(["op": "answer"]) }.accessibilityIdentifier("next-sip-answer")
                            }
                            Button("End call", role: .destructive) { command(["op": "hangup"]) }
                                .accessibilityIdentifier("next-sip-hangup")
                            Button(state.muted == true ? "Unmute" : "Mute") { command(["op": "mute", "value": state.muted != true]) }
                            if UIDevice.current.userInterfaceIdiom != .pad {
                                Button(state.speaker == true ? "Turn speaker off" : "Turn speaker on") {
                                    command(["op": "speaker", "value": state.speaker != true])
                                }
                            } else { Text("iPad uses the speaker or your connected headset.").font(.caption) }
                        }
                    }.disabled(busy)
                }
                // Keep the unsaved draft available while the service is
                // unavailable. Only the ready account service may commit it.
                if state != nil {
                    ForEach(state?.accounts ?? []) { account in
                        Section(account.label) {
                            LabeledContent("Address", value: "\(account.extension)@\(account.host):\(account.port)")
                            Button("Edit account") { edit(account) }
                            Button("Connect account") { command(["op": "connect", "id": account.id]) }
                            Button("Remove account", role: .destructive) { command(["op": "remove", "id": account.id]) }
                        }.disabled(busy || state?.account_management_available != true)
                    }
                    Section(draft.id.isEmpty ? "Add account" : "Edit account") {
                        TextField("Account label", text: $draft.label).focused($typing, equals: .label)
                            .accessibilityIdentifier("next-sip-label")
                        TextField("Extension", text: $draft.user).focused($typing, equals: .user)
                            .accessibilityIdentifier("next-sip-extension")
                        TextField("Provider hostname", text: $draft.host).focused($typing, equals: .host)
                            .accessibilityIdentifier("next-sip-host")
                        TextField("Port", text: $draft.port).keyboardType(.numberPad).focused($typing, equals: .port)
                            .accessibilityIdentifier("next-sip-port")
                        Group {
                            if showPassword { TextField("Password", text: $draft.password) }
                            else { SecureField("Password", text: $draft.password) }
                        }.focused($typing, equals: .password).textContentType(.password)
                            .accessibilityIdentifier("next-sip-password")
                        Toggle("Show password", isOn: $showPassword)
                        Toggle("Save password securely", isOn: $draft.savePassword)
                        Toggle("Wi-Fi", isOn: $draft.wifi)
                        Toggle("Mobile data", isOn: $draft.mobile)
                        Toggle("Ethernet", isOn: $draft.ethernet)
                        Button("Save account") {
                            guard let payload = draft.payload else { return }
                            command(payload, saved: true)
                        }.disabled(busy || state?.account_management_available != true || draft.payload == nil).accessibilityIdentifier("next-sip-save")
                        if !draft.id.isEmpty { Button("Add another account") { draft = NextSIPAccountDraft() } }
                    }.textInputAutocapitalization(.never).autocorrectionDisabled()
                    Section {
                        Button("Disconnect SIP") { command(["op": "disconnect"]) }
                            .disabled(busy || state?.account_management_available != true)
                        Text("Passwords are stored only in this app’s Keychain when saving is enabled. Choose the connections this account may use.")
                            .foregroundStyle(.secondary)
                    }
                }
            }
            .accessibilityIdentifier("next-sip-form")
            .navigationTitle("SIP accounts")
            .scrollDismissesKeyboard(.interactively)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) { Button("Done") { draft.password = ""; dismiss() } }
                // The iPad keyboard accessory can live in a separate window.
                // Keep dismissal in this sheet's navigation bar.
                ToolbarItem(placement: .topBarLeading) {
                    if typing != nil {
                        Button("Done typing") { typing = nil; FamilyKeyboard.dismiss() }
                            .accessibilityIdentifier("next-sip-done-typing")
                    }
                }
            }
            .task {
                while !Task.isCancelled {
                    if !busy {
                        do { state = try await fetch() }
                        catch { self.error = "SIP settings are unavailable. Check that neXt is running." }
                    }
                    do { try await Task.sleep(for: .seconds(2)) } catch { return }
                }
            }
        }
    }

    private func edit(_ account: Account) {
        draft = NextSIPAccountDraft(id: account.id, label: account.label, user: account.extension,
            host: account.host, port: String(account.port), password: "", savePassword: account.save_password,
            wifi: account.allowed_networks.contains("wifi"), mobile: account.allowed_networks.contains("mobile"),
            ethernet: account.allowed_networks.contains("ethernet"))
        message = "Leave the password blank to keep its saved value."
    }
    private func command(_ payload: [String: Any], saved: Bool = false) {
        guard !busy else { return }
        typing = nil; FamilyKeyboard.dismiss(); busy = true; error = ""; message = ""
        let submitted = draft
        var request = payload
        if let operation = payload["op"] as? String,
           ["answer", "hangup", "mute", "speaker", "hold", "dtmf"].contains(operation) {
            guard let id = state?.call_id, !id.isEmpty else { busy = false; error = "This call has ended."; return }
            request["call_id"] = id
        }
        let submittedRequest = request
        Task {
            defer { busy = false }
            do {
                state = try await fetch(submittedRequest)
                if saved {
                    if draft == submitted { draft = NextSIPAccountDraft() }
                    message = "SIP account saved"
                }
            } catch { self.error = "The SIP account action failed. Check the account and connection settings, then try again." }
        }
    }
    private func fetch(_ payload: [String: Any]? = nil) async throws -> Snapshot {
        let path = payload == nil ? "/api/v1/sip/status" : "/api/v1/sip/command"
        guard let url = URL(string: path, relativeTo: base) else { throw URLError(.badURL) }
        var request = URLRequest(url: url); request.timeoutInterval = 10
        if let payload {
            struct Token: Decodable { let csrf_token: String }
            guard let tokenURL = URL(string: "/api/v1/auth/csrf", relativeTo: base), let port = base.port else { throw URLError(.badURL) }
            let (data, response) = try await NextHTTP.shared.data(from: tokenURL)
            guard (response as? HTTPURLResponse)?.statusCode == 200 else { throw URLError(.badServerResponse) }
            let token = try JSONDecoder().decode(Token.self, from: data).csrf_token
            request.httpMethod = "POST"
            request.setValue(token, forHTTPHeaderField: "X-CSRF-Token")
            request.setValue("http://127.0.0.1:\(port)", forHTTPHeaderField: "Origin")
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try JSONSerialization.data(withJSONObject: payload)
        }
        let (data, response) = try await NextHTTP.shared.data(for: request)
        guard (response as? HTTPURLResponse)?.statusCode == 200 else { throw URLError(.badServerResponse) }
        return try JSONDecoder().decode(Snapshot.self, from: data)
    }
}
