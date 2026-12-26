"""Local live frames from one approved native window."""

from contextlib import contextmanager, ExitStack
from dataclasses import dataclass
from sys import platform
from threading import Event, Lock, Thread
from time import monotonic_ns
from typing import Callable

from .recording import _windows_capture_pid, _windows_frame_source


@dataclass(frozen=True)
class WindowFrame:
    window_id: int
    sequence: int
    captured_at_ns: int
    width: int
    height: int
    rgb: bytes


def _open_source(window_id, *, consent, stop, fps):
    if platform == "win32":
        return _live_windows_source(window_id, _windows_capture_pid(window_id), consent=consent, stop=stop)
    if platform == "darwin":
        from .mac_recording import mac_frame_source

        return mac_frame_source(window_id, consent=consent, stop=stop, fps=fps)
    raise OSError("unsupported_desktop_platform")


@contextmanager
def _live_windows_source(window_id, pid, *, consent, stop):
    """A static window can stop producing Graphics Capture callbacks entirely."""
    def open_capture():
        if stop.is_set() or not consent():
            raise PermissionError("stream_consent_revoked")
        return _windows_frame_source(window_id, consent=consent, stop=stop, expected_pid=pid)

    with ExitStack() as active:
        current = active.enter_context(open_capture())

        def read():
            nonlocal current
            image, stamp = current()
            if monotonic_ns() - stamp < 250_000_000:
                return image, stamp
            # Re-subscribe to the same approved HWND. Only a real native
            # callback can advance the timestamp, even for identical pixels.
            with ExitStack() as pending:
                fresh = pending.enter_context(open_capture())
                image, stamp = fresh()
                active.close()
                active.enter_context(pending.pop_all())
                current = fresh
                return image, stamp

        yield read


class WindowStream:
    """One-slot live stream. Consumers pull frames by sequence at their own pace.

    Use as a context manager. Consent must be a thread-safe, nonblocking check.
    Call revoke() to permanently close the local grant and discard the buffer.
    """

    def __init__(self, window_id: int, *, consent: Callable[[], bool], fps: int = 8):
        if type(window_id) is not int or window_id <= 0:
            raise ValueError("invalid_window_id")
        if type(fps) is not int or not 1 <= fps <= 30:
            raise ValueError("invalid_stream_fps")
        self._window_id = window_id
        self._consent = consent
        self._fps = fps
        self._stop = Event()
        self._ready = Event()
        self._lock = Lock()
        self._frame = None
        self._failure = None
        self._worker = Thread(target=self._capture, name="skyglide-window-stream", daemon=True)

    def __enter__(self):
        if self._stop.is_set() or not self._consent():
            raise PermissionError("stream_consent_required")
        self._worker.start()
        if not self._ready.wait(20):
            self.close()
            raise TimeoutError("window_stream_start_timeout")
        if self._failure is not None:
            self.close()
            raise self._failure
        if self._stop.is_set() or not self._consent():
            self.close()
            raise PermissionError("stream_consent_revoked")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def revoke(self):
        """Stop publishing immediately. The capture worker then closes its source."""
        with self._lock:
            self._stop.set()
            self._frame = None

    def close(self):
        self.revoke()
        if self._worker.ident is not None:
            self._worker.join(timeout=10)
            if self._worker.is_alive():
                raise TimeoutError("window_stream_stop_timeout")

    def latest(self, *, after_sequence: int = 0, max_age_ms: int = 1000) -> WindowFrame | None:
        """Return one fresh frame, or None if no newer permitted frame is available."""
        if type(after_sequence) is not int or after_sequence < 0:
            raise ValueError("invalid_frame_sequence")
        if type(max_age_ms) is not int or max_age_ms <= 0:
            raise ValueError("invalid_frame_max_age")
        if not self._consent():
            self.revoke()
        with self._lock:
            if self._failure is not None:
                raise self._failure
            frame = self._frame
            if frame is None or self._stop.is_set() or not self._consent():
                return None
            if frame.sequence <= after_sequence or monotonic_ns() - frame.captured_at_ns > max_age_ms * 1_000_000:
                return None
            return frame

    def _capture(self):
        sequence = 0
        last_capture = -1
        try:
            with _open_source(self._window_id, consent=self._consent, stop=self._stop,
                              fps=self._fps) as read:
                while not self._stop.is_set() and self._consent():
                    image, captured_at = read()
                    if captured_at > last_capture:
                        sequence += 1
                        last_capture = captured_at
                        frame = WindowFrame(self._window_id, sequence, captured_at,
                                            image.width, image.height, image.tobytes())
                        with self._lock:
                            if self._stop.is_set() or not self._consent():
                                break
                            self._frame = frame
                        self._ready.set()
                    self._stop.wait(1 / self._fps)
        except Exception as error:
            with self._lock:
                if not self._stop.is_set() and self._consent():
                    self._failure = error
        finally:
            self.revoke()
            self._ready.set()
