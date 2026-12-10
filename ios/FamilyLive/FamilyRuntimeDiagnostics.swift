import Foundation

/// Acquisition state contains timing and error codes, never coordinates.
struct FamilyLocationCaptureStatus: Codable, Equatable, Sendable {
    enum Phase: String, Codable, Equatable, Sendable {
        case inactive, paused, permissionRequired, permissionDenied, waiting, coarse, unavailable, network, captured
    }
    var phase: Phase
    var sampleAt: TimeInterval? = nil
    var errorCode: Int? = nil

    static func sample(at timestamp: TimeInterval, accuracy: Double, now: TimeInterval) -> Self {
        guard accuracy.isFinite, (0...655.35).contains(accuracy) else { return Self(phase: .coarse) }
        guard timestamp.isFinite, now.isFinite, timestamp >= now - 120, timestamp <= now + 300 else {
            return Self(phase: .waiting)
        }
        return Self(phase: .captured, sampleAt: timestamp)
    }

    func message(active: Bool, hasFreshFix: Bool, connectionAvailable: Bool) -> String? {
        guard active else { return nil }
        switch phase {
        case .permissionRequired: return "Allow location access in Permission checkup to share your location."
        case .permissionDenied: return "Location access is off. Review Permission checkup."
        case .paused: return "Location sampling resumes when Family is open."
        case .coarse: return "Waiting for a more accurate location. Check Precise Location in Settings."
        case .unavailable: return "Location is temporarily unavailable. Family will try again."
        case .network: return "A network connection is needed to find this device’s location."
        case .captured where hasFreshFix:
            return connectionAvailable ? "A current location is available for approved contacts."
                : "Location is ready. Waiting for a connection."
        default: return "Waiting for a fresh location…"
        }
    }
}

/// A bounded, app-private recovery log. The type cannot hold messages, names,
/// addresses, keys, coordinates, passwords or arbitrary error descriptions.
@MainActor
final class FamilyRuntimeDiagnostics {
    enum RadioError: String, Codable, Equatable, Sendable {
        case none, timeout, permission, unavailable, disconnected, protocolFailure, other
        static func classify(_ text: String?) -> Self {
            guard let text, !text.isEmpty else { return .none }
            let value = text.lowercased()
            if value.contains("timed out") || value.contains("timeout") { return .timeout }
            if value.contains("permission") || value.contains("access is off") { return .permission }
            if value.contains("bluetooth is off") || value.contains("bluetooth is restarting") { return .unavailable }
            if value.contains("disconnect") || value.contains("session is closed") { return .disconnected }
            if value.contains("protocol") || value.contains("uart") { return .protocolFailure }
            return .other
        }
    }
    struct State: Codable, Equatable, Sendable {
        let foreground: Bool
        let tcpOnline: Bool
        let rnodeEnabled: Bool
        let rnodeOnline: Bool
        let rnodeConnecting: Bool
        let rnodeError: RadioError
        let meshcoreEnabled: Bool
        let meshcoreOnline: Bool
        let meshcoreError: RadioError
        let sharingActive: Bool
        let backgroundSharing: Bool
        let hasFreshFix: Bool
        let capture: FamilyLocationCaptureStatus
    }
    struct Entry: Codable, Sendable {
        let epoch: TimeInterval
        let process: Int
        let launchEpoch: TimeInterval
        let state: State
    }
    private struct Archive: Codable { let schema: Int; let entries: [Entry] }
    private let file: URL
    private let now: () -> TimeInterval
    private let process: Int
    private let launchEpoch: TimeInterval
    private var entries: [Entry] = []
    private var previous: State?
    static let maximumEntries = 32
    static let maximumBytes = 65_536

    init(file: URL, now: @escaping () -> TimeInterval = { Date().timeIntervalSince1970 },
         process: Int = Int(ProcessInfo.processInfo.processIdentifier)) {
        self.file = file; self.now = now; self.process = process; launchEpoch = now()
        if let size = try? file.resourceValues(forKeys: [.fileSizeKey]).fileSize,
           size <= Self.maximumBytes, let data = try? Data(contentsOf: file),
           let saved = try? JSONDecoder().decode(Archive.self, from: data), saved.schema == 1,
           saved.entries.count <= Self.maximumEntries,
           saved.entries.allSatisfy({ $0.epoch.isFinite && $0.epoch >= 0 && $0.launchEpoch.isFinite && $0.launchEpoch >= 0 && $0.process > 0 && ($0.state.capture.sampleAt?.isFinite ?? true) }) {
            entries = saved.entries
        }
    }

    /// Failure to write diagnostics must never interrupt a call or sharing.
    @discardableResult func record(_ state: State) -> Bool {
        guard state != previous else { return true }
        let epoch = now()
        guard epoch.isFinite, epoch >= 0, launchEpoch.isFinite, launchEpoch >= 0,
              process > 0, state.capture.sampleAt?.isFinite ?? true else { return false }
        let candidate = Array((entries + [Entry(epoch: epoch, process: process, launchEpoch: launchEpoch, state: state)]).suffix(Self.maximumEntries))
        do {
            let encoder = JSONEncoder(); encoder.outputFormatting = [.sortedKeys]
            let data = try encoder.encode(Archive(schema: 1, entries: candidate))
            guard data.count <= Self.maximumBytes else { return false }
            // The runtime creates its own directory after setup; this never
            // creates an install, profile or settings file on a fresh device.
            try data.write(to: file, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
            entries = candidate; previous = state
            return true
        } catch { return false }
    }
}
