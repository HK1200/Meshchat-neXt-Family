// SPDX-License-Identifier: 0BSD
import Foundation

/// Only fixed stage names, item numbers and classified errors leave the worker.
/// Do not include NSError.userInfo, localized descriptions, paths or contents.
final class NextProfileBackupTrace: @unchecked Sendable {
    enum Step: String, Codable, Sendable {
        case staging, scanning, inspecting, creatingDirectories, copyingDatabase, copyingFile
        case syncingSnapshot, identity, manifest, manifestEntry, manifestValidation, packing, encrypting, removingPlaintext, ready
        var description: String {
            switch self {
            case .staging: "preparing private working space"
            case .scanning, .inspecting: "checking the current profile"
            case .creatingDirectories, .copyingFile, .syncingSnapshot: "copying app files"
            case .copyingDatabase: "copying a live database"
            case .identity: "checking the Reticulum identity"
            case .manifest, .manifestEntry, .manifestValidation, .packing: "assembling the backup"
            case .encrypting: "encrypting the backup"
            case .removingPlaintext: "removing temporary working files"
            case .ready: "preparing the saved backup"
            }
        }
    }
    struct Report: Codable, Sendable {
        let step: Step
        let item: Int?
        let success: Bool
        let reason: String?
        let systemCode: Int?
        let enumeratorRootAlias: Bool
    }
    private let lock = NSLock()
    private var step: Step = .staging
    private var item: Int?
    private var enumeratorRootAlias = false
    func update(_ step: Step, item: Int? = nil) {
        lock.lock(); defer { lock.unlock() }
        self.step = step; self.item = item
    }
    func noteEnumeratorRootAlias() {
        lock.lock(); defer { lock.unlock() }
        enumeratorRootAlias = true
    }
    func report(_ error: Error? = nil) -> Report {
        lock.lock(); let stage = step, index = item, alias = enumeratorRootAlias; lock.unlock()
        let code: String?, systemCode: Int?
        if let error {
            systemCode = Self.systemCode(error)
            switch error {
            case is CancellationError: code = "canceled"
            case let value as NextProfileSnapshot.Failure: code = "snapshot." + String(describing: value)
            case let value as NextSQLiteSnapshot.Failure: code = "database." + String(describing: value)
            case let value as NextProfilePackage.Failure: code = "package." + String(describing: value)
            case let value as NextEncryptedArchive.Failure: code = "encryption." + String(describing: value)
            case let value as NextProfileBackupOperations.Failure: code = "profile." + String(describing: value)
            default: code = systemCode == nil ? "unavailable" : "system"
            }
        } else { code = nil; systemCode = nil }
        return Report(step: stage, item: index, success: error == nil, reason: code, systemCode: systemCode, enumeratorRootAlias: alias)
    }
    private static func systemCode(_ error: Error) -> Int? {
        let value = error as NSError
        return [NSCocoaErrorDomain, NSPOSIXErrorDomain].contains(value.domain) ? value.code : nil
    }
    func message(for error: Error) -> String {
        let value = report(error)
        let advice: String
        switch value.reason {
        case "snapshot.changed": advice = "A file changed during the copy. Try creating the backup again."
        case "database.busy": advice = "A database is busy. Wait a moment and try again."
        case "encryption.passwordLength": advice = "Use a backup password of at least 12 characters."
        case "snapshot.tooLarge", "database.tooLarge", "package.tooLarge", "encryption.tooLarge":
            advice = "The backup exceeds the 2 GB limit."
        case "profile.invalidIdentity": advice = "Check the current Reticulum identity before trying again."
        default: advice = "Try again. If it continues, keep this error for troubleshooting."
        }
        let code = [value.reason, value.systemCode.map(String.init)].compactMap { $0 }.joined(separator: ":")
        return "Backup stopped while \(value.step.description). \(advice) Your current setup is unchanged. [\(value.step.rawValue):\(code)]"
    }
}
