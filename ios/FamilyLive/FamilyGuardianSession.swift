import Foundation

/// The native guardian gate must expire even if no protected request is made.
@MainActor
final class FamilyGuardianSession {
    typealias Instant = ContinuousClock.Instant
    static let lifetime: Duration = .seconds(900)
    private let now: () -> Instant
    private let sleep: (Instant) async throws -> Void
    private let onExpiry: () -> Void
    private var generation = 0
    private var expiryTask: Task<Void, Never>?
    private(set) var deadline: Instant?

    init(now: @escaping () -> Instant = { ContinuousClock.now },
         sleep: @escaping (Instant) async throws -> Void = { try await ContinuousClock().sleep(until: $0) },
         onExpiry: @escaping () -> Void) {
        self.now = now; self.sleep = sleep; self.onExpiry = onExpiry
    }

    var isValid: Bool { deadline.map { now() < $0 } ?? false }

    func begin(startedAt: Instant) {
        invalidate()
        let deadline = startedAt.advanced(by: Self.lifetime)
        self.deadline = deadline
        guard isValid else { expireIfNeeded(); return }
        let current = generation
        let wait = sleep
        expiryTask = Task { [weak self] in
            do { try await wait(deadline) }
            catch { return }
            guard let self, self.generation == current else { return }
            self.expireIfNeeded()
        }
    }

    func invalidate() {
        generation += 1
        expiryTask?.cancel(); expiryTask = nil
        deadline = nil
    }

    func expireIfNeeded() {
        guard deadline != nil, !isValid else { return }
        invalidate()
        onExpiry()
    }
}
