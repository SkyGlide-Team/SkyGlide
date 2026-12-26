"""Evaluate a local Deixis point prediction on an approved image without clicking."""

import argparse
from base64 import b64encode
from http.client import HTTPConnection
from io import BytesIO
import json
from pathlib import Path
from time import monotonic

from PIL import Image
from localdive.grounding.deixis import build_deixis_prompt


def decode_point(reply: str, width: int, height: int) -> tuple[int, int] | None:
    answer = json.loads(reply)
    if isinstance(answer, dict) and set(answer) == {"not_found"} and answer["not_found"] is True:
        return None
    if not isinstance(answer, dict) or set(answer) != {"x", "y"}:
        raise ValueError("invalid_deixis_reply")
    if any(type(answer[axis]) is not int or not 0 <= answer[axis] <= 1000 for axis in ("x", "y")):
        raise ValueError("deixis_point_out_of_bounds")
    return round(answer["x"] * (width - 1) / 1000), round(answer["y"] * (height - 1) / 1000)


def probe_image(image: Image.Image, target: str, *, port: int, model: str) -> dict:
    """Send one local image to the llama.cpp chat endpoint for measurement."""
    encoded = BytesIO()
    image.convert("RGB").save(encoded, format="PNG")
    url = "data:image/png;base64," + b64encode(encoded.getvalue()).decode("ascii")
    prompt = build_deixis_prompt(target) + (
        '\nIf more than one visible element matches the target, return {"not_found":true}.'
    )
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": url}},
            {"type": "text", "text": prompt},
        ]}],
        "temperature": 0,
        "max_tokens": 96,
    }
    connection = HTTPConnection("127.0.0.1", port, timeout=180)
    started = monotonic()
    try:
        connection.request("POST", "/v1/chat/completions", body=json.dumps(payload).encode("utf-8"),
                           headers={"Content-Type": "application/json"})
        with connection.getresponse() as response:
            if response.status != 200:
                raise RuntimeError(f"local_deixis_http_{response.status}")
            reply = json.load(response)["choices"][0]["message"]["content"]
    finally:
        connection.close()
    latency = round((monotonic() - started) * 1000)
    try:
        point = decode_point(reply, image.width, image.height)
    except (ValueError, TypeError):
        return {"status": "invalid_reply", "latency_ms": latency}
    return {
        "status": "abstained" if point is None else "candidate",
        "image_point": point,
        "latency_ms": latency,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--port", type=int, default=8092)
    parser.add_argument("--model", default="deixis-local")
    args = parser.parse_args()
    with Image.open(args.image) as image:
        print(json.dumps(probe_image(image, args.target, port=args.port, model=args.model)))


if __name__ == "__main__":
    main()
