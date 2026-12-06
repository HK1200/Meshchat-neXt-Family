// SPDX-License-Identifier: 0BSD
import AppleArchive
import Darwin
import Foundation
import System

/// Streaming password encryption for a private, already-snapshotted profile.
/// Apple Encrypted Archive supplies scrypt, fresh salt, encryption and HMAC.
/// A failed operation deletes only the new output, never an existing file.
enum NextEncryptedArchive {
    enum Failure: Error, Equatable {
        case passwordLength, unavailable, destinationExists, invalidArchive, tooLarge
    }
    // AEAContextSetPassword enforces an internal UTF-8 byte range. Keep the
    // UI and worker on the same rule; do not normalize or stretch passwords,
    // which would make existing native archives incompatible.
    static let minimumPasswordBytes = 20
    static let maximumPasswordBytes = 256
    static let passwordGuidance = "Use a long passphrase, such as five unrelated words. For letters and numbers, use 20–256 characters."
    static func acceptsPassword(_ password: String) -> Bool {
        (minimumPasswordBytes...maximumPasswordBytes).contains(password.utf8.count)
    }
    static func validatePassword(_ password: String) throws {
        try Task<Never, Never>.checkCancellation()
        guard acceptsPassword(password) else { throw Failure.passwordLength }
    }
    static let maximumPayloadBytes: Int64 = 2 * 1024 * 1024 * 1024
    private static let overhead: Int64 = 16 * 1024 * 1024
    private static let block = 1 << 20

    static func encrypt(_ source: URL, to destination: URL, password: String,
                        maximumBytes: Int64 = maximumPayloadBytes, trace: NextProfileBackupTrace? = nil) throws {
        trace?.update(.encrypting)
        try validate(password, maximum: maximumBytes)
        try files(source, destination, sourceLimit: maximumBytes, outputLimit: maximumBytes + overhead, trace: trace) { input, output in
            let context = ArchiveEncryptionContext(profile: .hkdf_sha256_aesctr_hmac__scrypt__none,
                                                   compressionAlgorithm: .lzfse, compressionBlockSize: block)
            trace?.update(.encryptionPassword)
            try context.setPassword(password)
            trace?.update(.encryptionOpen)
            guard let encryption = ArchiveByteStream.encryptionStream(writingTo: output, encryptionContext: context) else {
                throw Failure.unavailable
            }
            var closed = false
            defer { if !closed { encryption.cancel(); try? encryption.close() } }
            trace?.update(.encryptionBytes)
            _ = try transfer(input, to: encryption, maximum: maximumBytes)
            trace?.update(.encryptionClose)
            try encryption.close(updatingContext: context)
            closed = true
        }
    }

    static func decrypt(_ source: URL, to destination: URL, password: String,
                        maximumBytes: Int64 = maximumPayloadBytes) throws {
        try validate(password, maximum: maximumBytes)
        try files(source, destination, sourceLimit: maximumBytes + overhead, outputLimit: maximumBytes) { input, output in
            guard let context = ArchiveEncryptionContext(from: input),
                  context.profile == .hkdf_sha256_aesctr_hmac__scrypt__none else {
                throw Failure.invalidArchive
            }
            try context.setPassword(password)
            // Size and compression parameters are encrypted attributes. Inspect
            // them only after the supplied password authenticates that header.
            guard context.decryptAttributes(), context.compressionBlockSize > 0,
                  context.compressionBlockSize <= block, context.rawSize >= 0,
                  Int64(context.rawSize) <= maximumBytes else { throw Failure.invalidArchive }
            let expectedBytes = Int64(context.rawSize)
            guard let decryption = ArchiveByteStream.decryptionStream(readingFrom: input, encryptionContext: context) else {
                throw Failure.invalidArchive
            }
            var closed = false
            defer { if !closed { decryption.cancel(); try? decryption.close() } }
            let count = try transfer(decryption, to: output, maximum: maximumBytes)
            // Consume the authenticated stream through EOF and close successfully
            // before its output is eligible for a restore.
            try decryption.close()
            closed = true
            guard count == expectedBytes else { throw Failure.invalidArchive }
        }
    }

    private static func validate(_ password: String, maximum: Int64) throws {
        try validatePassword(password)
        guard maximum > 0, maximum <= maximumPayloadBytes else { throw Failure.tooLarge }
    }

    private static func transfer(_ input: ArchiveByteStream, to output: ArchiveByteStream,
                                 maximum: Int64) throws -> Int64 {
        var buffer = [UInt8](repeating: 0, count: 64 * 1024)
        var total: Int64 = 0
        while true {
            try Task<Never, Never>.checkCancellation()
            let count = try buffer.withUnsafeMutableBytes { try input.read(into: $0) }
            guard count >= 0, count <= buffer.count else { throw Failure.invalidArchive }
            if count == 0 { return total }
            guard Int64(count) <= maximum - total else { throw Failure.tooLarge }
            total += Int64(count)
            try buffer.withUnsafeBytes { raw in
                var offset = 0
                while offset < count {
                    try Task<Never, Never>.checkCancellation()
                    let written = try output.write(from: UnsafeRawBufferPointer(rebasing: raw[offset..<count]))
                    guard written > 0, written <= count - offset else { throw Failure.unavailable }
                    offset += written
                }
            }
        }
    }

    private static func files(_ source: URL, _ destination: URL,
                              sourceLimit: Int64, outputLimit: Int64, trace: NextProfileBackupTrace? = nil,
                              operation: (ArchiveByteStream, ArchiveByteStream) throws -> Void) throws {
        let inputFD = Darwin.open(source.path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC)
        guard inputFD >= 0 else { throw Failure.unavailable }
        defer { Darwin.close(inputFD) }
        var inputInfo = stat()
        guard fstat(inputFD, &inputInfo) == 0,
              (inputInfo.st_mode & mode_t(S_IFMT)) == mode_t(S_IFREG) else { throw Failure.unavailable }
        guard inputInfo.st_size >= 0, Int64(inputInfo.st_size) <= sourceLimit else { throw Failure.tooLarge }
        let outputFD = Darwin.open(destination.path, O_RDWR | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0o600)
        guard outputFD >= 0 else {
            if errno == EEXIST { throw Failure.destinationExists }
            throw Failure.unavailable
        }
        var complete = false
        defer {
            Darwin.close(outputFD)
            if !complete { try? FileManager.default.removeItem(at: destination) }
        }
        try FileManager.default.setAttributes(
            [.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication], ofItemAtPath: destination.path)
        guard let input = ArchiveByteStream.fileStream(fd: FileDescriptor(rawValue: inputFD), automaticClose: false),
              let output = ArchiveByteStream.fileStream(fd: FileDescriptor(rawValue: outputFD), automaticClose: false) else {
            throw Failure.unavailable
        }
        var streamsClosed = false
        defer { if !streamsClosed { input.cancel(); output.cancel(); try? output.close(); try? input.close() } }
        try operation(input, output)
        trace?.update(.encryptionFilesClose)
        try output.close()
        try input.close()
        streamsClosed = true
        trace?.update(.encryptionSync)
        var final = stat()
        guard fstat(outputFD, &final) == 0, final.st_size >= 0,
              Int64(final.st_size) <= outputLimit, fsync(outputFD) == 0 else { throw Failure.tooLarge }
        try Task<Never, Never>.checkCancellation()
        complete = true
    }
}
