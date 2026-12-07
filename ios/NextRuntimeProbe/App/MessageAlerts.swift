import SwiftUI
import UIKit
import UserNotifications

struct NextUnreadNotice: Codable, Equatable {
    let id: Int
    let hash: String
    let peer: String
    var meshcoreKey: String? = nil
    var isValid: Bool {
        (meshcoreKey == nil || (meshcoreKey?.utf8.count == 73 &&
            meshcoreKey?.range(of: "^meshcore-[a-f0-9]{64}$", options: .regularExpression) != nil)) &&
        id > 0 && hash.utf8.count == 64 && peer.utf8.count == 32 &&
        hash.range(of: "^[a-f0-9]{64}$", options: .regularExpression) != nil &&
        peer.range(of: "^[a-f0-9]{32}$", options: .regularExpression) != nil
    }
}

@MainActor
protocol NextAlertPosting {
    func authorization() async -> UNAuthorizationStatus
    func requestAuthorization() async throws -> Bool
    func lockScreen() async -> UNNotificationSetting
    func post(_ notice: NextUnreadNotice) async throws
    func devicePolicy() async -> NextMessageAlertPolicy
}

extension NextAlertPosting {
    func lockScreen() async -> UNNotificationSetting { .notSupported }
    func devicePolicy() async -> NextMessageAlertPolicy {
        let status = await authorization()
        let setting = await lockScreen()
        return NextMessageAlertPolicy(authorization: status, lockScreen: setting)
    }
}

@MainActor
private struct NextSystemAlerts: NextAlertPosting {
    func devicePolicy() async -> NextMessageAlertPolicy {
        let settings = await UNUserNotificationCenter.current().notificationSettings()
        return NextMessageAlertPolicy(settings)
    }
    func authorization() async -> UNAuthorizationStatus {
        let settings = await UNUserNotificationCenter.current().notificationSettings()
        return settings.authorizationStatus
    }
    func lockScreen() async -> UNNotificationSetting {
        let settings = await UNUserNotificationCenter.current().notificationSettings()
        return settings.lockScreenSetting
    }
    func requestAuthorization() async throws -> Bool {
        try await UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound])
    }
    func post(_ notice: NextUnreadNotice) async throws {
        let content = UNMutableNotificationContent()
        content.title = "New neXt message"
        content.body = "Open Meshchat neXt to read it."
        content.sound = .default
        content.threadIdentifier = "next.contact." + (notice.meshcoreKey ?? notice.peer)
        content.userInfo = ["peer": notice.peer, "message": notice.hash]
        if let key = notice.meshcoreKey { content.userInfo["meshcore"] = key }
        try await UNUserNotificationCenter.current().add(
            UNNotificationRequest(identifier: "next.message." + (notice.meshcoreKey ?? notice.peer), content: content, trigger: nil)
        )
    }
}

@MainActor
final class NextMessageAlerts: NSObject, ObservableObject, UIApplicationDelegate, UNUserNotificationCenterDelegate {
    @Published private(set) var lockScreenSetting: UNNotificationSetting = .notSupported
    @Published private(set) var authorization: UNAuthorizationStatus = .notDetermined
    @Published private(set) var requestedAddress: String?
    @Published private(set) var requestedMeshCoreKey: String?
    let push: NextPushRegistration
    var callAlertsLaunch: (@MainActor () -> Void)?
    var radioAlertsLaunch: (@MainActor ([String]?) -> Void)?
    @Published private(set) var mailboxInboxRequested = false
    @Published private(set) var mailboxSyncGeneration = 0
    private var mailboxAcknowledgedGeneration = 0
    var mailboxSyncRequested: Bool { mailboxSyncGeneration > mailboxAcknowledgedGeneration }
    private let center: any NextAlertPosting
    private let defaults: UserDefaults
    private let trace: NextMessageAlertTrace?
    private var lastPolicy: NextMessageAlertPolicy?
    private let ledgerKey = "next.notifiedMessageIDs.v1"
    private let baselineKey = "next.notificationBaselineID.v1"
    private let meshcoreBaselineKey = "next.meshcoreNotificationBaselineID.v1"
    private var processing = false
    private var authorizing = false

    override init() {
        push = NextPushRegistration()
        center = NextSystemAlerts()
        defaults = .standard
        trace = NextMessageAlertTrace.application()
        super.init()
    }
    init(center: any NextAlertPosting, defaults: UserDefaults, push: NextPushRegistration? = nil,
         trace: NextMessageAlertTrace? = nil) {
        self.push = push ?? NextPushRegistration()
        self.center = center; self.defaults = defaults; self.trace = trace
        super.init()
    }
    func application(_ application: UIApplication,
                     didFinishLaunchingWithOptions options: [UIApplication.LaunchOptionsKey: Any]? = nil) -> Bool {
        UNUserNotificationCenter.current().delegate = self
        callAlertsLaunch?()
        radioAlertsLaunch?(options?[.bluetoothCentrals] as? [String])
        return true
    }
    func application(_ application: UIApplication, didRegisterForRemoteNotificationsWithDeviceToken token: Data) {
        push.receivedToken(token)
    }
    func application(_ application: UIApplication, didFailToRegisterForRemoteNotificationsWithError error: Error) {
        push.registrationFailed()
    }
    @discardableResult func requestMailboxSync(openInbox: Bool = false) -> Bool {
        guard push.configured, !push.stopping else { return false }
        mailboxSyncGeneration += 1
        if openInbox { mailboxInboxRequested = true }
        return true
    }
    func consumedMailboxInbox() { mailboxInboxRequested = false }
    func consumedMailboxSync(through generation: Int) {
        guard generation > mailboxAcknowledgedGeneration, generation <= mailboxSyncGeneration else { return }
        mailboxAcknowledgedGeneration = generation
    }
    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter,
                                           willPresent notification: UNNotification) async -> UNNotificationPresentationOptions {
        await presentationOptions(isPush: notification.request.trigger is UNPushNotificationTrigger)
    }
    func presentationOptions(isPush: Bool) -> UNNotificationPresentationOptions {
        let allowed = !isPush || requestMailboxSync()
        trace?.record(allowed ? .presented : .suppressedPush,
                      applicationState: UIApplication.shared.applicationState.rawValue)
        return allowed ? [.banner, .list, .sound] : []
    }
    var enabled: Bool { [.authorized, .provisional, .ephemeral].contains(authorization) }
    var reticulumBaselineID: Int {
        // The backend seeds its durable sequence above any older native
        // baseline, including previews that deleted unread history already.
        max(0, min(defaults.integer(forKey: baselineKey), 9_000_000_000_000_000))
    }
    func refreshAuthorization() async {
        let policy = await center.devicePolicy()
        authorization = UNAuthorizationStatus(rawValue: policy.authorization) ?? .notDetermined
        lockScreenSetting = UNNotificationSetting(rawValue: policy.lockScreen) ?? .notSupported
        if lastPolicy != policy {
            lastPolicy = policy
            trace?.record(.settings, policy: policy, applicationState: UIApplication.shared.applicationState.rawValue)
        }
    }

    func authorize(existing: [NextUnreadNotice]) async throws {
        guard !authorizing else { return }
        authorizing = true
        defer { authorizing = false }
        await refreshAuthorization()
        let previouslyEnabled = enabled
        if try await center.requestAuthorization() {
            if !previouslyEnabled {
                let valid = existing.filter(\.isValid)
                let reticulum = valid.filter { $0.meshcoreKey == nil }
                let meshcore = valid.filter { $0.meshcoreKey != nil }
                defaults.set(max(defaults.integer(forKey: baselineKey), reticulum.map(\.id).max() ?? 0), forKey: baselineKey)
                defaults.set(max(defaults.integer(forKey: meshcoreBaselineKey), meshcore.map(\.id).max() ?? 0), forKey: meshcoreBaselineKey)
                remember(valid.map(\.hash))
            }
        }
        await refreshAuthorization()
    }

    private func remember(_ additional: [String]) {
        var seen = Set<String>()
        let newestFirst = ((defaults.stringArray(forKey: ledgerKey) ?? []) + additional).reversed()
        let unique = newestFirst.filter { seen.insert($0).inserted }.prefix(2000)
        defaults.set(Array(unique.reversed()), forKey: ledgerKey)
    }

    func publish(_ notices: [NextUnreadNotice], appActive: Bool) async {
        guard !processing, !authorizing, !appActive else { return }
        processing = true
        defer { processing = false }
        await refreshAuthorization()
        guard enabled, !authorizing else { return }
        var known = Set(defaults.stringArray(forKey: ledgerKey) ?? [])
        for notice in notices where notice.isValid && notice.id > defaults.integer(forKey: notice.meshcoreKey == nil ? baselineKey : meshcoreBaselineKey) && !known.contains(notice.hash) {
            do {
                trace?.record(.attempt, hash: notice.hash, policy: lastPolicy,
                              applicationState: UIApplication.shared.applicationState.rawValue)
                try await center.post(notice)
                trace?.record(.accepted, hash: notice.hash, policy: lastPolicy,
                              applicationState: UIApplication.shared.applicationState.rawValue)
                known.insert(notice.hash)
                remember([notice.hash])
            } catch {
                trace?.record(.rejected, hash: notice.hash, policy: lastPolicy,
                              applicationState: UIApplication.shared.applicationState.rawValue,
                              errorCode: (error as NSError).code)
                // Retry on the next refresh; never mark an OS-rejected alert delivered.
            }
        }
    }

    func routeMessage(hash: String, peer: String, meshcoreKey: String? = nil) {
        let notice = NextUnreadNotice(id: 1, hash: hash, peer: peer, meshcoreKey: meshcoreKey)
        if notice.isValid {
            requestedAddress = meshcoreKey == nil ? peer : nil
            requestedMeshCoreKey = meshcoreKey
        }
    }
    func consumedRoute() { requestedAddress = nil; requestedMeshCoreKey = nil }

    func recordInboxFailure(_ event: NextMessageAlertTrace.Event, error: Error) {
        guard !(error is CancellationError) else { return }
        trace?.record(event, applicationState: UIApplication.shared.applicationState.rawValue,
                      errorCode: (error as NSError).code)
    }

    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter,
                                           didReceive response: UNNotificationResponse,
                                           withCompletionHandler completion: @escaping () -> Void) {
        let info = response.notification.request.content.userInfo
        completeNotificationResponse(action: response.actionIdentifier,
            isPush: response.notification.request.trigger is UNPushNotificationTrigger,
            hash: info["message"] as? String, peer: info["peer"] as? String,
            meshcoreKey: info["meshcore"] as? String,
            malformedMeshCoreKey: info["meshcore"] != nil && !(info["meshcore"] is String),
            completion: completion)
    }

    // UIKit can update its restoration snapshot inside this completion. The
    // async Objective-C bridge finishes on a cooperative worker, which aborts
    // on iPadOS when a locked-screen notification opens the app. Complete the
    // actual delegate callback on MainActor, including ignored/invalid actions.
    nonisolated func completeNotificationResponse(action: String, isPush: Bool,
            hash: String?, peer: String?, meshcoreKey: String?,
            malformedMeshCoreKey: Bool = false, completion: @escaping () -> Void) {
        Task { @MainActor in
            defer { completion() }
            guard action == UNNotificationDefaultActionIdentifier else { return }
            trace?.record(.response, hash: hash, applicationState: UIApplication.shared.applicationState.rawValue)
            if isPush { _ = requestMailboxSync(openInbox: true); return }
            guard !malformedMeshCoreKey, let hash, let peer else { return }
            routeMessage(hash: hash, peer: peer, meshcoreKey: meshcoreKey)
        }
    }

}

struct NextMessageAlertSettings: View {
    @ObservedObject var alerts: NextMessageAlerts
    let existing: () async throws -> [NextUnreadNotice]
    @Environment(\.scenePhase) private var scenePhase
    @Environment(\.openURL) private var openURL
    @Environment(\.dismiss) private var dismiss
    @State private var busy = false
    @State private var error = ""
    var onPermissionCheckup: (() -> Void)? = nil
    var onIdentityBackup: (() -> Void)? = nil
    var onProfileBackup: (() -> Void)? = nil
    var onOfflinePages: (() -> Void)? = nil

    var body: some View {
        NavigationStack {
            Form {
                Section("Message alerts") {
                    Text("Show a private alert when neXt receives an unread message while the app is not in front. Names and message text stay off the notification.")
                    LabeledContent("Notifications", value: alerts.enabled ? "Enabled" : "Not enabled")
                    if alerts.authorization == .notDetermined {
                        Button("Allow message alerts") {
                            busy = true
                            Task {
                                defer { busy = false }
                                do {
                                    let baseline = try await existing()
                                    try await alerts.authorize(existing: baseline)
                                }
                                catch { self.error = "Message alerts could not be prepared. Check that neXt is connected and try again." }
                            }
                        }.disabled(busy)
                    } else {
                        Button("Open neXt settings") {
                            if let url = URL(string: UIApplication.openSettingsURLString) { openURL(url) }
                        }
                    }
                    if !error.isEmpty { Text(error).foregroundStyle(.red) }
                }
                if let onPermissionCheckup {
                    Section { Button("Permission checkup", action: onPermissionCheckup).accessibilityIdentifier("next-open-permission-checkup") }
                }
                if let onIdentityBackup {
                    Section { Button("Identity backup", action: onIdentityBackup).accessibilityIdentifier("next-open-identity-backup") }
                }
                if let onProfileBackup {
                    Section { Button("Private app backup", action: onProfileBackup).accessibilityIdentifier("next-open-profile-backup") }
                }
                if let onOfflinePages {
                    Section { Button("Offline page archiving", action: onOfflinePages).accessibilityIdentifier("next-open-offline-pages") }
                }
                Section("When iOS pauses the app") {
                    Text("iOS may pause neXt after you switch apps or lock the screen. A connected Bluetooth radio can wake it when iOS permits. Internet-only alerts while fully suspended are not yet supported.")
                        .foregroundStyle(.secondary)
                }
            }
            .accessibilityIdentifier("next-message-alert-settings-form")
            .navigationTitle("Message alerts")
            .task(id: scenePhase) { if scenePhase == .active { await alerts.refreshAuthorization() } }
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } } }
        }
    }
}
