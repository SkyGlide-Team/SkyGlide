from contextlib import contextmanager
from threading import Event
from time import monotonic, monotonic_ns, sleep

from PIL import Image
import pytest

from skyglide import stream


def next_frame(live, after):
    deadline = monotonic() + 2
    while monotonic() < deadline:
        frame = live.latest(after_sequence=after)
        if frame is not None:
            return frame
        sleep(.01)
    pytest.fail("Timed out waiting for a new live frame")


def test_latest_frame_skips_backlog_and_revocation_clears_capture(monkeypatch):
    released = Event()
    grant = Event()
    grant.set()

    @contextmanager
    def source(window_id, **kwargs):
        assert window_id == 17
        try:
            yield lambda: (Image.new("RGB", (2, 2), "blue"), monotonic_ns())
        finally:
            released.set()

    monkeypatch.setattr(stream, "_open_source", source)
    with stream.WindowStream(17, consent=grant.is_set, fps=30) as live:
        first = next_frame(live, 0)
        sleep(.25)
        latest = next_frame(live, first.sequence)
        assert latest.sequence >= first.sequence + 2
        assert latest.captured_at_ns > first.captured_at_ns
        assert len(latest.rgb) == latest.width * latest.height * 3
        grant.clear()
        assert released.wait(2)
        assert live.latest() is None
        grant.set()
        assert live.latest() is None


def test_duplicate_native_timestamp_never_refreshes_stale_frame(monkeypatch):
    stamp = monotonic_ns()

    @contextmanager
    def source(window_id, **kwargs):
        yield lambda: (Image.new("RGB", (2, 2), "blue"), stamp)

    monkeypatch.setattr(stream, "_open_source", source)
    with stream.WindowStream(17, consent=lambda: True) as live:
        frame = next_frame(live, 0)
        assert frame.captured_at_ns == stamp
        assert live.latest(after_sequence=frame.sequence) is None
        sleep(.02)
        assert live.latest(max_age_ms=1) is None


def test_stream_rejects_missing_consent_without_opening_source(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Opened a capture source without consent")

    monkeypatch.setattr(stream, "_open_source", unexpected)
    with pytest.raises(PermissionError, match="stream_consent_required"):
        with stream.WindowStream(17, consent=lambda: False):
            pass


def test_static_windows_source_requires_a_new_native_callback(monkeypatch):
    opened, closed = [], []
    stop = Event()
    now = 0
    pixels = Image.new("RGB", (2, 2), "blue")

    @contextmanager
    def source(hwnd, *, expected_pid, **kwargs):
        assert (hwnd, expected_pid) == (17, 55)
        stamp = now
        opened.append(stamp)
        try:
            yield lambda: (pixels, stamp)
        finally:
            closed.append(stamp)

    monkeypatch.setattr(stream, "_windows_frame_source", source)
    monkeypatch.setattr(stream, "monotonic_ns", lambda: now)
    with stream._live_windows_source(17, 55, consent=lambda: True, stop=stop) as read:
        assert read()[1] == 0
        now = 100_000_000
        assert read()[1] == 0 and opened == [0]
        now = 400_000_000
        assert read()[1] == now and closed == [0]
        now = 800_000_000
        assert read()[1] == now and closed == [0, 400_000_000]
    assert closed == opened


@pytest.mark.parametrize("reason", ["stop", "revoked", "identity"])
def test_windows_refresh_fails_closed(monkeypatch, reason):
    stop, grant = Event(), Event()
    grant.set()
    opened = []

    @contextmanager
    def source(hwnd, *, expected_pid, **kwargs):
        assert (hwnd, expected_pid) == (17, 55)
        if opened:
            assert reason == "identity"
            raise PermissionError("approved_window_changed")
        opened.append(hwnd)
        try:
            yield lambda: (None, 0)
        finally:
            opened.pop()

    monkeypatch.setattr(stream, "_windows_frame_source", source)
    monkeypatch.setattr(stream, "monotonic_ns", lambda: 1_000_000_000)
    with stream._live_windows_source(17, 55, consent=grant.is_set, stop=stop) as read:
        if reason == "stop":
            stop.set()
        if reason == "revoked":
            grant.clear()
        with pytest.raises(PermissionError):
            read()
    assert not opened
