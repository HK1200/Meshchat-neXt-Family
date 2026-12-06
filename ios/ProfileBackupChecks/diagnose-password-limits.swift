// SPDX-License-Identifier: 0BSD
// SDK-only synthetic diagnostic. No application data, device, account or secret.
import AppleArchive
import Foundation
import System

let folder = FileManager.default.temporaryDirectory.appendingPathComponent("next-sdk-encryption-" + UUID().uuidString, isDirectory: true)
try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false)
defer { try? FileManager.default.removeItem(at: folder) }
let input = folder.appendingPathComponent("synthetic-input")
try Data((0..<65_537).map { UInt8(truncatingIfNeeded: $0 * 37) }).write(to: input)
func reason(_ error: Error) -> String {
    if let value = error as? ArchiveError {
        switch value {
        case .invalidValue: return "appleArchive.invalidValue"
        case .ioError: return "appleArchive.ioError"
        default: return "appleArchive.other"
        }
    }
    return "platform.error"
}
func check(_ password: String, label: String) {
    var stage = "password"
    do {
        let encrypted = folder.appendingPathComponent(label)
        let restored = folder.appendingPathComponent(label + "-restored")
        let context = ArchiveEncryptionContext(profile: .hkdf_sha256_aesctr_hmac__scrypt__none, compressionAlgorithm: .lzfse, compressionBlockSize: 1 << 20)
        try context.setPassword(password)
        stage = "open"
        guard let source = ArchiveByteStream.fileStream(path: FilePath(input.path), mode: .readOnly, options: [], permissions: []),
              let output = ArchiveByteStream.fileStream(path: FilePath(encrypted.path), mode: .writeOnly, options: [.create, .truncate], permissions: [.ownerRead, .ownerWrite]),
              let stream = ArchiveByteStream.encryptionStream(writingTo: output, encryptionContext: context) else { throw ArchiveError.ioError }
        defer { try? source.close(); try? output.close() }
        stage = "encrypt"
        _ = try ArchiveByteStream.process(readingFrom: source, writingTo: stream)
        try stream.close(updatingContext: context)
        try output.close()
        stage = "decrypt"
        guard let cipher = ArchiveByteStream.fileStream(path: FilePath(encrypted.path), mode: .readOnly, options: [], permissions: []),
              let decoding = ArchiveEncryptionContext(from: cipher) else { throw ArchiveError.ioError }
        defer { try? cipher.close() }
        try decoding.setPassword(password)
        guard decoding.decryptAttributes(),
              let clear = ArchiveByteStream.decryptionStream(readingFrom: cipher, encryptionContext: decoding),
              let target = ArchiveByteStream.fileStream(path: FilePath(restored.path), mode: .writeOnly, options: [.create, .truncate], permissions: [.ownerRead, .ownerWrite]) else { throw ArchiveError.ioError }
        defer { try? target.close() }
        _ = try ArchiveByteStream.process(readingFrom: clear, writingTo: target)
        try clear.close(); try target.close()
        guard try Data(contentsOf: input) == Data(contentsOf: restored) else { throw ArchiveError.invalidValue }
        print("SDK_PASSWORD " + label + " roundtrip=passed")
    } catch { print("SDK_PASSWORD " + label + " stage=" + stage + " error=" + reason(error)) }
}
for length in [11, 12, 16, 19, 20, 21, 24, 26, 32, 64, 255, 256, 257, 1024] {
    check(String(repeating: "a", count: length), label: "ascii-" + String(length))
}
check("twelve-safe-🔐-家族", label: "unicode")
check("a private test password 542", label: "spaces")
