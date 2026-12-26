import pytest

from skyglide.align_demo import align_visual_intervals


MANIFEST = {
    "version": 1,
    "scope": "approved_window",
    "fps": 8,
    "frames": [
        {"frame_index": 0, "captured_elapsed_ms": 0},
        {"frame_index": 1, "captured_elapsed_ms": 190},
        {"frame_index": 2, "captured_elapsed_ms": 325},
    ],
}


def test_alignment_uses_elapsed_time_from_actual_capture():
    sidecar = align_visual_intervals(MANIFEST, [
        {"before_frame": 1, "after_frame": 2, "observation": "Dialog becomes visible"}
    ])
    assert sidecar["visual_intervals"][0]["elapsed_ms"] == [190, 325]
    assert sidecar["native_input_events_recorded"] is False


@pytest.mark.parametrize("before, after", [(1, 3), (1, 1), (True, 2), (-1, 2)])
def test_alignment_rejects_invalid_frame_brackets(before, after):
    with pytest.raises(ValueError, match="invalid_frame_bracket"):
        align_visual_intervals(MANIFEST, [
            {"before_frame": before, "after_frame": after, "observation": "Dialog"}
        ])
