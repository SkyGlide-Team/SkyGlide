"""Local, silent, window-scoped demonstration recording for Track B."""

from contextlib import contextmanager
from dataclasses import dataclass
import json
from pathlib import Path
import re
from sys import platform
from tempfile import TemporaryDirectory
from threading import Event, Lock
from time import monotonic, monotonic_ns
from typing import Callable
from uuid import uuid4

@dataclass(frozen=True)
class RecordedDemo:
    video: Path
    manifest: Path
    frame_count: int


def record_window(hwnd: int, output_root: Path, *, consent: Callable[[], bool],
                  stop: Event, fps: int = 8, max_seconds: float = 60,
                  session_id: str | None = None) -> RecordedDemo:
    """Record an approved native window ID. Run on a worker and stop via Event."""
    if type(hwnd) is not int or hwnd <= 0:
        raise ValueError("invalid_window_id")
    _check_limits(fps, max_seconds)
    if session_id is not None and (
        not isinstance(session_id, str) or re.fullmatch(r"session_[0-9a-f]{3,32}", session_id) is None
    ):
        raise ValueError("invalid_recording_session_id")
    if not consent():
        raise PermissionError("recording_consent_required")
    if stop.is_set():
        raise PermissionError("recording_not_started")
    if platform == "darwin":
        from .mac_recording import record_mac_window

        return record_mac_window(hwnd, output_root, consent=consent, stop=stop, fps=fps,
                                 max_seconds=max_seconds, session_id=session_id)
    if platform != "win32":
        raise OSError("unsupported_desktop_platform")
    with _windows_frame_source(hwnd, consent=consent, stop=stop) as latest_frame:
        return _record(lambda: latest_frame()[0], output_root, consent=consent, stop=stop,
                       fps=fps, max_seconds=max_seconds, session_id=session_id)


def _windows_capture_pid(hwnd):
    """Apply LocalDive's foreground checks to just the approved handle on each read."""
    from localdive.perception import win32

    api = win32._user32
    if api.GetForegroundWindow() != hwnd or not win32.Win32Windows._listed(hwnd, 0, True):
        raise PermissionError("approved_window_unavailable")
    _, _, width, height = win32._box(hwnd)
    content = hwnd
    if win32._class_name(hwnd) == win32._APP_FRAME:
        content = api.FindWindowExW(hwnd, None, win32._APP_CONTENT, None) or hwnd
    pid = win32._pid(content)
    if not pid or min(width, height) <= 0 or (not win32._self_elevated() and win32._runs_elevated(pid)):
        raise PermissionError("approved_window_unavailable")
    return pid


@contextmanager
def _windows_frame_source(hwnd, *, consent, stop, expected_pid=None):
    """Yield a reader for the latest native image and its monotonic timestamp."""
    from PIL import Image
    from windows_capture import WindowsCapture

    pid = _windows_capture_pid(hwnd)
    if expected_pid is not None and pid != expected_pid:
        raise PermissionError("approved_window_changed")
    stream = WindowsCapture(window_hwnd=hwnd, secondary_window=False, cursor_capture=True)
    closed, first_frame = Event(), Event()
    frame_lock = Lock()
    latest = None

    @stream.event
    def on_frame_arrived(frame, control):
        nonlocal latest
        captured_at_ns = monotonic_ns()
        if stop.is_set() or not consent():
            control.stop()
            first_frame.set()
            return
        pixels = frame.frame_buffer[:, :, 2::-1].copy()
        with frame_lock:
            latest = (Image.fromarray(pixels, "RGB"), captured_at_ns)
        first_frame.set()

    @stream.event
    def on_closed():
        closed.set()
        first_frame.set()

    def capture():
        if closed.is_set() or _windows_capture_pid(hwnd) != pid:
            raise PermissionError("approved_window_changed")
        with frame_lock:
            if latest is None:
                raise RuntimeError("window_frame_unavailable")
            return latest

    session = stream.start_free_threaded()
    try:
        if not first_frame.wait(3):
            raise RuntimeError("window_frame_timeout")
        yield capture
    finally:
        if not session.is_finished():
            session.stop()
        session.wait()


def _check_limits(fps, max_seconds):
    if type(fps) is not int or not 1 <= fps <= 30 or not 0 < max_seconds <= 300:
        raise ValueError("invalid_recording_limits")


def _record(capture, output_root, *, consent, stop, fps, max_seconds, session_id=None):
    from imageio_ffmpeg import write_frames

    _check_limits(fps, max_seconds)
    if not consent() or stop.is_set():
        raise PermissionError("recording_not_started")
    output_root = Path(output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    destination = output_root / f"demo_{uuid4().hex}"
    identity = {
        "version": 1,
        "session_id": session_id if session_id is not None else f"session_{uuid4().hex}",
        "session_id_source": "host" if session_id is not None else "recorder",
        "demonstration_id": destination.name,
        "frame_manifest": "frames.json",
    }
    timestamps = []
    started = monotonic()
    with TemporaryDirectory(prefix=".capture-", dir=output_root) as staging_root:
        staging = Path(staging_root) / "result"
        staging.mkdir()
        video = staging / "video.mp4"
        writer = None
        size = None
        try:
            while not stop.is_set() and monotonic() - started < max_seconds:
                if not consent():
                    raise PermissionError("recording_consent_revoked")
                sampled_at = monotonic()
                frame = capture().convert("RGB")
                elapsed = monotonic() - started
                if stop.is_set():
                    break
                if elapsed >= max_seconds:
                    break
                width, height = frame.size
                frame = frame.crop((0, 0, width - width % 2, height - height % 2))
                if min(frame.size) < 2 or not frame.getbbox():
                    raise RuntimeError("window_frame_unavailable")
                if writer is None:
                    size = frame.size
                    writer = write_frames(str(video), size, fps=fps, codec="libx264",
                                          macro_block_size=1, ffmpeg_log_level="error")
                    writer.send(None)
                if frame.size != size:
                    raise RuntimeError("window_resized_during_recording")
                writer.send(frame.tobytes())
                timestamps.append({"frame_index": len(timestamps),
                                   "captured_elapsed_ms": round(elapsed * 1000, 3)})
                stop.wait(max(0, sampled_at + 1 / fps - monotonic()))
        finally:
            if writer is not None:
                writer.close()
        if not consent():
            raise PermissionError("recording_consent_revoked")
        if not timestamps or not video.is_file() or not video.stat().st_size:
            raise RuntimeError("no_video_recorded")
        (staging / "frames.json").write_text(json.dumps({
            "version": 1, "scope": "approved_window", "video": video.name,
            "fps": fps, "width": size[0], "height": size[1], "frames": timestamps,
        }, indent=2), encoding="utf-8")
        (staging / "recording_identity.json").write_text(
            json.dumps(identity, indent=2) + "\n", encoding="utf-8",
        )
        if not consent():
            raise PermissionError("recording_consent_revoked")
        staging.rename(destination)
    return RecordedDemo(destination / "video.mp4", destination / "frames.json", len(timestamps))
