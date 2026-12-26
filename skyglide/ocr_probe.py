"""Read visible labels using the local Windows OCR engine."""

import argparse
from base64 import b64encode
import json
from pathlib import Path
import os
import subprocess
from time import monotonic


def _normalize(text):
    return " ".join(text.casefold().split())


def match_label(lines, label):
    """Match entire OCR lines and abstain without a unique visible match."""
    goal = _normalize(label)
    if not goal:
        raise ValueError("empty_ocr_label")
    matches = [
        line["words"] for line in lines
        if _normalize(" ".join(word["text"] for word in line["words"])) == goal
    ]
    if len(matches) != 1:
        return {"status": "ambiguous" if matches else "not_found",
                "matches": len(matches), "image_point": None}
    words = matches[0]
    left = min(word["x"] for word in words)
    top = min(word["y"] for word in words)
    right = max(word["x"] + word["w"] for word in words)
    bottom = max(word["y"] + word["h"] for word in words)
    return {"status": "candidate", "matches": 1,
            "image_point": [round((left + right) / 2), round((top + bottom) / 2)]}


def probe_label(image: Path, label: str):
    script = Path(__file__).with_name("ocr_win.ps1").read_text(encoding="utf-8-sig")
    encoded = b64encode(script.encode("utf-16-le")).decode("ascii")
    shell = Path(os.environ["WINDIR"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    started = monotonic()
    result = subprocess.run(
        [str(shell), "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        env={**os.environ, "SKYGLIDE_OCR_IMAGE": str(image.resolve(strict=True))},
        capture_output=True, timeout=30, check=True, encoding="utf-8",
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    answer = match_label(json.loads(result.stdout), label)
    answer["latency_ms"] = round((monotonic() - started) * 1000)
    return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--label", required=True)
    args = parser.parse_args()
    print(json.dumps(probe_label(args.image, args.label)))


if __name__ == "__main__":
    main()
