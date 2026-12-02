# SPDX-License-Identifier: 0BSD
"""Bounded PCM playback paced by the native audio clock, not packet arrivals."""
import time


class PCMPlaybackBuffer:
    BYTES_PER_MS = 96  # 48 kHz, mono, signed 16-bit PCM
    CHUNK = 20 * BYTES_PER_MS
    DEFAULT_CAPACITY = 500 * BYTES_PER_MS
    MAX_CAPACITY = 800 * BYTES_PER_MS

    def __init__(self, *, minimum_start_ms=120, native_prefetch=False, clock=time.monotonic):
        self.minimum_start_bytes = minimum_start_ms * self.BYTES_PER_MS
        self.clock = clock
        # iOS leases three 20 ms native buffers. Asking for the next chunk
        # before those buffers finish must not reset the jitter reserve.
        self.prefetch_seconds = .060 if native_prefetch else 0.0
        self.pcm = bytearray()
        self.underruns = 0
        self.dropped_bytes = 0
        self.profile_reprimes = 0
        self.clear()

    def clear(self, *, reset_counters=True):
        # Preserve the bytearray object for the runtime's read-only queue view.
        self.pcm.clear()
        self.playing = False
        self.frame_ms = 0
        self.start_delay_ms = 0
        self.capacity_bytes = self.DEFAULT_CAPACITY
        self.ready_at = None
        self.played_through = None
        if reset_counters:
            self.underruns = 0
            self.dropped_bytes = 0
            self.profile_reprimes = 0

    @classmethod
    def _large_frame_ms(cls, length):
        # Resampling the standard 200/320/400 ms profiles can shorten a frame
        # by a few samples. Short PCM keeps the existing immediate start. An
        # arbitrary oversized batch must not enlarge the receive buffer.
        return next((ms for ms in (200, 320, 400)
                     if abs(length - ms * cls.BYTES_PER_MS) <= cls.BYTES_PER_MS), 0)

    def append(self, pcm):
        if not isinstance(pcm, (bytes, bytearray)) or not pcm or len(pcm) % 2:
            return False
        frame_ms = self._large_frame_ms(len(pcm))
        if frame_ms != self.frame_ms:
            if frame_ms > self.frame_ms and self.playing:
                # A short-frame stream has no reserve for a newly selected
                # long-frame profile. Prime once at that transition, rather
                # than waiting for its first audible underrun to recover.
                self.playing = False
                self.profile_reprimes += 1
            self.frame_ms = frame_ms
            self.start_delay_ms = frame_ms * 3 // 5
            self.capacity_bytes = min(self.MAX_CAPACITY,
                                      max(self.DEFAULT_CAPACITY, frame_ms * 2 * self.BYTES_PER_MS))
            if not self.playing:
                self.ready_at = None
        if not self.playing and self.ready_at is None:
            self.ready_at = self.clock() + self.start_delay_ms / 1000
        # Retain only a bounded tail even if a decoder hands us an oversized
        # batch. Count every discarded byte, including before the append.
        self.dropped_bytes += max(0, len(pcm) - self.capacity_bytes)
        self.pcm.extend(pcm[-self.capacity_bytes:])
        excess = len(self.pcm) - self.capacity_bytes
        if excess > 0:
            del self.pcm[:excess]
            self.dropped_bytes += excess
        return True

    def pull(self):
        if not self.playing:
            if len(self.pcm) < self.minimum_start_bytes:
                return b""
            if self.ready_at is not None and self.clock() < self.ready_at:
                return b""
            self.playing = True
        if len(self.pcm) < self.CHUNK:
            if self.played_through is not None and self.clock() < self.played_through:
                return b""
            self.playing = False
            self.ready_at = None
            self.underruns += 1
            return b""
        result = bytes(self.pcm[:self.CHUNK])
        del self.pcm[:self.CHUNK]
        if self.prefetch_seconds:
            now = self.clock()
            self.played_through = min(now + self.prefetch_seconds,
                                      max(now, self.played_through or now) + .020)
        return result
