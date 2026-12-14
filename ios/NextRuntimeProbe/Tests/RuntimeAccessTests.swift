import XCTest
import Darwin
import Dispatch

private final class RefusedRequestCapture: @unchecked Sendable {
    private let lock = NSLock()
    private var requests: [URLRequest] = []
    func reset() { lock.lock(); requests = []; lock.unlock() }
    func append(_ request: URLRequest) { lock.lock(); requests.append(request); lock.unlock() }
    func snapshot() -> [URLRequest] { lock.lock(); defer { lock.unlock() }; return requests }
}

private final class RefusedLocalRequest: URLProtocol, @unchecked Sendable {
    static let captured = RefusedRequestCapture()
    private let delivery = DispatchQueue(label: "next-refused-request-fixture")
    private let lock = NSLock()
    private var stopped = false
    override class func canInit(with request: URLRequest) -> Bool { request.url?.host == "127.0.0.1" }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        Self.captured.append(request)
        // Model an asynchronous transport failure. Delivering it inline races
        // URLSession's first request startup on the Intel hosted simulator.
        delivery.async { [weak self] in
            guard let self else { return }
            self.lock.lock(); let permitted = !self.stopped; self.lock.unlock()
            guard permitted else { return }
            self.client?.urlProtocol(self, didFailWithError: URLError(.cannotConnectToHost))
        }
    }
    override func stopLoading() {
        lock.lock(); stopped = true; lock.unlock()
    }
}

final class RuntimeAccessTests: XCTestCase {
    private let capability = String(repeating: "a", count: 43)
    private func info(pid: Int32? = nil, origin: String = "http://127.0.0.1:12345") throws -> Data {
        try JSONSerialization.data(withJSONObject: ["version": 1, "generation": next_probe_listener_generation(),
            "pid": pid ?? ProcessInfo.processInfo.processIdentifier, "origin": origin,
            "instance": String(repeating: "b", count: 32), "capability": capability])
    }
    func testNativeRequestsKeepBodyAndCSRFButRefuseOtherOrigins() throws {
        let client = NextHTTP(), base = try XCTUnwrap(URL(string: "http://127.0.0.1:12345/#/messages"))
        try client.configure(info(), for: base)
        var request = URLRequest(url: try XCTUnwrap(URL(string: "http://127.0.0.1:12345/api/v1/config")))
        request.httpMethod = "PATCH"
        request.httpBody = Data("{}".utf8)
        request.setValue("private-csrf-fixture", forHTTPHeaderField: "X-CSRF-Token")
        let result = try client.authorized(request)
        XCTAssertEqual(result.value(forHTTPHeaderField: "X-neXt-Session"), capability)
        XCTAssertEqual(result.value(forHTTPHeaderField: "X-CSRF-Token"), "private-csrf-fixture")
        XCTAssertEqual(result.httpBody, request.httpBody)
        XCTAssertFalse(result.httpShouldHandleCookies)
        let web = try client.webRequest(for: base)
        XCTAssertTrue(web.httpShouldHandleCookies)
        XCTAssertEqual(web.value(forHTTPHeaderField: "X-neXt-Session"), capability)
        for value in ["http://127.0.0.1:12346/", "https://example.invalid/", "http://localhost:12345/", "http://user@127.0.0.1:12345/"] {
            let foreign = try XCTUnwrap(URL(string: value))
            XCTAssertThrowsError(try client.authorized(URLRequest(url: foreign)))
            XCTAssertThrowsError(try client.webRequest(for: foreign))
        }
    }
    func testStaleOrForeignProcessMetadataCannotAuthorizeRequests() throws {
        let client = NextHTTP(), base = try XCTUnwrap(URL(string: "http://127.0.0.1:12345/"))
        XCTAssertThrowsError(try client.configure(info(pid: -1), for: base))
        XCTAssertThrowsError(try client.configure(info(origin: "http://127.0.0.1:54321"), for: base))
        XCTAssertThrowsError(try client.authorized(URLRequest(url: base)))
        try client.configure(info(), for: base)
        XCTAssertNoThrow(try client.authorized(URLRequest(url: base)))
        XCTAssertThrowsError(try client.configure(info(pid: -1), for: base))
        XCTAssertThrowsError(try client.authorized(URLRequest(url: base)))
    }
    func testMapTileSessionRequiresTheLiteralLocalBackend() throws {
        let own = try XCTUnwrap(URL(string: "http://127.0.0.1:12345/#/messages"))
        let script = try XCTUnwrap(NextMapTileAccess.script(for: own))
        XCTAssertFalse(script.contains("__NEXT_MAP_TILE_ORIGIN__"))
        for value in ["https://127.0.0.1:12345/", "http://localhost:12345/", "http://user@127.0.0.1:12345/", "http://127.0.0.1/", "https://example.invalid/"] {
            XCTAssertNil(NextMapTileAccess.script(for: try XCTUnwrap(URL(string: value))))
        }
    }

    func testBoundUnlistenedPortPreservesTheNativeTransportFailure() async throws {
        // Hold an unlistened loopback port so another process cannot claim
        // the fixture between reservation and the real URLSession request.
        let descriptor = Darwin.socket(AF_INET, SOCK_STREAM, 0)
        XCTAssertGreaterThanOrEqual(descriptor, 0)
        guard descriptor >= 0 else { throw URLError(.cannotConnectToHost) }
        defer { Darwin.close(descriptor) }
        var address = sockaddr_in()
        address.sin_len = UInt8(MemoryLayout<sockaddr_in>.size)
        address.sin_family = sa_family_t(AF_INET)
        address.sin_addr.s_addr = inet_addr("127.0.0.1")
        let bound = withUnsafePointer(to: &address) { pointer in
            pointer.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                Darwin.bind(descriptor, $0, socklen_t(MemoryLayout<sockaddr_in>.size))
            }
        }
        XCTAssertEqual(bound, 0)
        guard bound == 0 else { throw URLError(.cannotConnectToHost) }
        var length = socklen_t(MemoryLayout<sockaddr_in>.size)
        let named = withUnsafeMutablePointer(to: &address) { pointer in
            pointer.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                getsockname(descriptor, $0, &length)
            }
        }
        XCTAssertEqual(named, 0)
        let origin = "http://127.0.0.1:\(UInt16(bigEndian: address.sin_port))"
        let base = try XCTUnwrap(URL(string: origin))
        let client = NextHTTP()
        for method in ["GET", "PATCH"] {
            try client.configure(info(origin: origin), for: base)
            var request = URLRequest(url: base.appendingPathComponent("api/v1/config"))
            request.httpMethod = method; request.timeoutInterval = 2
            if method == "PATCH" { request.httpBody = Data("{}".utf8) }
            let previous = next_probe_listener_generation()
            var actual: URLError?
            do { _ = try await client.data(for: request); XCTFail("The closed listener must preserve its failure") }
            catch let error as URLError { actual = error }
            let failure = try XCTUnwrap(actual)
            // Apple may wait for this bound-but-unlistened socket until the
            // request deadline. Preserve either actual transport outcome;
            // only a refused connection asks the runtime to rebind.
            XCTAssertTrue([URLError.Code.cannotConnectToHost, .timedOut].contains(failure.code))
            let expected = previous + (failure.code == .cannotConnectToHost ? 1 : 0)
            XCTAssertEqual(next_probe_listener_generation(), expected)
        }
    }

    func testUnconfiguredOrForeignRequestsCannotTriggerListenerRecovery() async throws {
        let client = NextHTTP()
        let base = try XCTUnwrap(URL(string: "http://127.0.0.1:12345"))
        let previous = next_probe_listener_generation()
        for configured in [false, true] {
            if configured { try client.configure(info(), for: base) }
            let url: URL
            if configured { url = try XCTUnwrap(URL(string: "http://127.0.0.1:12346")) }
            else { url = base }
            do { _ = try await client.data(from: url); XCTFail("Reject a request without matching process authorization") }
            catch let error as URLError { XCTAssertEqual(error.code, .userAuthenticationRequired) }
            XCTAssertEqual(next_probe_listener_generation(), previous)
        }
    }

    func testRefusedLocalReadsAndWritesRequestRecoveryWithoutReplayingRequests() async throws {
        // Exercise the exact error observed on the iPad through URLSession.
        // A kernel-held socket is not a deterministic refusal on Apple OSes.
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [RefusedLocalRequest.self]
        let client = NextHTTP(configuration: configuration)
        let base = try XCTUnwrap(URL(string: "http://127.0.0.1:12345"))

        for method in ["GET", "PATCH"] {
            try client.configure(info(), for: base)
            RefusedLocalRequest.captured.reset()
            var request = URLRequest(url: base.appendingPathComponent("api/v1/config"))
            request.httpMethod = method
            if method == "PATCH" { request.httpBody = Data("{}".utf8) }
            let previous = next_probe_listener_generation()
            do { _ = try await client.data(for: request); XCTFail("Preserve the actual connection-refused failure") }
            catch let error as URLError { XCTAssertEqual(error.code, .cannotConnectToHost) }
            XCTAssertEqual(next_probe_listener_generation(), previous + 1)
            let sent = RefusedLocalRequest.captured.snapshot()
            XCTAssertEqual(sent.count, 1, "Listener recovery must not replay a read or settings write")
            let outgoing = try XCTUnwrap(sent.first)
            XCTAssertEqual(outgoing.httpMethod, method)
            XCTAssertEqual(outgoing.value(forHTTPHeaderField: "X-neXt-Session"), capability)
        }
    }

}
