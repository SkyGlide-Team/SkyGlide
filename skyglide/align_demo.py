"""Align reviewed visual changes to a local Teach Mode frame manifest."""

import argparse
import json
from math import isfinite
from pathlib import Path


def align_visual_intervals(manifest: dict, annotations: list[dict]) -> dict:
    """Map reviewed frame pairs to capture-time brackets without inferring input events."""
    if manifest.get("version") != 1 or manifest.get("scope") != "approved_window":
        raise ValueError("unsupported_frame_manifest")
    elapsed = []
    for index, frame in enumerate(manifest["frames"]):
        ms = frame["captured_elapsed_ms"]
        if (type(frame["frame_index"]) is not int or frame["frame_index"] != index
                or type(ms) not in (int, float) or not isfinite(ms)
                or ms < (elapsed[-1] if elapsed else 0)):
            raise ValueError("invalid_frame_manifest")
        elapsed.append(ms)
    if not elapsed:
        raise ValueError("empty_frame_manifest")

    events = []
    for entry in annotations:
        before, after = entry["before_frame"], entry["after_frame"]
        if (type(before) is not int or type(after) is not int
                or not 0 <= before < after < len(elapsed)):
            raise ValueError("invalid_frame_bracket")
        if events and before < events[-1]["after_frame"]:
            raise ValueError("unordered_frame_brackets")
        observation = entry["observation"]
        if not isinstance(observation, str) or not observation.strip():
            raise ValueError("missing_visual_observation")
        events.append({
            "before_frame": before,
            "after_frame": after,
            "elapsed_ms": [elapsed[before], elapsed[after]],
            "observation": observation,
        })
    return {
        "version": 1,
        "source": "reviewed_video_frames",
        "scope": "approved_window",
        "timebase": "manifest_captured_elapsed_ms",
        "native_input_events_recorded": False,
        "frame_count": len(elapsed),
        "visual_intervals": events,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    annotations = json.loads(args.annotations.read_text(encoding="utf-8-sig"))
    alignment = align_visual_intervals(manifest, annotations)
    with args.output.open("x", encoding="utf-8") as result:
        json.dump(alignment, result, ensure_ascii=False, indent=2)
        result.write("\n")


if __name__ == "__main__":
    main()
