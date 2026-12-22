import XCTest
@testable import FamilyLive

@MainActor private final class MailboxTestServices: NextPushStoring, NextPushUploading, NextPushDevice {
    var stored: Data?
    var failDelete = false
    var registrations = 0
    var unregistrations = 0
    var uploads: [URLRequest] = []
    var reachable = false

    func load() -> Data? { stored }
    func save(_ data: Data?) -> Bool {
        if data == nil && failDelete { return false }
        stored = data
        return true
    }
    func authorize() async throws -> Bool { true }
    func register() { registrations += 1 }
    func unregister() { unregistrations += 1 }
    func upload(_ request: URLRequest) async throws -> Int {
        uploads.append(request)
        guard reachable else { throw URLError(.cannotFindHost) }
        return 204
    }
    func registration() -> FamilyPushRegistration {
        FamilyPushRegistration(store: self, uploader: self, device: self)
    }
}

final class FamilyProviderRecoveryTests: XCTestCase {
    private let code = String(repeating: "ab", count: 32)
    private let provider = "https://test.example.invalid"

    @MainActor private func settle(_ registration: FamilyPushRegistration) async throws {
        for _ in 0..<200 {
            if !registration.busy { return }
            try await Task.sleep(for: .milliseconds(5))
        }
        XCTFail("Mock provider did not finish")
    }

    @MainActor private func state() throws -> FamilyReply {
        try JSONDecoder().decode(FamilyReply.self, from: Data("""
        {"ok":true,"address":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
         "mailbox":{"address":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","status":"pending"}}
        """.utf8))
    }

    @MainActor func testFailedSetupAndTurnOffAllowGuardianRecoveryAfterRestart() async throws {
        let services = MailboxTestServices()
        let push = services.registration()
        let snapshot = try state()
        await push.enable(provider: provider, secret: code, state: snapshot) { true }
        push.receivedToken(Data(repeating: 1, count: 32))
        try await settle(push)
        XCTAssertTrue(push.status.hasPrefix("Provider setup pending"))
        XCTAssertEqual(push.providerHost, "test.example.invalid")
        push.forgetPendingProvider(guardianUnlocked: true)
        XCTAssertTrue(push.configured)
        push.disable()
        push.forgetPendingProvider(guardianUnlocked: true)
        XCTAssertTrue(push.configured, "Cannot drop an in-flight removal")
        try await settle(push)
        XCTAssertTrue(push.stopping)
        XCTAssertEqual(services.uploads.count, 2)
        let restored = services.registration()
        XCTAssertTrue(restored.stopping)
        restored.forgetPendingProvider(guardianUnlocked: false)
        XCTAssertNotNil(services.stored)
        services.failDelete = true
        restored.forgetPendingProvider(guardianUnlocked: true)
        XCTAssertTrue(restored.stopping)
        services.failDelete = false
        restored.forgetPendingProvider(guardianUnlocked: true)
        XCTAssertFalse(restored.configured)
        XCTAssertNil(services.stored)
        XCTAssertTrue(restored.status.contains("unconfirmed"))
        restored.refresh(snapshot)
        restored.receivedToken(Data(repeating: 2, count: 32))
        restored.retry()
        XCTAssertEqual(services.uploads.count, 2)
        XCTAssertEqual(services.registrations, 1)
        XCTAssertFalse(services.registration().configured)
        services.reachable = true
        await restored.enable(provider: "https://fixed.example.invalid", secret: code, state: snapshot) { true }
        restored.receivedToken(Data(repeating: 3, count: 32))
        try await settle(restored)
        XCTAssertEqual(restored.status, "On")
        XCTAssertEqual(services.uploads.last?.url?.host, "fixed.example.invalid")
        XCTAssertEqual(services.uploads.count, 3)
    }

    @MainActor func testExistingPendingKeychainRecordStillRetriesOnlyRemoval() async throws {
        let services = MailboxTestServices()
        services.stored = Data("""
        {"provider":"https://old.example.invalid","secret":"\(code)",
         "recipient":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","mailbox":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
         "revoking":true,"mayBeRegistered":true}
        """.utf8)
        let restored = services.registration()
        XCTAssertTrue(restored.stopping)
        services.reachable = true
        restored.refresh(try state())
        try await settle(restored)
        XCTAssertEqual(services.registrations, 0)
        XCTAssertEqual(services.uploads.count, 1)
        let request = try XCTUnwrap(services.uploads.first)
        let body = try JSONSerialization.jsonObject(with: XCTUnwrap(request.httpBody)) as? [String: Any]
        XCTAssertTrue(body?["token"] is NSNull)
        XCTAssertEqual(body?["senders"] as? [String], [])
        XCTAssertEqual(restored.status, "Off")
        XCTAssertNil(services.stored)
    }

    func testCombinedPasteRequiresOnlyAnHTTPSOriginAndOneValidCode() throws {
        let pair = try XCTUnwrap(FamilyProviderSetup("\(provider) \(code)\n"))
        XCTAssertEqual(pair.provider, provider)
        XCTAssertEqual(pair.code, code)
        for invalid in ["http://example.invalid", provider + "/path", "https://u@example.invalid",
                        provider + "?query", provider + "#part", provider + ":0", provider + ":65536"] {
            XCTAssertNil(FamilyProviderSetup("\(invalid) \(code)"))
        }
        XCTAssertNil(FamilyProviderSetup(provider))
        XCTAssertNil(FamilyProviderSetup("\(provider) 00"))
        XCTAssertNil(FamilyProviderSetup("\(provider) \(code) extra"))
    }
}
