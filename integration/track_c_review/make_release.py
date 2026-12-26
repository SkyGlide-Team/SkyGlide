"""Export one local review kit from exact Git objects plus D's private overlay."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from make_voice_kit import SHA
from make_windows_kit import git, REVIEW

NB20 = "research/SkyGlide_NB20_Learn_by_Watching.zip"


def build(source, output):
    private = source.read_bytes()
    if sha256(private).hexdigest() != SHA:
        raise ValueError("unexpected D voice handoff")
    head = git("rev-parse", "HEAD").decode().strip()
    pins = json.loads(git("show", head + ":" + REVIEW + "pins.json"))["refs"]
    trees = {
        "c": (head, ["intelligence", "tests/track_c/fixtures", "evaluation/track_c/live/chrome_transfer.py",
                     "evaluation/track_c/fixtures/intent_catalog.v1.json",
                     "integration/bc_handoff/SkyGlide_Contracts_v0.3.json",
                     *(REVIEW + name for name in ("requirements.txt", "mac-requirements.txt", "pins.json",
                       "learned_*.py", "mac_acceptance.py", "mac_focus.py", "mac_bookmarks.py",
                       "mac_transfer.py", "mac_controls.py"))]),
        "a": (pins["review/3"], ["skyglide", "tests/test_runtime.py", "vendor/localdive/src",
                                  "vendor/localdive/LICENSE", "docs/explorer_capabilities.json"]),
        "b": (pins["skyglide/track-b-research-v06"], [NB20]),
        "d": (pins["review/2"], ["track_d", "tests/track_d/test_privacy_gate.mjs",
                                  "tests/track_d/test_startup_cancel.mjs"]),
        "draft": (pins["review/5"], ["integration/contracts/v04_draft"]),
        "rename": (pins["skyglide/integration/nb20-rename-approval"],
                   ["skyglide", "vendor/localdive/src", "vendor/localdive/LICENSE",
                    "integration/nb20_rename/shared.py", "integration/nb20_rename/windows_acceptance.py"]),
    }
    files = {}
    for key, (rev, paths) in trees.items():
        with ZipFile(BytesIO(git("archive", "--format=zip", rev, *paths))) as tree:
            for f in tree.namelist():
                if not f.endswith("/"):
                    files[key + "/" + f] = tree.read(f)
    with ZipFile(BytesIO(private)) as overlay:
        for name in overlay.namelist():
            if name.endswith((".py", ".js", ".html", ".mjs")) and not name.endswith("run_shared_voice_windows.py"):
                if "d/" + name in files:
                    raise ValueError("D overlay now exists upstream")
                files["d/" + name] = overlay.read(name)
    files["launch.py"] = git("show", head + ":" + REVIEW + "launch.py")
    files["README.md"] = git("show", head + ":" + REVIEW + "REHEARSAL.md")
    receipt = dict(commits={k:v[0] for k,v in trees.items()}, voice_input_sha256=SHA,
                   files={k:sha256(v).hexdigest() for k,v in files.items()})
    files["manifest.json"] = json.dumps(receipt, sort_keys=True, indent=2).encode()
    with ZipFile(output, "x") as kit:
        for name, data in sorted(files.items()):
            kit.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    print(sha256(output.read_bytes()).hexdigest(), output)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
