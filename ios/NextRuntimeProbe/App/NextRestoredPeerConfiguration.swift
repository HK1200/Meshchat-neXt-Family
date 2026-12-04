// SPDX-License-Identifier: 0BSD
import Foundation

/// Rebuild native transport settings after a confirmed cold profile restore.
/// Simulator archives keep their bundled private peer when no peer edit exists.
enum NextRestoredPeerConfiguration {
    private struct Fixture: Decodable { let host: String; let port: Int }
    enum Failure: Error { case invalidFixture }

    static func make(original: Data?, defaults: UserDefaults,
                     simulatorFixture: Data? = nil) throws -> Data {
        var body = try original.map { try JSONSerialization.jsonObject(with: $0) as? [String: Any] ?? [:] } ?? [:]
        let fixture = try simulatorFixture.map { try JSONDecoder().decode(Fixture.self, from: $0) }
        if let fixture {
            guard fixture.host == "127.0.0.1", (1...65535).contains(fixture.port) else { throw Failure.invalidFixture }
        }
        var host = defaults.string(forKey: "tcpHost") ?? "rmap.world"
        var port = Int(defaults.string(forKey: "tcpPort") ?? "4343") ?? 4343
        let peers: [NextTCPPeer]
        if let raw = defaults.string(forKey: "tcpPeers"), !raw.isEmpty {
            peers = try JSONDecoder().decode([NextTCPPeer].self, from: Data(raw.utf8))
        } else if let fixture {
            // This matches the normal unedited simulator launch. AppStorage's
            // registered production defaults are not an edited test profile.
            host = fixture.host; port = fixture.port
            peers = [NextTCPPeer(id: "peer-0", host: host, port: port, enabled: true)]
        } else {
            peers = NextTCPPeer.initial(host: host, port: port)
        }
        if fixture != nil {
            guard peers.allSatisfy({ $0.host == "127.0.0.1" && (1...65535).contains($0.port) }) else { throw Failure.invalidFixture }
        }
        body["host"] = host; body["port"] = port
        body["address"] = defaults.string(forKey: "testAddress") ?? ""
        body["peers"] = try JSONSerialization.jsonObject(with: Data(NextTCPPeer.encodeSettings(peers).utf8))
        body["notification_floor"] = defaults.integer(forKey: NextProfileNotificationBaselines.reticulumKey)
        return try JSONSerialization.data(withJSONObject: body)
    }
}
