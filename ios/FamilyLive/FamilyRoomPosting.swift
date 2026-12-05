import Foundation

enum FamilyRoomPostFailure: LocalizedError, Sendable {
    case reconnecting(String)

    var errorDescription: String? {
        switch self {
        case let .reconnecting(message): return message
        }
    }
}

enum FamilyRoomPosting {
    static func expectedRoom(_ room: FamilyRoom) -> [String: String] {
        ["service": room.service ?? "reticulum", "key": room.key, "channel": room.channel]
    }

    @MainActor
    static func post(
        request: () async throws -> FamilyReply,
        now: () -> TimeInterval = { ProcessInfo.processInfo.systemUptime },
        pause: () async throws -> Void = { try await Task.sleep(nanoseconds: 500_000_000) }
    ) async throws -> FamilyReply {
        let deadline = now() + 30
        var previous: FamilyRoomPostFailure?
        while true {
            try Task.checkCancellation()
            if let previous, now() >= deadline { throw previous }
            do {
                return try await request()
            } catch let failure as FamilyRoomPostFailure {
                previous = failure
                if now() >= deadline { throw failure }
                try await pause()
            }
        }
    }
}
