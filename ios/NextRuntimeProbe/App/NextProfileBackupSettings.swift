// SPDX-License-Identifier: 0BSD
import SwiftUI
import UIKit

struct NextProfileBackupSettings: View {
    @Environment(\.dismiss) private var dismiss
    @State private var password = ""
    @State private var confirmation = ""
    @State private var error = ""
    @State private var notice = ""
    @State private var visible = false
    private enum Field: Hashable { case password, confirmation }
    @FocusState private var focused: Field?
    @State private var busy = false
    @State private var confirmRestore = false
    @State private var work: Task<Void, Never>?
    private enum Presentation: Identifiable {
        case export(URL), importArchive
        var id: String { switch self { case .export: "export"; case .importArchive: "import" } }
    }
    @State private var presentation: Presentation?
    @State private var exportFolder: URL?
    @State private var candidate: NextProfileBackupOperations.Import?
    @State private var candidateAddress = ""
    @State private var pending: NextProfileRecovery.Pending?
    @State private var retained: [NextProfileRecovery.Retained] = []
    private var version: String { Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "0.0.0" }
    private var validPassword: Bool { NextEncryptedArchive.acceptsPassword(password) }
    var body: some View {
        NavigationStack {
            ScrollViewReader { reader in
                Form {
                    Section("Private app backup") {
                        Text("Save your Reticulum identity, contacts, conversations, received files and app settings in one encrypted file.")
                        Text("Saved passwords, push enrollment and Bluetooth pairing stay on this device. Location sharing stays stopped after a restore. Backups support up to 2 GB, including downloaded maps.")
                            .font(.footnote).foregroundStyle(.secondary)
                    }
                    Section("Backup password") {
                        if visible { TextField("Long backup passphrase", text: $password).focused($focused, equals: .password).accessibilityIdentifier("next-profile-password") }
                        else { SecureField("Long backup passphrase", text: $password).focused($focused, equals: .password).accessibilityIdentifier("next-profile-password") }
                        Text(NextEncryptedArchive.passwordGuidance).font(.footnote).foregroundStyle(.secondary)
                        if !password.isEmpty && !validPassword {
                            Text(password.utf8.count < NextEncryptedArchive.minimumPasswordBytes
                                 ? "Make the passphrase longer. Use at least 20 letters or numbers."
                                 : "Shorten the passphrase. Symbols and other languages can reach the encryption limit sooner.")
                                .font(.footnote).foregroundStyle(.red).accessibilityIdentifier("next-profile-password-guidance")
                        }
                        Button {
                            finishTyping()
                            visible.toggle()
                        } label: {
                            Label(visible ? "Hide password" : "Show password",
                                  systemImage: visible ? "eye.slash" : "eye")
                        }
                        .accessibilityIdentifier("next-profile-password-visibility")
                        .accessibilityLabel(visible ? "Hide password" : "Show password")
                        Text("Keep this password. neXt cannot recover a forgotten backup password.").font(.footnote).foregroundStyle(.secondary)
                    }.textInputAutocapitalization(.never).autocorrectionDisabled()
                    Section("Save a backup") {
                        SecureField("Confirm backup password", text: $confirmation).focused($focused, equals: .confirmation).textInputAutocapitalization(.never).autocorrectionDisabled().accessibilityIdentifier("next-profile-confirm-password")
                        Button("Create encrypted backup", action: export)
                            .disabled(busy || !validPassword || confirmation != password)
                            .accessibilityIdentifier("next-profile-export")
                    }
                    Section("Restore a backup") {
                        Button("Choose encrypted backup") { finishTyping(); presentation = .importArchive }
                            .disabled(busy || !validPassword || pending != nil)
                            .accessibilityIdentifier("next-profile-import")
                        if let candidate {
                            Text("Backup from \(candidate.manifest.created.formatted(date: .abbreviated, time: .shortened)) · neXt \(candidate.manifest.appVersion)")
                            Text(candidateAddress).font(.caption.monospaced()).textSelection(.enabled)
                            Button("Restore after restart") { confirmRestore = true }
                                .disabled(busy).accessibilityIdentifier("next-profile-prepare-restore")
                            Button("Discard selected backup", role: .destructive) { discardCandidate() }.disabled(busy)
                        }
                        if pending != nil {
                            Text("Restore prepared. Close neXt from the app switcher, then reopen it. Your current setup is retained on this device.")
                                .accessibilityIdentifier("next-profile-pending")
                            Button("Cancel pending restore") {
                                do { try store().cancel(); pending = nil; notice = "Restore canceled. Your current setup is unchanged." }
                                catch { report(error) }
                            }.disabled(busy).accessibilityIdentifier("next-profile-cancel")
                        }
                    }.id("next-profile-restore-review")
                    if !retained.isEmpty {
                        Section("Previous setups kept on this device") {
                            Text("Restoring makes a new copy. The saved setup remains available afterward.").font(.footnote).foregroundStyle(.secondary)
                            ForEach(retained) { previous in
                                Button("Review setup saved \(previous.saved.formatted(date: .abbreviated, time: .shortened))") { loadRetained(previous.id) }
                                    .disabled(busy || pending != nil)
                            }
                        }
                    }
                    if busy { Section { ProgressView("Preparing private backup…"); Button("Cancel") { work?.cancel() } } }
                    if !notice.isEmpty { Section { Text(notice).accessibilityIdentifier("next-profile-notice") } }
                    if !error.isEmpty { Section { Text(error).foregroundStyle(.red).accessibilityIdentifier("next-profile-error") }.id("next-profile-error") }
                }
                .navigationTitle("Private app backup")
                .accessibilityIdentifier("next-profile-backup-form")
                .toolbar {
                    ToolbarItem(placement: .confirmationAction) { Button("Done") { finishTyping(); dismiss() }.disabled(busy) }
                    ToolbarItem(placement: .cancellationAction) {
                        if focused != nil {
                            Button("Done typing", action: finishTyping)
                                .accessibilityIdentifier("next-profile-done-typing")
                        }
                    }
                    ToolbarItemGroup(placement: .keyboard) {
                        Spacer()
                        Button("Done typing", action: finishTyping)
                            .accessibilityIdentifier("next-profile-keyboard-done-typing")
                    }
                }
                .submitLabel(.done)
                .onSubmit { finishTyping() }
                .task { do { let value = try store(); pending = try value.pending(); retained = try value.retained() } catch { report(error) } }
                .sheet(item: $presentation, onDismiss: { cleanup(exportFolder); exportFolder = nil }) { current in
                    switch current {
                    case .export(let file): NextProfileBackupShare(file: file)
                    case .importArchive:
                        NextProfileBackupPicker { result in
                            presentation = nil
                            switch result { case .success(let url): load(url); case .failure(let problem): report(problem) }
                        }
                    }
                }
                .alert("Restore this app backup?", isPresented: $confirmRestore) {
                    Button("Prepare restore", role: .destructive, action: stage)
                    Button("Cancel", role: .cancel) {}
                } message: {
                    Text("This replaces neXt’s current identity, conversations and settings after a full restart. The original setup is retained on this device. Only restore a backup you trust.")
                }
                .onDisappear { work?.cancel(); discardCandidate(); cleanup(exportFolder) }
                .task(id: candidateAddress) {
                    guard !candidateAddress.isEmpty else { return }
                    // A selected archive adds its review rows to the lazy Form.
                    // Reveal that explicit confirmation after the next layout turn.
                    await Task.yield()
                    guard !Task.isCancelled, !candidateAddress.isEmpty else { return }
                    withAnimation { reader.scrollTo("next-profile-restore-review", anchor: .top) }
                }
                .task(id: error) {
                    guard !error.isEmpty else { return }
                    await Task.yield()
                    guard !Task.isCancelled, !error.isEmpty else { return }
                    withAnimation { reader.scrollTo("next-profile-error", anchor: .center) }
                }
            }
        }
    }
    private func store() throws -> NextProfileRecovery {
        try NextProfileRecovery(support: NextIdentityRecovery.support(), identityDirectory: NextIdentityRecovery.identityDirectoryName)
    }
    private func cache() throws -> URL {
        try FileManager.default.url(for: .cachesDirectory, in: .userDomainMask, appropriateFor: nil, create: true)
    }
    private func finishTyping() {
        focused = nil
        FamilyKeyboard.dismiss()
    }
    private func export() {
        finishTyping()
        guard validPassword, confirmation == password, !busy else { return }
        do {
            let supportURL = try NextIdentityRecovery.support(), cacheURL = try cache(), secret = password, appVersion = version
            let directory = NextIdentityRecovery.identityDirectoryName
            let trace = NextProfileBackupTrace()
            let preferences = ["tcpHost", "tcpPort", "testAddress", "tcpPeers"].reduce(into: [String: String]()) { values, key in
                if let value = UserDefaults.standard.string(forKey: key) { values[key] = value }
            }
            busy = true; error = ""; notice = ""
            work = Task { @MainActor in
                defer { busy = false }
                do {
                    let value = try await background { try NextProfileBackupOperations.export(support: supportURL, cache: cacheURL, preferences: preferences, appVersion: appVersion, password: secret, identityDirectory: directory, trace: trace) }
                    if Task.isCancelled { cleanup(value.folder); throw CancellationError() }
                    exportFolder = value.folder; presentation = .export(value.archive)
                    password = ""; confirmation = ""
                } catch { report(error, trace: trace) }
            }
        } catch { report(error) }
    }
    private func load(_ url: URL) {
        guard validPassword, !busy else { return }
        do {
            let cacheURL = try cache(), secret = password, appVersion = version
            busy = true; error = ""; notice = ""; discardCandidate()
            work = Task { @MainActor in
                defer { busy = false }
                do {
                    let value = try await background { try NextProfileBackupOperations.import(archive: url, cache: cacheURL, password: secret, maximumAppVersion: appVersion) }
                    if Task.isCancelled { cleanup(value.folder); throw CancellationError() }
                    do {
                        let key = try NextIdentityRecovery.Key(Data(contentsOf: value.profile.appendingPathComponent("reticulum/identity")))
                        candidate = value; candidateAddress = key.messagingAddress; password = ""; confirmation = ""
                    } catch { cleanup(value.folder); throw error }
                } catch { report(error) }
            }
        } catch { report(error) }
    }
    private func loadRetained(_ identifier: String) {
        guard !busy, pending == nil else { return }
        do {
            let cacheURL = try cache(), supportURL = try NextIdentityRecovery.support()
            let appVersion = version, directory = NextIdentityRecovery.identityDirectoryName
            busy = true; error = ""; notice = ""; discardCandidate()
            work = Task { @MainActor in
                defer { busy = false }
                do {
                    let value = try await background {
                        try NextProfileRecovery(support: supportURL, identityDirectory: directory)
                            .prepareRetained(identifier, cache: cacheURL, appVersion: appVersion)
                    }
                    if Task.isCancelled { cleanup(value.folder); throw CancellationError() }
                    do {
                        let key = try NextIdentityRecovery.Key(Data(contentsOf: value.profile.appendingPathComponent("reticulum/identity")))
                        candidate = value; candidateAddress = key.messagingAddress
                    } catch { cleanup(value.folder); throw error }
                } catch { report(error) }
            }
        } catch { report(error) }
    }
    private func stage() {
        guard let candidate, !busy else { return }
        do {
            let support = try NextIdentityRecovery.support(), directory = NextIdentityRecovery.identityDirectoryName
            busy = true; error = ""
            work = Task { @MainActor in
                defer { busy = false }
                do {
                    try await background {
                        let identity = try NextIdentityRecovery.status(support: support)
                        guard identity.pending == nil, identity.pendingError == nil else { throw NextProfileRecovery.Failure.pendingExists }
                        try NextProfileRecovery(support: support, identityDirectory: directory).stage(candidate.profile, manifest: candidate.manifest)
                    }
                    discardCandidate(); pending = try store().pending(); notice = "Restore prepared for the next full restart."
                } catch { report(error) }
            }
        } catch { report(error) }
    }
    private func background<T: Sendable>(_ action: @escaping @Sendable () throws -> T) async throws -> T {
        let worker = Task.detached(priority: .userInitiated) { try action() }
        return try await withTaskCancellationHandler { try await worker.value } onCancel: { worker.cancel() }
    }
    private func discardCandidate() { cleanup(candidate?.folder); candidate = nil; candidateAddress = "" }
    private func cleanup(_ url: URL?) { if let url { try? FileManager.default.removeItem(at: url) } }
    private func report(_ problem: Error, trace: NextProfileBackupTrace? = nil) {
        if problem is CancellationError { notice = "Canceled."; return }
        let value = problem as NSError
        if value.domain == NSCocoaErrorDomain && value.code == NSUserCancelledError { return }
        if let trace { error = trace.message(for: problem); return }
        error = "The backup could not be prepared. Check the password, available space and backup version. Existing setup files are kept. Close and reopen neXt if a restore was interrupted."
    }
}

private struct NextProfileBackupShare: View {
    let file: URL
    @Environment(\.dismiss) private var dismiss
    @State private var savePicker = false
    @State private var saved = false
    @State private var saveError = ""
    var body: some View {
        NavigationStack {
            VStack(spacing: 20) {
                Image(systemName: "lock.doc").font(.largeTitle)
                Text("Encrypted backup ready").accessibilityIdentifier("next-profile-backup-ready")
                Button {
                    saved = false; saveError = ""; savePicker = true
                } label: {
                    Label("Save backup to Files", systemImage: "folder")
                }.buttonStyle(.borderedProminent).accessibilityIdentifier("next-profile-backup-save")
                ShareLink(item: file) { Label("Share encrypted backup", systemImage: "square.and.arrow.up") }
                    .accessibilityIdentifier("next-profile-backup-share")
                if saved { Text("Backup saved to Files.").accessibilityIdentifier("next-profile-backup-saved") }
                if !saveError.isEmpty { Text(saveError).foregroundStyle(.red).accessibilityIdentifier("next-profile-backup-save-error") }
                Text("Keep the file and its password somewhere private.").font(.footnote)
            }.padding().navigationTitle("Private backup")
                .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } } }
                .sheet(isPresented: $savePicker) {
                    NextProfileBackupExportPicker(file: file) { result in
                        savePicker = false
                        switch result {
                        case .success: saved = true
                        case .failure(let error):
                            let value = error as NSError
                            if value.domain != NSCocoaErrorDomain || value.code != NSUserCancelledError {
                                saveError = "The backup could not be saved. Check available space and try another folder."
                            }
                        }
                    }
                }
        }
    }
}
