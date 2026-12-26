"""Build a minimal offline source kit from pinned objects including C HEAD."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from subprocess import check_output
import json
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

C = Path(__file__).resolve().parents[2]
REVIEW = "integration/track_c_review/"


def git(*args):
    return check_output(["git", *args], cwd=C)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    head = git("rev-parse", "HEAD").decode().strip()
    refs = json.loads(git("show", head + ":" + REVIEW + "pins.json"))["refs"]
    inputs = {
        "c": (head, ["intelligence", "tests/track_c", "integration/ac_event_host/*.py",
            "evaluation/track_c/fixtures/intent_catalog.v1.json",
            "evaluation/track_c/catalog_cases.py", "evaluation/track_c/eval_catalog_qwen.py",
            "evaluation/track_c/eval_qwen_brain.py", "evaluation/track_c/runtime_metrics.py",
            "integration/bc_handoff/chrome_bookmarks_capabilities.json",
            "integration/bc_handoff/SkyGlide_Contracts_v0.3.json",
            *(REVIEW + f for f in ("windows_acceptance.py", "requirements.txt", "pins.json",
              "shared_explorer.py", "window_checks.py", "compiled_chrome.py", "stop_page_checks.py", "explorer_checks.py", "review_checks.py",
              "WINDOWS.md"))]),
        "a": (refs["review/3"], ["skyglide", "vendor/localdive/LICENSE", "vendor/localdive/src",
            "examples/track_a_explorer_windows.py", "tests/test_runtime.py", "tests/test_explorer.py",
            "tests/test_explorer_runtime_port.py", "docs/explorer_capabilities.json",
            "docs/chrome_bookmarks_capabilities.json", "docs/track_a_evidence/explorer_windows.json"]),
        "interaction": (refs["review/2"], ["track_d", "tests/track_d/check_c_handoff.py",
                                            "tests/track_d/check_event_host_control.py"]),
        "draft": (refs["review/5"], ["integration/contracts/v04_draft"]),
    }
    hashes = {}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(args.output, "x", ZIP_DEFLATED) as kit:
        for prefix, (commit, paths) in inputs.items():
            with ZipFile(BytesIO(git("archive", "--format=zip", commit, *paths))) as source:
                for name in source.namelist():
                    if (name.endswith("/") or (Path(name).suffix not in {
                            ".py", ".json", ".js", ".html", ".toml", ".txt", ".ps1"}
                            and not name.endswith(("/LICENSE", "/WINDOWS.md")))):
                        continue
                    data = source.read(name)
                    target = prefix + "/" + name
                    kit.writestr(ZipInfo(target), data, compress_type=ZIP_DEFLATED)
                    hashes[target] = sha256(data).hexdigest()
        kit.writestr(ZipInfo("manifest.json"), json.dumps({"commits":{k:v[0] for k,v in inputs.items()},
                                                "sha256":hashes}, indent=2, sort_keys=True))
    print(sha256(args.output.read_bytes()).hexdigest(), args.output)


if __name__ == "__main__":
    main()
