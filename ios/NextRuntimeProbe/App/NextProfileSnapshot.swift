// SPDX-License-Identifier: 0BSD
import Darwin
import Foundation

/// Stage a private profile without closing or checkpointing the live databases.
/// Runtime capabilities and diagnostic captures never enter a portable backup.
enum NextProfileSnapshot {
    enum Failure: Error, Equatable { case invalid, unavailable, tooLarge, changed, destinationExists }
    private struct Node { let path: String; let url: URL; let directory: Bool }

    static func create(from source: URL, to destination: URL,
                       maximumBytes: Int64 = NextProfilePackage.maximumBytes, trace: NextProfileBackupTrace? = nil) throws {
        trace?.update(.scanning)
        try Task<Never, Never>.checkCancellation()
        guard maximumBytes > 0, maximumBytes <= NextProfilePackage.maximumBytes,
              !destination.standardizedFileURL.path.hasPrefix(source.standardizedFileURL.path + "/"),
              destination.standardizedFileURL != source.standardizedFileURL else { throw Failure.invalid }
        let original = try NextProfilePackage.Directory(source)
        var nodes: [Node] = []
        func collect(_ url: URL, path: String, depth: Int) throws {
            guard depth <= 32 else { throw Failure.tooLarge }
            for child in try FileManager.default.contentsOfDirectory(at: url,
                includingPropertiesForKeys: [.isDirectoryKey, .isRegularFileKey, .isSymbolicLinkKey]) {
                try Task<Never, Never>.checkCancellation()
                let relative = path.isEmpty ? child.lastPathComponent : path + "/" + child.lastPathComponent
                if NextProfilePackage.excludesRoot(relative) { continue }
                let value = try child.resourceValues(forKeys: [.isDirectoryKey, .isRegularFileKey, .isSymbolicLinkKey])
                guard value.isSymbolicLink != true else { throw Failure.invalid }
                guard value.isDirectory == true || value.isRegularFile == true else { throw Failure.invalid }
                nodes.append(Node(path: relative, url: child, directory: value.isDirectory == true))
                guard nodes.count <= 20_000 else { throw Failure.tooLarge }
                if value.isDirectory == true { try collect(child, path: relative, depth: depth + 1) }
            }
        }
        try collect(source, path: "", depth: 0)
        var databases = Set<String>()
        for (index, node) in nodes.filter({ !$0.directory }).enumerated() {
            trace?.update(.inspecting, item: index)
            let file = try original.file(node.path, create: false); defer { Darwin.close(file) }
            var header = [UInt8](repeating: 0, count: 16)
            let count = header.withUnsafeMutableBytes { Darwin.read(file, $0.baseAddress, $0.count) }
            guard count >= 0 else { throw Failure.unavailable }
            if count == 16 && Data(header) == Data("SQLite format 3\0".utf8) { databases.insert(node.path) }
        }
        let companions = Set(databases.flatMap { [$0 + "-wal", $0 + "-shm", $0 + "-journal"] })
        guard mkdir(destination.path, 0o700) == 0 else {
            if errno == EEXIST { throw Failure.destinationExists }
            throw Failure.unavailable
        }
        var complete = false
        defer { if !complete { try? FileManager.default.removeItem(at: destination) } }
        try FileManager.default.setAttributes([.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication], ofItemAtPath: destination.path)
        let staged = try NextProfilePackage.Directory(destination)
        trace?.update(.creatingDirectories)
        for node in nodes.filter(\.directory).sorted(by: { $0.path.split(separator: "/").count < $1.path.split(separator: "/").count }) {
            try staged.makeDirectory(node.path)
        }
        var total: Int64 = 0
        for (index, node) in nodes.filter({ !$0.directory }).sorted(by: { $0.path < $1.path }).enumerated() {
            try Task<Never, Never>.checkCancellation()
            if companions.contains(node.path) { continue }
            if databases.contains(node.path) {
                trace?.update(.copyingDatabase, item: index)
                let result = try NextSQLiteSnapshot.copy(from: node.url, to: destination.appendingPathComponent(node.path), maximumBytes: maximumBytes - total)
                total += result.bytes
                continue
            }
            trace?.update(.copyingFile, item: index)
            let file = try original.file(node.path, create: false); defer { Darwin.close(file) }
            var before = stat()
            guard fstat(file, &before) == 0, before.st_size >= 0 else { throw Failure.unavailable }
            guard Int64(before.st_size) <= maximumBytes - total else { throw Failure.tooLarge }
            let output = try staged.file(node.path, create: true); defer { Darwin.close(output) }
            var buffer = [UInt8](repeating: 0, count: 65_536), count: Int64 = 0
            while true {
                try Task<Never, Never>.checkCancellation()
                let received = buffer.withUnsafeMutableBytes { Darwin.read(file, $0.baseAddress, $0.count) }
                if received < 0 && errno == EINTR { continue }
                guard received >= 0 else { throw Failure.unavailable }
                if received == 0 { break }
                guard Int64(received) <= Int64(before.st_size) - count else { throw Failure.changed }
                try buffer.withUnsafeBytes { raw in
                    var offset = 0
                    while offset < received {
                        let written = Darwin.write(output, raw.baseAddress!.advanced(by: offset), received - offset)
                        if written < 0 && errno == EINTR { continue }
                        guard written > 0 else { throw Failure.unavailable }
                        offset += written
                    }
                }
                count += Int64(received)
            }
            var after = stat()
            guard fstat(file, &after) == 0, count == Int64(before.st_size),
                  after.st_size == before.st_size, after.st_mtimespec.tv_sec == before.st_mtimespec.tv_sec,
                  after.st_mtimespec.tv_nsec == before.st_mtimespec.tv_nsec else { throw Failure.changed }
            guard fsync(output) == 0 else { throw Failure.unavailable }
            total += count
        }
        trace?.update(.syncingSnapshot)
        guard fsync(staged.descriptor) == 0 else { throw Failure.unavailable }
        complete = true
    }
}
