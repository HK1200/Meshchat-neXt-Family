import Foundation

/// Only this app's verified loopback process receives the private session header.
final class NextHTTP {
    static let shared = NextHTTP()
    private struct Info: Decodable {
        let generation: UInt
        let version: Int
        let pid: Int32
        let origin: String
        let instance: String
        let capability: String
    }
    private final class Access: @unchecked Sendable {
        private let lock = NSLock()
        private var value: (origin: URL, capability: String, generation: UInt)?
        func clear() { lock.lock(); value = nil; lock.unlock() }
        func configure(origin: URL, capability: String, generation: UInt) {
            lock.lock(); value = (origin, capability, generation); lock.unlock()
        }
        func currentOrigin() -> URL? {
            lock.lock(); defer { lock.unlock() }
            guard let value, value.generation == next_probe_listener_generation() else { return nil }
            return value.origin
        }
        func authorize(_ request: URLRequest) throws -> URLRequest {
            lock.lock(); let current = value; lock.unlock()
            guard let current, current.generation == next_probe_listener_generation(),
                  let url = request.url,
                  url.scheme == "http", url.host == "127.0.0.1",
                  url.user == nil, url.password == nil, url.port == current.origin.port else {
                throw URLError(.userAuthenticationRequired)
            }
            var result = request
            result.setValue(current.capability, forHTTPHeaderField: "X-neXt-Session")
            result.httpShouldHandleCookies = false
            result.cachePolicy = .reloadIgnoringLocalCacheData
            return result
        }
    }
    private final class Redirects: NSObject, URLSessionTaskDelegate, @unchecked Sendable {
        let access: Access
        init(_ access: Access) { self.access = access }
        func urlSession(_ session: URLSession, task: URLSessionTask,
                        willPerformHTTPRedirection response: HTTPURLResponse, newRequest request: URLRequest,
                        completionHandler: @escaping (URLRequest?) -> Void) {
            // Never forward a session header to a different host or local port.
            completionHandler(try? access.authorize(request))
        }
    }
    private let access: Access
    private let session: URLSession
    private let metadataURL: URL?
    convenience init() { self.init(configuration: .ephemeral) }
    init(configuration: URLSessionConfiguration, metadataURL: URL? = nil) {
        self.metadataURL = metadataURL
        let access = Access()
        self.access = access
        configuration.httpShouldSetCookies = false
        configuration.httpCookieStorage = nil
        configuration.urlCache = nil
        configuration.timeoutIntervalForRequest = 20
        configuration.timeoutIntervalForResource = 30
        session = URLSession(configuration: configuration, delegate: Redirects(access), delegateQueue: nil)
    }
    deinit { session.invalidateAndCancel() }

    func configure(_ data: Data, for url: URL) throws {
        access.clear()
        guard data.count <= 16384 else { throw URLError(.userAuthenticationRequired) }
        let info = try JSONDecoder().decode(Info.self, from: data)
        guard info.version == 1, info.pid == ProcessInfo.processInfo.processIdentifier,
              let origin = URL(string: info.origin), origin.scheme == "http", origin.host == "127.0.0.1",
              origin.user == nil, origin.password == nil, origin.path.isEmpty,
              origin.query == nil, origin.fragment == nil, let port = origin.port, (1...65535).contains(port),
              url.scheme == origin.scheme, url.host == origin.host, url.port == port,
              info.capability.utf8.count == 43,
              info.capability.range(of: "^[A-Za-z0-9_-]{43}$", options: .regularExpression) != nil,
              info.instance.utf8.count == 32,
              info.instance.range(of: "^[a-f0-9]{32}$", options: .regularExpression) != nil else {
            throw URLError(.userAuthenticationRequired)
        }
        access.configure(origin: origin, capability: info.capability, generation: info.generation)
    }
    // Reload only independently published app-private metadata. Never follow
    // a recovery URL supplied by a network response, or replay a failed write.
    func currentURL(from previous: URL) throws -> URL {
        guard previous.scheme == "http", previous.host == "127.0.0.1",
              previous.user == nil, previous.password == nil, previous.port != nil,
              var components = URLComponents(url: previous, resolvingAgainstBaseURL: true)
        else { throw URLError(.badURL) }
        if let current = access.currentOrigin() {
            components.port = current.port
        } else {
            let file = try metadataURL ?? FileManager.default.url(for: .applicationSupportDirectory,
                in: .userDomainMask, appropriateFor: nil, create: false)
                .appendingPathComponent("next-runtime-info.json")
            let data = try Data(contentsOf: file)
            guard data.count <= 16384 else { throw URLError(.userAuthenticationRequired) }
            let info = try JSONDecoder().decode(Info.self, from: data)
            guard info.generation == next_probe_listener_generation(),
                  let port = URL(string: info.origin)?.port, (1...65535).contains(port)
            else { throw URLError(.resourceUnavailable) }
            components.port = port
            guard let next = components.url else { throw URLError(.badURL) }
            try configure(data, for: next)
        }
        guard let url = components.url else { throw URLError(.badURL) }
        _ = try authorized(URLRequest(url: url))
        return url
    }
    func recoveredURL(from previous: URL) throws -> URL? {
        let current = try currentURL(from: previous)
        return current.port == previous.port ? nil : current
    }
    func authorized(_ request: URLRequest) throws -> URLRequest { try access.authorize(request) }
    func webRequest(for url: URL) throws -> URLRequest {
        var request = try access.authorize(URLRequest(url: url))
        // WKWebView must accept the authenticated root response's HttpOnly
        // cookie before its own fetches and WebSocket can use the session.
        request.httpShouldHandleCookies = true
        return request
    }
    func data(from url: URL) async throws -> (Data, URLResponse) { try await data(for: URLRequest(url: url)) }
    func data(for request: URLRequest) async throws -> (Data, URLResponse) {
        let authorized = try access.authorize(request)
        do { return try await session.data(for: authorized) }
        catch {
            let failure = error as NSError
            if failure.domain == NSURLErrorDomain && failure.code == URLError.cannotConnectToHost.rawValue {
                // A Bluetooth wake can run after iOS reclaimed the suspended
                // local listener. Recover it without bringing the app forward.
                // Keep this request's error: never replay a settings write.
                next_probe_request_listener_recovery()
            }
            throw error
        }
    }
}
