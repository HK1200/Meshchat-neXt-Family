// SPDX-License-Identifier: 0BSD
import Foundation
import UserNotifications

/// OS delivery settings and bounded local timing, without names, addresses,
/// message contents, tokens or coordinates. A saved hash binds an accepted
/// request to the existing unread ledger; it is never an alert timestamp.
struct NextMessageAlertPolicy: Codable, Equatable {
    let authorization: Int
    let lockScreen: Int
    var banners: Int? = nil
    var notificationCenter: Int? = nil
    var sounds: Int? = nil
    var scheduledDelivery: Int? = nil

    init(authorization: UNAuthorizationStatus, lockScreen: UNNotificationSetting) {
        self.authorization = authorization.rawValue; self.lockScreen = lockScreen.rawValue
    }
    init(_ settings: UNNotificationSettings) {
        authorization = settings.authorizationStatus.rawValue
        lockScreen = settings.lockScreenSetting.rawValue
        banners = settings.alertSetting.rawValue
        notificationCenter = settings.notificationCenterSetting.rawValue
        sounds = settings.soundSetting.rawValue
        scheduledDelivery = settings.scheduledDeliverySetting.rawValue
    }
    var isValid: Bool {
        (0...4).contains(authorization) && (0...2).contains(lockScreen) &&
        [banners, notificationCenter, sounds, scheduledDelivery].allSatisfy { value in
            value.map { (0...2).contains($0) } ?? true
        }
    }
}

@MainActor
final class NextMessageAlertTrace {
    enum Event: String, Codable {
        case settings, attempt, accepted, rejected, presented, suppressedPush, response
        case runtimeUnavailable, refreshFailed
    }
    struct Entry: Codable {
        let event: Event
        let recordedAt: TimeInterval
        let hash: String?
        let policy: NextMessageAlertPolicy?
        let applicationState: Int?
        let errorCode: Int?
        var isValid: Bool {
            recordedAt.isFinite && (hash.map { $0.utf8.count == 64 &&
                $0.range(of: "^[a-f0-9]{64}$", options: .regularExpression) != nil } ?? true) &&
            (policy?.isValid ?? true) && (applicationState.map { (0...2).contains($0) } ?? true)
        }
    }
    private let file: URL
    private let clock: () -> TimeInterval
    private var entries: [Entry]

    static func application() -> NextMessageAlertTrace? {
        guard let folder = try? FileManager.default.url(for: .applicationSupportDirectory,
            in: .userDomainMask, appropriateFor: nil, create: true) else { return nil }
        return NextMessageAlertTrace(file: folder.appendingPathComponent("next-message-alert-state.json"))
    }
    init(file: URL, clock: @escaping () -> TimeInterval = { Date().timeIntervalSince1970 }) {
        self.file = file; self.clock = clock
        let attributes = try? FileManager.default.attributesOfItem(atPath: file.path)
        let size = (attributes?[.size] as? NSNumber)?.intValue ?? 0
        if size <= 65_536, let data = try? Data(contentsOf: file),
           let saved = try? JSONDecoder().decode([Entry].self, from: data) {
            entries = Array(saved.filter(\.isValid).suffix(80))
        } else { entries = [] }
    }
    func record(_ event: Event, hash: String? = nil, policy: NextMessageAlertPolicy? = nil,
                applicationState: Int? = nil, errorCode: Int? = nil) {
        let safeHash = hash.flatMap { value in
            value.utf8.count == 64 && value.range(of: "^[a-f0-9]{64}$", options: .regularExpression) != nil ? value : nil
        }
        let now = clock()
        guard now.isFinite else { return }
        // Repeated failed refreshes must not generate a continuous disk log.
        if let previous = entries.last, previous.event == event, previous.hash == safeHash,
           previous.policy == policy, previous.applicationState == applicationState,
           previous.errorCode == errorCode, now >= previous.recordedAt,
           now - previous.recordedAt < 30 { return }
        let entry = Entry(event: event, recordedAt: now, hash: safeHash, policy: policy,
                          applicationState: applicationState, errorCode: errorCode)
        guard entry.isValid else { return }
        entries = Array(entries.suffix(79)); entries.append(entry)
        do {
            let data = try JSONEncoder().encode(entries)
            guard data.count <= 65_536 else { return }
            try data.write(to: file, options: .atomic)
            try FileManager.default.setAttributes([.posixPermissions: 0o600,
                .protectionKey: FileProtectionType.completeUntilFirstUserAuthentication], ofItemAtPath: file.path)
            var path = file
            var values = URLResourceValues(); values.isExcludedFromBackup = true
            try path.setResourceValues(values)
        } catch {
            // Diagnostics must never fail, retry or suppress an actual alert.
        }
    }
}
