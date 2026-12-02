// SPDX-License-Identifier: 0BSD
import XCTest
@testable import NextRuntimeProbe

/// Exercise the bundled iOS POSIX/key APIs through the real private HTTP
/// boundary. This creates only a disposable simulator management key and
/// never requests a path, identifies to a peer or changes the messaging key.
@MainActor
final class RemoteManagementRuntimeTests: XCTestCase {
    func testBundledIdentityPickerPersistsPublicMetadataAndRefusesOverwrite() async throws {
        let session = try await NextRuntimeProbe.NextRuntimeLauncher.shared.session(configuration: nil)
        let base = session.url
        func get(_ path: String) async throws -> [String: Any] {
            let (data, response) = try await NextRuntimeProbe.NextHTTP.shared.data(from: URL(string: path, relativeTo: base)!)
            XCTAssertEqual((response as? HTTPURLResponse)?.statusCode, 200)
            return try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])
        }
        let original = try await get("/api/v1/config")
        let own = try XCTUnwrap((original["config"] as? [String: Any])?["lxmf_address_hash"] as? String)
        let before = try await get("/api/v1/reticulum/management-identities")
        let previous = try XCTUnwrap(before["identities"] as? [[String: String]])
        let csrf = try await get("/api/v1/auth/csrf")
        let token = try XCTUnwrap(csrf["csrf_token"] as? String)
        let name = "native-" + UUID().uuidString
        var request = URLRequest(url: URL(string: "/api/v1/reticulum/management-identities", relativeTo: base)!)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue(token, forHTTPHeaderField: "X-CSRF-Token")
        request.setValue("http://127.0.0.1:\(base.port!)", forHTTPHeaderField: "Origin")
        request.httpBody = try JSONSerialization.data(withJSONObject: ["name": name])
        let (data, response) = try await NextRuntimeProbe.NextHTTP.shared.data(for: request)
        XCTAssertEqual((response as? HTTPURLResponse)?.statusCode, 200)
        let saved = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])
        let identity = try XCTUnwrap(saved["identity"] as? [String: String])
        XCTAssertEqual(Set(identity.keys), ["name", "path", "hash"])
        XCTAssertEqual(identity["name"], name)
        XCTAssertEqual(identity["path"], "ios-management:" + name)
        XCTAssertEqual(identity["hash"]?.count, 32)
        let (_, duplicate) = try await NextRuntimeProbe.NextHTTP.shared.data(for: request)
        XCTAssertEqual((duplicate as? HTTPURLResponse)?.statusCode, 409)
        let after = try await get("/api/v1/reticulum/management-identities")
        let current = try XCTUnwrap(after["identities"] as? [[String: String]])
        XCTAssertEqual(current.count, previous.count + 1)
        XCTAssertTrue(current.contains(identity))
        XCTAssertTrue(previous.allSatisfy { current.contains($0) })
        let config = try await get("/api/v1/config")
        XCTAssertEqual((config["config"] as? [String: Any])?["lxmf_address_hash"] as? String, own)
    }
}
