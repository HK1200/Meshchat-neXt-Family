"""Native-clock playback: frame jitter, bounded memory and stale-session cleanup."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app/src/main/python"))
from family_pcm import PCMPlaybackBuffer


@pytest.mark.parametrize("milliseconds,shortening", [(200, 0), (200, 10), (320, 0), (320, 10), (400, 0), (400, 10)])
def test_large_standard_frames_prime_for_jitter_without_adding_pcm(milliseconds, shortening):
    now = [0.0]
    queue = PCMPlaybackBuffer(minimum_start_ms=60, clock=lambda: now[0])
    pcm = b"\x12\x34" * ((milliseconds * 96 - shortening) // 2)
    assert queue.append(pcm)
    assert queue.pull() == b""
    now[0] = milliseconds * .0006 - .000001
    assert queue.pull() == b""
    now[0] += .000002
    assert queue.pull() == pcm[:1920]
    assert bytes(queue.pcm) == pcm[1920:]
    assert queue.dropped_bytes == queue.underruns == 0
    assert queue.capacity_bytes <= 76_800


def test_short_frames_keep_the_existing_low_latency_start_and_fifo_order():
    queue = PCMPlaybackBuffer(minimum_start_ms=60)
    chunks = [bytes([number, 0]) * 960 for number in range(1, 4)]
    assert queue.append(b"".join(chunks))
    assert [queue.pull() for _ in range(3)] == chunks
    assert queue.start_delay_ms == 0
    assert queue.capacity_bytes == 48_000


def test_an_oversized_or_invalid_batch_cannot_expand_the_audio_buffer():
    queue = PCMPlaybackBuffer(minimum_start_ms=60)
    for value in [None, "not PCM", b"odd", b""]:
        assert queue.append(value) is False
    assert not queue.pcm and queue.dropped_bytes == 0
    large = b"\x01\x00" * (1024 * 1024)
    assert queue.append(large)
    assert len(queue.pcm) == 48_000 and queue.start_delay_ms == 0
    assert queue.dropped_bytes == len(large) - 48_000
    assert queue.pull() == large[:1920]


def test_a_true_gap_reprimes_from_the_next_arrival_and_never_fabricates_audio():
    now = [0.0]
    queue = PCMPlaybackBuffer(minimum_start_ms=60, clock=lambda: now[0])
    pcm = b"\x23\x45" * 19_200
    queue.append(pcm)
    now[0] = .24
    assert b"".join(queue.pull() for _ in range(20)) == pcm
    assert queue.pull() == b"" and queue.underruns == 1
    for _ in range(10):
        now[0] += 1
        assert queue.pull() == b""
    assert queue.underruns == 1
    queue.append(pcm)
    assert queue.pull() == b""
    now[0] += .239
    assert queue.pull() == b""
    now[0] += .002
    assert queue.pull() == pcm[:1920]


def test_returning_to_short_frames_does_not_leave_an_old_start_deadline():
    now = [0.0]
    queue = PCMPlaybackBuffer(minimum_start_ms=60, clock=lambda: now[0])
    old = b"\x01\x00" * 19_200
    new = b"\x02\x00" * 2_880
    queue.append(old)
    now[0] = .1
    queue.append(new)
    assert queue.start_delay_ms == 0
    assert queue.pull() == old[:1920]
    assert bytes(queue.pcm) == old[1920:] + new
    assert queue.dropped_bytes == 0


def test_clear_rejects_old_audio_and_deadlines_while_optionally_retaining_health_counters():
    now = [0.0]
    queue = PCMPlaybackBuffer(minimum_start_ms=60, clock=lambda: now[0])
    view = queue.pcm
    queue.append(b"\x01\x00" * 96_000)
    dropped = queue.dropped_bytes
    queue.clear(reset_counters=False)
    assert queue.pcm is view and not view
    assert queue.pull() == b"" and queue.dropped_bytes == dropped
    queue.append(b"\x02\x00" * 2_880)
    assert queue.pull() == b"\x02\x00" * 960
    queue.clear()
    assert queue.dropped_bytes == queue.underruns == 0
    assert queue.ready_at is None and not queue.playing


def test_switching_a_playing_stream_to_larger_frames_applies_its_jitter_reserve():
    now = [0.0]
    queue = PCMPlaybackBuffer(minimum_start_ms=60, clock=lambda: now[0])
    short = b"\x11\x22" * 2_880
    large = b"\x33\x44" * 19_200
    queue.append(short)
    assert queue.pull() == short[:1920]
    assert queue.playing
    now[0] = .02
    queue.append(large)
    assert queue.pull() == b"", "An already-playing stream must apply the newly needed reserve"
    now[0] = .259
    assert queue.pull() == b""
    now[0] = .261
    assert queue.pull() == short[1920:3840]
    assert bytes(queue.pcm) == short[3840:] + large
    assert queue.profile_reprimes == 1
    assert queue.dropped_bytes == queue.underruns == 0
