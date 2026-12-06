// SPDX-License-Identifier: 0BSD
import Darwin
import Foundation

/// Export/import use owned private staging directories. Neither operation
/// replaces the live profile. Only a separately confirmed cold restore can do so.
enum NextProfileBackupOperations {
    struct Export: Sendable { let folder: URL; let archive: URL }
    struct Import: Sendable { let folder: URL; let profile: URL; let manifest: NextProfilePackage.Manifest }
    enum Failure: Error { case invalidIdentity, unavailable, unsupportedVersion }

    static func export(support: URL, cache: URL, preferences: [String: String],
                       appVersion: String, password: String, identityDirectory: String = "reticulum", trace: NextProfileBackupTrace? = nil) throws -> Export {
        trace?.update(.encryptionPassword)
        try NextEncryptedArchive.validatePassword(password)
        trace?.update(.staging)
        guard ["reticulum", "reticulum-simulator"].contains(identityDirectory) else { throw Failure.invalidIdentity }
        let folder = try staging(in: cache)
        var complete = false
        defer { if !complete { try? FileManager.default.removeItem(at: folder) } }
        let profile = folder.appendingPathComponent("profile"), payload = folder.appendingPathComponent("payload")
        try NextProfileSnapshot.create(from: support, to: profile, trace: trace)
        trace?.update(.identity)
        // The portable layout always uses the physical-device directory name.
        if identityDirectory != "reticulum" {
            guard !FileManager.default.fileExists(atPath: profile.appendingPathComponent("reticulum").path),
                  rename(profile.appendingPathComponent(identityDirectory).path,
                         profile.appendingPathComponent("reticulum").path) == 0 else { throw Failure.invalidIdentity }
        }
        try identity(profile)
        trace?.update(.manifest)
        let manifest = try NextProfilePackage.describe(profile, preferences: preferences, appVersion: appVersion, trace: trace)
        trace?.update(.packing)
        try NextProfilePackage.pack(manifest, from: profile, to: payload)
        let archive = folder.appendingPathComponent("Meshchat-neXt-private.nxtbackup")
        trace?.update(.encrypting)
        try NextEncryptedArchive.encrypt(payload, to: archive, password: password, trace: trace)
        // Plain staging is no longer needed once authenticated encryption ends.
        trace?.update(.removingPlaintext)
        try FileManager.default.removeItem(at: profile)
        try FileManager.default.removeItem(at: payload)
        try Task<Never, Never>.checkCancellation()
        complete = true
        trace?.update(.ready)
        return Export(folder: folder, archive: archive)
    }

    static func `import`(archive: URL, cache: URL, password: String, maximumAppVersion: String) throws -> Import {
        try NextEncryptedArchive.validatePassword(password)
        let folder = try staging(in: cache)
        var complete = false
        defer { if !complete { try? FileManager.default.removeItem(at: folder) } }
        let payload = folder.appendingPathComponent("payload"), profile = folder.appendingPathComponent("profile")
        let scoped = archive.startAccessingSecurityScopedResource()
        defer { if scoped { archive.stopAccessingSecurityScopedResource() } }
        let coordinator = NSFileCoordinator(filePresenter: nil)
        var coordinationError: NSError?, operationError: Error?, coordinated = false
        coordinator.coordinate(readingItemAt: archive, options: [], error: &coordinationError) { file in
            coordinated = true
            do { try NextEncryptedArchive.decrypt(file, to: payload, password: password) }
            catch { operationError = error }
        }
        if let coordinationError { throw coordinationError }
        if let operationError { throw operationError }
        guard coordinated else { throw Failure.unavailable }
        let manifest = try NextProfilePackage.unpack(payload, to: profile)
        let numericVersion = "^[0-9]+[.][0-9]+[.][0-9]+$"
        guard manifest.appVersion.range(of: numericVersion, options: .regularExpression) != nil,
              maximumAppVersion.range(of: numericVersion, options: .regularExpression) != nil,
              manifest.appVersion.compare(maximumAppVersion, options: .numeric) != .orderedDescending else { throw Failure.unsupportedVersion }
        try identity(profile)
        try FileManager.default.removeItem(at: payload)
        try Task<Never, Never>.checkCancellation()
        complete = true
        return Import(folder: folder, profile: profile, manifest: manifest)
    }
    private static func identity(_ profile: URL) throws {
        let root = try NextProfilePackage.Directory(profile)
        let file = try root.file("reticulum/identity", create: false)
        defer { Darwin.close(file) }
        var info = stat()
        guard fstat(file, &info) == 0, info.st_size == 64 else { throw Failure.invalidIdentity }
    }
    private static func staging(in cache: URL) throws -> URL {
        let root = try NextProfilePackage.Directory(cache)
        let name = "next-profile-" + UUID().uuidString
        guard mkdirat(root.descriptor, name, 0o700) == 0 else { throw Failure.unavailable }
        let folder = cache.appendingPathComponent(name, isDirectory: true)
        do {
            try FileManager.default.setAttributes([.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication], ofItemAtPath: folder.path)
            return folder
        } catch { try? FileManager.default.removeItem(at: folder); throw error }
    }
}
