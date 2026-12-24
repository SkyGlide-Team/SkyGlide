import json
from threading import Event

from PIL import Image
import pytest

from skyglide.recording import _record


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
