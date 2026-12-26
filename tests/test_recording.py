import json
import re
from threading import Event

from PIL import Image
import pytest

from skyglide.recording import _record, record_window


def test_local_video_and_manifest(tmp_path):
    ffmpeg = pytest.importorskip("imageio_ffmpeg")
    frame = Image.new("RGB", (96, 64), "blue")
    result = _record(lambda: frame, tmp_path, consent=lambda: True, stop=Event(),
                     fps=12, max_seconds=0.4)
    count, _ = ffmpeg.count_frames_and_secs(str(result.video))
    metadata = json.loads(result.manifest.read_text(encoding="utf-8"))
    assert count == result.frame_count == len(metadata["frames"])
    assert [row["frame_index"] for row in metadata["frames"]] == list(range(count))
    elapsed = [row["captured_elapsed_ms"] for row in metadata["frames"]]
    assert elapsed == sorted(elapsed)
    assert metadata["scope"] == "approved_window"
    identity = json.loads((result.video.parent / "recording_identity.json").read_text(encoding="utf-8"))
    assert identity["demonstration_id"] == result.video.parent.name
    assert re.fullmatch(r"session_[0-9a-f]{32}", identity["session_id"])
    assert identity["session_id_source"] == "recorder"
    assert identity["frame_manifest"] == result.manifest.name


def test_capture_preserves_an_explicit_host_session(tmp_path):
    pytest.importorskip("imageio_ffmpeg")
    result = _record(lambda: Image.new("RGB", (32, 32), "blue"), tmp_path,
                     consent=lambda: True, stop=Event(), fps=12, max_seconds=.2,
                     session_id="session_abc")
    identity = json.loads((result.video.parent / "recording_identity.json").read_text(encoding="utf-8"))
    assert identity["session_id"] == "session_abc"
    assert identity["session_id_source"] == "host"


def test_invalid_host_session_is_rejected_before_capture(tmp_path):
    with pytest.raises(ValueError, match="invalid_recording_session_id"):
        record_window(17, tmp_path, consent=lambda: pytest.fail("Must validate before capture"),
                      stop=Event(), session_id="invalid")


def test_revoked_consent_discards_unpublished_video(tmp_path):
    pytest.importorskip("imageio_ffmpeg")
    permitted = True

    def capture():
        nonlocal permitted
        permitted = False
        return Image.new("RGB", (96, 64), "blue")

    with pytest.raises(PermissionError, match="recording_consent_revoked"):
        _record(capture, tmp_path, consent=lambda: permitted, stop=Event(),
                fps=12, max_seconds=0.4)
    assert list(tmp_path.iterdir()) == []
