import Foundation

struct FamilyContact: Codable, Equatable, Identifiable, Sendable {
    let id: Int
    let name: String
    let addresses: [String: String]
    var identityPublicKey: String?
    var photo: String?

    var canShareLocation: Bool {
        ["lxmf", "meshcore"].contains { addresses[$0]?.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty == false }
    }

    var saveValue: [String: Any] {
        var value: [String: Any] = ["id": id, "name": name, "addresses": addresses]
        value["identityPublicKey"] = identityPublicKey
        value["photo"] = photo
        return value
    }
}

struct FamilyMessageAttachment: Decodable, Equatable, Sendable {
    let name: String
    let size: Int
    let image: String?
}

struct FamilyMessage: Decodable, Equatable, Identifiable, Sendable {
    let id: String
    let text: String
    let status: String
    let incoming: Bool
    var read: Bool?
    let attachments: [FamilyMessageAttachment]?
    let attachment: FamilyMessageAttachment?
    let attachmentError: String?

    var files: [FamilyMessageAttachment] { attachments ?? attachment.map { [$0] } ?? [] }
}

struct FamilyMailbox: Decodable, Equatable, Sendable {
    let address: String
    let status: String
}

struct FamilyCallRoute: Decodable, Equatable, Sendable, Identifiable {
    let service: String
    let automatic: Bool
    let reason: String
    let measured: Bool
    let score: Double
    var id: String { service }
    var name: String { service == "sip" ? "SIP" : "Reticulum" }
}

struct FamilyPeer: Decodable, Equatable, Sendable {
    let host: String
    let port: Int
    let enabled: Bool
}

struct FamilyTCPConnection: Decodable, Equatable, Identifiable, Sendable {
    let id: String
    let enabled: Bool
    let host: String
    let port: Int
    let online: Bool
    var endpoint: String { "\(host):\(port)" }
    var status: String { enabled ? (online ? "Connected" : "Offline") : "Disabled" }
}

struct FamilyDiscoveredClient: Decodable, Equatable, Identifiable, Sendable {
    let name: String
    let service: String
    let address: String
    var id: String { address }
}

struct FamilyClientLookup: Decodable, Equatable, Sendable {
    let pending: Bool?
    let message: String?
    let client: FamilyDiscoveredClient?
}

struct FamilyContactCard: Decodable, Equatable, Sendable {
    let name: String?
    let addresses: [String: String]
    let identityPublicKey: String?
}

struct FamilyLocationFix: Decodable, Equatable, Sendable {
    let latitude: Double
    let longitude: Double
    let last_update: Double
}

struct FamilyLocationState: Decodable, Equatable, Sendable {
    let mapEnabled: Bool
    let userControls: Bool
    let active: Bool
    let duration: String?
    let until: Double?
    let contactIds: [Int]
    let locations: [String: FamilyLocationFix]
    var hasFreshFix: Bool? = nil
    var error: String? = nil
}

struct FamilyRoomCard: Decodable, Equatable, Sendable {
    let name: String
    let service: String
    let channel: String
    let key: String
}

struct FamilyRoom: Decodable, Equatable, Identifiable, Sendable {
    let service: String?
    let id: Int
    let name: String
    let key: String
    let channel: String
    let readOnly: Bool
    let hasPassword: Bool?
}

struct FamilyRoomMessage: Decodable, Equatable, Identifiable, Sendable {
    let participantId: String?
    let reportedName: String?
    let savedName: String?
    let seq: Int
    let nick: String?
    let text: String
    let delivery: String?
    var id: Int { seq }
}

struct FamilyRoomState: Decodable, Equatable, Sendable {
    let maxMessageBytes: Int?
    let joined: Bool
    let status: String
    let error: String?
    let messages: [FamilyRoomMessage]
}

struct FamilyRoomHub: Decodable, Equatable, Identifiable, Sendable {
    let hubHash: String
    let name: String
    var id: String { hubHash }
}

struct FamilyRoomListing: Decodable, Equatable, Sendable {
    struct Channel: Decodable, Equatable, Identifiable, Sendable {
        let channel: String
        let hasPassword: Bool
        var id: String { channel }
    }
    let hubHash: String
    let status: String
    let rooms: [Channel]
}

struct FamilyRNode: Decodable, Equatable, Sendable {
    let enabled: Bool
    let endpoint: String
    let transport: String?
    let frequency: Double
    let bandwidth: Double
    let sf: Int
    let cr: Int
    let power: Int
}

struct FamilyRNodeRuntime: Decodable, Equatable, Sendable {
    struct Battery: Decodable, Equatable, Sendable {
        let percent: Double
        let state: String
    }
    let online: Bool
    let connecting: Bool
    let battery: Battery?
    let error: String
}

struct FamilyVoiceState: Decodable, Equatable, Sendable {
    let enabled: Bool
    let ready: Bool
    let call_state: String
    let call_id: String?
    let caller_name: String?
    let target: String?
    let address: String?
    let error: String?
    let muted: Bool?
    let profile: String?
    let lastIncoming: String?
    let sentFrames: Int?
    let receivedFrames: Int?

    var active: Bool { call_state != "idle" && call_id?.isEmpty == false }
}

struct FamilyMapPack: Decodable, Equatable, Identifiable, Sendable {
    struct Center: Decodable, Equatable, Sendable {
        let lat: Double
        let lon: Double
    }
    let id: String
    let name: String
    let minZoom: Int
    let maxZoom: Int
    let center: Center?
}

struct FamilyCallAlertRoute: Codable, Equatable, Sendable {
    let provider: String
    let audience: String
}

struct FamilyMailboxRoute: Codable, Equatable, Sendable {
    let provider: String
    let audience: String
    let relay: String
}

struct FamilyMeshCoreState: Decodable, Equatable, Sendable {
    struct RoomAnnounce: Decodable, Equatable, Identifiable, Sendable {
        let name: String
        let key: String
        var id: String { key }
    }
    let roomAnnounces: [RoomAnnounce]?
    struct Config: Decodable, Equatable, Sendable {
        let enabled: Bool
        let receive: Bool
        let target: String
    }
    struct Battery: Decodable, Equatable, Sendable { let voltage_mv: Int }
    let enabled: Bool
    let connected: Bool
    let name: String
    let error: String
    let config: Config?
    let battery: Battery?
}

struct FamilyReply: Decodable, Equatable, Sendable {
    let ok: Bool
    var error: String?
    var retryable: String?
    var token: String?
    var callRoutes: [String: [FamilyCallRoute]]?
    var messageRoutes: [String: [FamilyMessageRoute]]?
    var setupComplete: Bool?
    var tcpOnline: Bool?
    var tcpConnections: [FamilyTCPConnection]?
    var tcpSession: String?
    var address: String?
    var deviceName: String?
    var peer: FamilyPeer?
    var meshcore: FamilyMeshCoreState?
    var rnode: FamilyRNode?
    var rnodeRuntime: FamilyRNodeRuntime?
    var voiceSupported: Bool?
    var voiceKeepAwake: Bool?
    var voice: FamilyVoiceState?
    var mailbox: FamilyMailbox?
    var mailboxRoute: FamilyMailboxRoute?
    var callAlertRoute: FamilyCallAlertRoute?
    var location: FamilyLocationState?
    var locationBackgroundEnabled: Bool?
    var activeMap: String?
    var mapPacks: [FamilyMapPack]?
    var mapImportPath: String?
    var tile: Data?
    var attachmentPath: String?
    var incomingDeliveryLimit: Int?
    var contacts: [FamilyContact]?
    var roomsEnabled: Bool?
    var rooms: [FamilyRoom]?
    var roomRuntime: [String: FamilyRoomState]?
    var rrcHubs: [FamilyRoomHub]?
    var roomDiscovery: [FamilyRoomListing]?
    var roomError: String?
    var rrcIdentity: String?
    var announces: [FamilyDiscoveredClient]?
    var clientLookup: FamilyClientLookup?
    var contactCardText: String?
    var card: FamilyContactCard?
    var roomCard: FamilyRoomCard?
    var messages: [String: [FamilyMessage]]?
}

actor FamilyClient {
    private var started = false

    func request(_ json: String) throws -> FamilyReply {
        if !started {
            guard let resources = Bundle.main.resourceURL else { throw BridgeError.unavailable }
            let support = try FileManager.default.url(
                for: .applicationSupportDirectory, in: .userDomainMask, appropriateFor: nil, create: true
            )
            var folder = support.appendingPathComponent("FamilyTCP", isDirectory: true)
            #if DEBUG
            if ProcessInfo.processInfo.arguments.contains("--isolated-family-test") {
                folder = support.appendingPathComponent("SimulatorTests", isDirectory: true)
                    .appendingPathComponent(
                        UUID(uuidString: ProcessInfo.processInfo.environment["FAMILY_TEST_PROFILE"] ?? "")?.uuidString
                            ?? UUID().uuidString,
                        isDirectory: true
                    )
            }
            #endif
            let home = resources.appendingPathComponent("python").path
            let modules = resources.appendingPathComponent("staged").path
            family_runtime_set_inbox_changed {
                NotificationCenter.default.post(name: .familyInboxData, object: nil)
            }
            family_runtime_set_https_post { url, body, length in
                guard let url, let body else { return 400 }
                return FamilyNativeHTTPS.post(String(cString: url), body: Data(bytes: body, count: length))
            }
            family_runtime_set_bluetooth { request in
                guard let request else { return nil }
                return strdup(FamilyBluetooth.shared.request(String(cString: request)))
            }
            started = family_runtime_start(home, modules, folder.path)
            guard started else {
                let detail = family_runtime_startup_error().map { String(cString: $0) } ?? ""
                throw BridgeError.startup(detail.isEmpty ? "The embedded Reticulum runtime could not start." : detail)
            }
        }
        guard let response = family_runtime_request(json) else {
            let detail = family_runtime_request_error().map { String(cString: $0) } ?? ""
            throw BridgeError.request(detail.isEmpty ? "Family could not complete this request. Please try again." : detail)
        }
        defer { free(response) }
        return try JSONDecoder().decode(FamilyReply.self, from: Data(String(cString: response).utf8))
    }

    private enum BridgeError: LocalizedError {
        case unavailable
        case startup(String)
        case request(String)

        var errorDescription: String? {
            switch self {
            case .unavailable: "The embedded Reticulum runtime is unavailable. Close Family completely and reopen it."
            case .startup(let detail), .request(let detail): detail
            }
        }
    }
}
