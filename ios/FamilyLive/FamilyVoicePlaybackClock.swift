import Foundation

/// Serial-queue-owned leases for the existing three 20 ms playback buffers.
/// A completed buffer makes room immediately, independent of a delayed timer.
struct FamilyVoicePlaybackClock {
    private var leases: Set<UInt64> = []
    private var nextLease: UInt64 = 0
    private(set) var running = false
    var scheduled: Int { leases.count }
    var available: Int { running ? 3 - leases.count : 0 }

    mutating func start() { running = true }
    mutating func stop() { running = false; leases.removeAll() }

    mutating func schedule() -> UInt64? {
        guard available > 0 else { return nil }
        repeat { nextLease &+= 1 } while leases.contains(nextLease)
        leases.insert(nextLease)
        return nextLease
    }

    mutating func consumed(_ lease: UInt64) -> Bool {
        guard running, leases.remove(lease) != nil else { return false }
        return true
    }
}

/// Snapshot of the current pump only. The timer runs even when the audio
/// hardware has never delivered a tap or consumed a player buffer.
struct FamilyVoiceStartup {
    let captured: Bool
    let tapped: Bool
    let consumed: Int
    let ticks: Int

    func shouldRetry(after elapsed: Duration, builtInRoute: Bool) -> Bool {
        guard !captured else { return false }
        if elapsed >= .seconds(2) { return true }
        // The receive buffer holds at most 800 ms. On a built-in route,
        // recover a completely silent engine before that queue overflows.
        // Give slow route negotiations and partial startups the full grace.
        return builtInRoute && !tapped && consumed == 0 && ticks >= 20
            && elapsed >= .milliseconds(500)
    }
}
