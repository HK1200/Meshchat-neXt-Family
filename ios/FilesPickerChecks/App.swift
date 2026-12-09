// SPDX-License-Identifier: 0BSD
import SwiftUI
import WebKit

@main struct FilesPickerChecksApp: App {
    var body: some Scene { WindowGroup { FilesCheckRoot() } }
}
private struct FilesCheckWeb: UIViewRepresentable {
    func makeUIView(context: Context) -> WKWebView {
        let view = WKWebView()
        view.loadHTMLString("<main><h1>Private Files diagnostic</h1><p>Synthetic local content.</p></main>", baseURL: nil)
        return view
    }
    func updateUIView(_ view: WKWebView, context: Context) {}
}
private struct FilesCheckRoot: View {
    @State private var settings = false
    var body: some View {
        VStack { Button("Open fixture settings") { settings = true }.accessibilityIdentifier("open-fixture-settings"); FilesCheckWeb() }
            .sheet(isPresented: $settings) { FilesCheckSettings() }
    }
}
private struct FilesCheckSettings: View {
    @State private var file: URL?
    @State private var problem = ""
    var body: some View {
        NavigationStack {
            Form {
                Button("Prepare synthetic file") {
                    do {
                        let name = ProcessInfo.processInfo.environment["FILES_CHECK_METHOD"] ?? "check"
                        let path = FileManager.default.temporaryDirectory.appendingPathComponent("Owned-Files-\(name).nxtbackup")
                        try Data("Synthetic Files fixture; not an encrypted backup.".utf8).write(to: path, options: .atomic)
                        file = path
                    } catch { problem = error.localizedDescription }
                }.accessibilityIdentifier("prepare-fixture")
                Text(problem)
            }.navigationTitle("Fixture settings")
                .sheet(isPresented: Binding(get: { file != nil }, set: { if !$0 { file = nil } })) {
                    if let file { FilesCheckExport(file: file) }
                }
        }
    }
}
private struct FilesCheckExport: View {
    let file: URL
    @State private var selecting = false
    @State private var saved = false
    @State private var error = ""
    var body: some View {
        NavigationStack {
            VStack {
                Text("Synthetic fixture ready")
                Button("Save fixture to Files") { selecting = true }.accessibilityIdentifier("save-fixture")
                if saved { Text("Fixture saved through Files").accessibilityIdentifier("fixture-saved") }
                Text(error)
            }.navigationTitle("Private fixture")
                .sheet(isPresented: $selecting) {
                    NextProfileBackupExportPicker(file: file) { result in
                        selecting = false
                        switch result {
                        case .success: saved = true
                        case .failure(let value): error = value.localizedDescription
                        }
                    }
                }
        }
    }
}
