// SPDX-License-Identifier: 0BSD
import CryptoKit
import Darwin
import Foundation

/// A bounded, checksummed payload carried inside NextEncryptedArchive.
/// Restoration always extracts into a NEW private directory. This type never
/// merges with or replaces the running profile; cold-start recovery owns that.
enum NextProfilePackage {
    struct Entry: Codable, Equatable, Sendable {
        let path: String
        let bytes: Int64
        let sha256: String
    }
    struct Manifest: Codable, Equatable, Sendable {
        let format: Int
        let application: String
        let appVersion: String
        let created: Date
        let preferences: [String: String]
        let directories: [String]
        let files: [Entry]
    }
    enum Failure: Error, Equatable { case unavailable, invalid, tooLarge, destinationExists, changed }
    static let maximumBytes: Int64 = 2 * 1024 * 1024 * 1024
    static let maximumManifest = 4 * 1024 * 1024
    private static let magic = Data("NXTBACK1".utf8)
    private static let preferenceKeys: Set<String> = ["tcpHost", "tcpPort", "testAddress", "tcpPeers"]

    /// Runtime capabilities and device-installation consent are never portable.
    /// Match the first path component case-insensitively for iOS filesystems.
    static func excludesRoot(_ path: String) -> Bool {
        guard let root = path.split(separator: "/").first.map(String.init) else { return false }
        let name = root.lowercased()
        return ["next-runtime-info.json", "next-interface-state.json", "identity-restore.pending",
                ".next-call-alert-installation-v1"].contains(name)
            || name.range(of: "^next-[0-9a-f-]{36}\\.(url|json|address|error)$", options: .regularExpression) != nil
    }

    static func describe(_ directory: URL, preferences: [String: String], appVersion: String,
                         trace: NextProfileBackupTrace? = nil) throws -> Manifest {
        let root = try Directory(directory)
        #if DEBUG
        // Retain only whether the legacy URL-prefix assumption holds on this
        // device. Never retain either absolute path or an owner filename.
        if let trace, let iterator = FileManager.default.enumerator(at: directory,
            includingPropertiesForKeys: nil), let first = iterator.nextObject() as? URL {
            let prefix = directory.path.hasSuffix("/") ? directory.path : directory.path + "/"
            if !first.path.hasPrefix(prefix) { trace.noteEnumeratorRootAlias() }
        }
        #endif
        var directories: [String] = [], entries: [Entry] = []
        var totalBytes: Int64 = 0
        func collect(_ parent: URL, path: String, depth: Int) throws {
            guard depth <= 32 else { throw Failure.tooLarge }
            for url in try FileManager.default.contentsOfDirectory(at: parent,
                includingPropertiesForKeys: [.isRegularFileKey, .isDirectoryKey, .isSymbolicLinkKey]) {
                try Task<Never, Never>.checkCancellation()
                let relative = path.isEmpty ? url.lastPathComponent : path + "/" + url.lastPathComponent
                trace?.update(.manifestEntry, item: directories.count + entries.count)
                try validate(relative)
                let values = try url.resourceValues(forKeys: [.isRegularFileKey, .isDirectoryKey, .isSymbolicLinkKey])
                guard values.isSymbolicLink != true else { throw Failure.invalid }
                if values.isDirectory == true {
                    directories.append(relative)
                    guard directories.count + entries.count <= 20_000 else { throw Failure.tooLarge }
                    try collect(url, path: relative, depth: depth + 1)
                } else if values.isRegularFile == true {
                    // Every content read still uses the original open root and
                    // O_NOFOLLOW for each component. Foundation may normalize a
                    // parent alias such as /var to /private/var in its URLs;
                    // deriving names from absolute string prefixes is not safe.
                    let file = try root.file(relative, create: false); defer { Darwin.close(file) }
                    let size = try length(file)
                    guard size <= maximumBytes - totalBytes else { throw Failure.tooLarge }
                    totalBytes += size
                    let digest = try consume(file, bytes: size) { _ in }
                    entries.append(Entry(path: relative, bytes: size, sha256: digest))
                } else { throw Failure.invalid }
                guard directories.count + entries.count <= 20_000 else { throw Failure.tooLarge }
            }
        }
        try collect(directory, path: "", depth: 0)
        let result = Manifest(format: 1, application: "org.meshchat.next.profile", appVersion: appVersion,
                              created: Date(), preferences: preferences,
                              directories: directories.sorted(), files: entries.sorted { $0.path < $1.path })
        trace?.update(.manifestValidation)
        try validate(result)
        return result
    }

    static func pack(_ manifest: Manifest, from directory: URL, to output: URL) throws {
        try validate(manifest)
        let encoder = JSONEncoder(); encoder.outputFormatting = [.sortedKeys]
        let header = try encoder.encode(manifest)
        guard header.count <= maximumManifest else { throw Failure.tooLarge }
        let total = manifest.files.reduce(Int64(16 + header.count)) { $0 + $1.bytes }
        guard total <= maximumBytes else { throw Failure.tooLarge }
        let root = try Directory(directory)
        let file = try create(output)
        var complete = false
        defer { Darwin.close(file); if !complete { try? FileManager.default.removeItem(at: output) } }
        try write(file, magic)
        var size = UInt64(header.count).bigEndian
        try withUnsafeBytes(of: &size) { try write(file, Data($0)) }
        try write(file, header)
        for entry in manifest.files {
            let source = try root.file(entry.path, create: false); defer { Darwin.close(source) }
            guard try length(source) == entry.bytes else { throw Failure.changed }
            let digest = try consume(source, bytes: entry.bytes) { try write(file, $0) }
            guard digest == entry.sha256 else { throw Failure.changed }
        }
        guard fsync(file) == 0 else { throw Failure.unavailable }
        try Task<Never, Never>.checkCancellation()
        complete = true
    }

    static func unpack(_ input: URL, to directory: URL) throws -> Manifest {
        try Task<Never, Never>.checkCancellation()
        let source = Darwin.open(input.path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC)
        guard source >= 0 else { throw Failure.unavailable }
        defer { Darwin.close(source) }
        let count = try length(source)
        guard count <= maximumBytes else { throw Failure.tooLarge }
        guard try read(source, count: 8) == magic else { throw Failure.invalid }
        let lengthBytes = try read(source, count: 8)
        let headerSize = lengthBytes.reduce(UInt64(0)) { ($0 << 8) | UInt64($1) }
        guard headerSize > 0, headerSize <= UInt64(maximumManifest), headerSize <= UInt64(count - 16) else { throw Failure.invalid }
        let manifest = try JSONDecoder().decode(Manifest.self, from: read(source, count: Int(headerSize)))
        try validate(manifest)
        let expected = manifest.files.reduce(Int64(16) + Int64(headerSize)) { $0 + $1.bytes }
        guard expected == count else { throw Failure.invalid }
        guard mkdir(directory.path, 0o700) == 0 else {
            if errno == EEXIST { throw Failure.destinationExists }
            throw Failure.unavailable
        }
        var complete = false
        defer { if !complete { try? FileManager.default.removeItem(at: directory) } }
        try FileManager.default.setAttributes([.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication], ofItemAtPath: directory.path)
        let root = try Directory(directory)
        for path in manifest.directories.sorted(by: { $0.split(separator: "/").count < $1.split(separator: "/").count }) {
            try root.makeDirectory(path)
        }
        for entry in manifest.files {
            let destination = try root.file(entry.path, create: true); defer { Darwin.close(destination) }
            let digest = try consume(source, bytes: entry.bytes) { try write(destination, $0) }
            guard digest == entry.sha256, fsync(destination) == 0 else { throw Failure.invalid }
        }
        guard fsync(root.descriptor) == 0 else { throw Failure.unavailable }
        try Task<Never, Never>.checkCancellation()
        complete = true
        return manifest
    }

    static func validate(_ manifest: Manifest) throws {
        guard manifest.format == 1, manifest.application == "org.meshchat.next.profile",
              !manifest.appVersion.isEmpty, manifest.appVersion.utf8.count <= 64,
              Set(manifest.preferences.keys).isSubset(of: preferenceKeys),
              manifest.preferences.values.allSatisfy({ $0.utf8.count <= 65_536 }),
              manifest.files.count + manifest.directories.count <= 20_000 else { throw Failure.invalid }
        var seen = Set<String>(), directories = Set<String>(), total: Int64 = 0
        for path in manifest.directories {
            try validate(path)
            guard seen.insert(path.precomposedStringWithCanonicalMapping.lowercased()).inserted else { throw Failure.invalid }
            directories.insert(path)
        }
        for entry in manifest.files {
            try validate(entry.path)
            guard seen.insert(entry.path.precomposedStringWithCanonicalMapping.lowercased()).inserted,
                  entry.bytes >= 0, entry.bytes <= maximumBytes - total,
                  entry.sha256.range(of: "^[a-f0-9]{64}$", options: .regularExpression) != nil else { throw Failure.invalid }
            total += entry.bytes
        }
        for path in manifest.directories + manifest.files.map(\.path) {
            let components = path.split(separator: "/")
            if components.count > 1 {
                for end in 1..<components.count {
                    guard directories.contains(components.prefix(end).joined(separator: "/")) else { throw Failure.invalid }
                }
            }
        }
    }
    private static func validate(_ path: String) throws {
        let parts = path.split(separator: "/", omittingEmptySubsequences: false)
        guard !excludesRoot(path), !path.isEmpty, path.utf8.count <= 4096, parts.count <= 32,
              !path.contains("\0"), !path.contains("\\"),
              parts.allSatisfy({ !$0.isEmpty && $0 != "." && $0 != ".." && $0.utf8.count <= 255 }) else { throw Failure.invalid }
    }
    private static func length(_ file: Int32) throws -> Int64 {
        var value = stat()
        guard fstat(file, &value) == 0, (value.st_mode & mode_t(S_IFMT)) == mode_t(S_IFREG), value.st_size >= 0 else { throw Failure.unavailable }
        return Int64(value.st_size)
    }
    private static func create(_ url: URL) throws -> Int32 {
        let file = Darwin.open(url.path, O_RDWR | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0o600)
        guard file >= 0 else {
            if errno == EEXIST { throw Failure.destinationExists }
            throw Failure.unavailable
        }
        do {
            try FileManager.default.setAttributes([.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication], ofItemAtPath: url.path)
            return file
        } catch { Darwin.close(file); try? FileManager.default.removeItem(at: url); throw error }
    }
    private static func read(_ file: Int32, count: Int) throws -> Data {
        var buffer = [UInt8](repeating: 0, count: count), offset = 0
        while offset < count {
            try Task<Never, Never>.checkCancellation()
            let actual = buffer.withUnsafeMutableBytes { Darwin.read(file, $0.baseAddress!.advanced(by: offset), count - offset) }
            if actual < 0 && errno == EINTR { continue }
            guard actual > 0 else { throw Failure.invalid }
            offset += actual
        }
        return Data(buffer)
    }
    private static func write(_ file: Int32, _ data: Data) throws {
        try data.withUnsafeBytes { raw in
            var offset = 0
            while offset < raw.count {
                try Task<Never, Never>.checkCancellation()
                let actual = Darwin.write(file, raw.baseAddress!.advanced(by: offset), raw.count - offset)
                if actual < 0 && errno == EINTR { continue }
                guard actual > 0 else { throw Failure.unavailable }
                offset += actual
            }
        }
    }
    private static func consume(_ file: Int32, bytes: Int64, sink: (Data) throws -> Void) throws -> String {
        var remaining = bytes, digest = SHA256()
        while remaining > 0 {
            let chunk = try read(file, count: Int(min(remaining, 65_536)))
            digest.update(data: chunk); try sink(chunk); remaining -= Int64(chunk.count)
        }
        return digest.finalize().map { String(format: "%02x", $0) }.joined()
    }
    final class Directory {
        let descriptor: Int32
        init(_ url: URL) throws {
            descriptor = Darwin.open(url.path, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC)
            guard descriptor >= 0 else { throw Failure.unavailable }
        }
        deinit { Darwin.close(descriptor) }
        private func parent(_ path: String) throws -> (Int32, String) {
            let parts = path.split(separator: "/").map(String.init)
            var directory = fcntl(descriptor, F_DUPFD_CLOEXEC, 0)
            guard directory >= 0, let name = parts.last else { throw Failure.unavailable }
            do {
                for part in parts.dropLast() {
                    let next = openat(directory, part, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC)
                    guard next >= 0 else { throw Failure.invalid }
                    Darwin.close(directory); directory = next
                }
                return (directory, name)
            } catch { Darwin.close(directory); throw error }
        }
        func makeDirectory(_ path: String) throws {
            let (directory, name) = try parent(path); defer { Darwin.close(directory) }
            guard mkdirat(directory, name, 0o700) == 0, fsync(directory) == 0 else { throw Failure.invalid }
        }
        func file(_ path: String, create: Bool) throws -> Int32 {
            let (directory, name) = try parent(path); defer { Darwin.close(directory) }
            let file = openat(directory, name,
                (create ? O_WRONLY | O_CREAT | O_EXCL : O_RDONLY | O_NONBLOCK) | O_NOFOLLOW | O_CLOEXEC, 0o600)
            guard file >= 0 else { throw Failure.invalid }
            do { _ = try NextProfilePackage.length(file); return file }
            catch { Darwin.close(file); throw error }
        }
    }
}
