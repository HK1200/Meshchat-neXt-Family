// SPDX-License-Identifier: 0BSD
import SwiftUI

@main struct TextEntryChecksApp: App {
    var body: some Scene { WindowGroup { TextEntryRoot() } }
}
private struct TextEntryRoot: View {
    @State private var showing = false
    var body: some View {
        Button("Open synthetic form") { showing = true }
            .accessibilityIdentifier("open-form")
            .sheet(isPresented: $showing) { TextEntryForm() }
    }
}
private struct TextEntryForm: View {
    enum Field: Hashable { case host, decimal, number }
    @State private var host = "127.0.0.1"
    @State private var decimal = "914.875"
    @State private var number = "55162"
    @FocusState private var editing: Field?
    var body: some View {
        NavigationStack {
            Form {
                Text("Synthetic local values only. No network, accounts or radios.")
                TextField("Hostname", text: $host).keyboardType(.URL)
                    .textInputAutocapitalization(.never).autocorrectionDisabled()
                    .focused($editing, equals: .host).accessibilityIdentifier("host")
                TextField("Frequency in MHz", text: $decimal).keyboardType(.decimalPad)
                    .focused($editing, equals: .decimal).accessibilityIdentifier("decimal")
                TextField("Port", text: $number).keyboardType(.numberPad)
                    .focused($editing, equals: .number).accessibilityIdentifier("number")
            }
            .navigationTitle("Text entry check")
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    if editing != nil {
                        Button("Done typing") { editing = nil }
                            .accessibilityIdentifier("done-typing")
                    }
                }
            }
        }
    }
}
