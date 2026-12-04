// SPDX-License-Identifier: 0BSD
import Foundation
import XCTest
@testable import NextRuntimeProbe

final class RestoredPeerConfigurationTests: XCTestCase {
    private func preferences() throws -> UserDefaults {
        let name = "restored-peer-settings-" + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: name))
        addTeardownBlock { defaults.removePersistentDomain(forName: name) }
        return defaults
    }
    private func fixture(host: String = "127.0.0.1", port: Int = 44242) throws -> Data {
        try JSONSerialization.data(withJSONObject: ["host": host, "port": port])
    }
    private func decode(_ data: Data) throws -> [String: Any] {
        try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])
    }
    private func peers(_ data: Data) throws -> [NextTCPPeer] {
        let value = try decode(data)
        return try JSONDecoder().decode([NextTCPPeer].self,
            from: JSONSerialization.data(withJSONObject: try XCTUnwrap(value["peers"])))
    }
    func testUneditedSimulatorRestoreDoesNotInsertPublicProductionDefaults() throws {
        let defaults = try preferences()
        defaults.register(defaults: ["tcpHost": "rmap.world", "tcpPort": "4343", "tcpPeers": "", "testAddress": ""])
        defaults.set(42, forKey: NextProfileNotificationBaselines.reticulumKey)
        let result = try NextRestoredPeerConfiguration.make(original: nil, defaults: defaults, simulatorFixture: fixture())
        XCTAssertEqual(try peers(result), [NextTCPPeer(id: "peer-0", host: "127.0.0.1", port: 44242, enabled: true)])
        let body = try decode(result)
        XCTAssertEqual(body["host"] as? String, "127.0.0.1")
        XCTAssertEqual(body["port"] as? Int, 44242)
        XCTAssertEqual(body["notification_floor"] as? Int, 42)
        XCTAssertEqual(defaults.string(forKey: "tcpHost"), "rmap.world", "Resolving startup must not edit saved preferences")
    }
    func testSavedPrivatePeerEditsAndDisabledRowsSurviveRestore() throws {
        let defaults = try preferences()
        let saved = [NextTCPPeer(id: "primary", host: "127.0.0.1", port: 44001, enabled: true),
                     NextTCPPeer(id: "second", host: "127.0.0.1", port: 44002, enabled: false)]
        defaults.set(try NextTCPPeer.encodeSettings(saved), forKey: "tcpPeers")
        let original = try JSONSerialization.data(withJSONObject: ["notification_floor": 999, "preserved": "value"])
        let result = try NextRestoredPeerConfiguration.make(original: original, defaults: defaults, simulatorFixture: fixture())
        XCTAssertEqual(try peers(result), saved)
        XCTAssertEqual(try decode(result)["preserved"] as? String, "value")
        XCTAssertEqual(try decode(result)["notification_floor"] as? Int, 0, "The restored sequence floor replaces the newer one")
    }
    func testProductionRestoreKeepsAllFourDefaultPeers() throws {
        let result = try NextRestoredPeerConfiguration.make(original: nil, defaults: preferences())
        XCTAssertEqual(try peers(result), NextTCPPeer.initial(host: "rmap.world", port: 4343))
        XCTAssertEqual(try peers(result).count, 4)
        XCTAssertTrue(try peers(result).allSatisfy(\.enabled))
    }
    func testProductionCustomPeersAreNotReplacedByDefaults() throws {
        let defaults = try preferences()
        let saved = [NextTCPPeer(id: "private", host: "192.168.0.2", port: 53317, enabled: false)]
        defaults.set(try NextTCPPeer.encodeSettings(saved), forKey: "tcpPeers")
        defaults.set(String(repeating: "a", count: 32), forKey: "testAddress")
        let result = try NextRestoredPeerConfiguration.make(original: nil, defaults: defaults)
        XCTAssertEqual(try peers(result), saved)
        XCTAssertEqual(try decode(result)["address"] as? String, String(repeating: "a", count: 32))
    }
    func testProductionLegacySinglePeerKeepsItsAddressAndDisabledBackups() throws {
        let defaults = try preferences()
        defaults.set("private.example", forKey: "tcpHost"); defaults.set("44242", forKey: "tcpPort")
        let result = try NextRestoredPeerConfiguration.make(original: nil, defaults: defaults)
        XCTAssertEqual(try peers(result), NextTCPPeer.initial(host: "private.example", port: 44242))
        XCTAssertEqual(try peers(result).filter(\.enabled).count, 1)
    }
    func testPublicPeerInASimulatorBackupIsRejectedEvenWhenDisabled() throws {
        let defaults = try preferences()
        defaults.set(try NextTCPPeer.encodeSettings([NextTCPPeer(id: "bad", host: "rmap.world", port: 4343, enabled: false)]), forKey: "tcpPeers")
        XCTAssertThrowsError(try NextRestoredPeerConfiguration.make(original: nil, defaults: defaults, simulatorFixture: fixture()))
    }
    func testMalformedSavedPeerSettingsAreNotSilentlyReset() throws {
        let defaults = try preferences(); defaults.set("broken", forKey: "tcpPeers")
        XCTAssertThrowsError(try NextRestoredPeerConfiguration.make(original: nil, defaults: defaults))
        XCTAssertEqual(defaults.string(forKey: "tcpPeers"), "broken")
    }
    func testInvalidFixtureCannotEnableAnExternalConnection() throws {
        let defaults = try preferences()
        for data in [try fixture(host: "rmap.world"), try fixture(port: 0), try fixture(port: 65536), Data("{}".utf8)] {
            XCTAssertThrowsError(try NextRestoredPeerConfiguration.make(original: nil, defaults: defaults, simulatorFixture: data))
        }
    }
}
