"""Run one isolated acceptance scenario from the extracted review kit."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
C = ROOT / "c"
D = ROOT / "d"
A = ROOT / "a"
REVIEW = C / "integration/track_c_review"
SKILL = "bookmarks.rename_folder"
LAB = "446be1dd30f676615f703c404413c1a2d3b10d7c3cf2ccd2459121c809c0f904"


def verify():
    manifest = json.loads((ROOT / "manifest.json").read_bytes())
    paths = [ROOT / k for k in ("launch.py", "README.md")]
    for key in ("a", "b", "c", "d", "draft", "rename"):
        for path in (ROOT / key).rglob("*"):
            if path.is_symlink():
                raise ValueError("unexpected symlink")
            if path.is_file():
                paths.append(path)
    actual = {p.relative_to(ROOT).as_posix():sha256(p.read_bytes()).hexdigest() for p in paths}
    if actual != manifest["files"]:
        raise ValueError("source mismatch, extract into a fresh directory")
    print("Verified", len(actual), "files", manifest["commits"], flush=True)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("preflight","learned","bookmarks","interruptions","record","transfer"))
    parser.add_argument("--new", default="مشاريع Review ٤٢")
    parser.add_argument("--select", default=SKILL)
    parser.add_argument("--rehearse", action="store_true", help="Synthetic Save in the reviewed NB20 test only")
    args = parser.parse_args()
    if args.mode != "learned" and len(sys.argv) != 2:
        parser.error("only learned accepts additional switches")
    verify()
    results = ROOT / "results" / (args.mode + "-" + uuid4().hex[:10])
    results.mkdir(parents=True)
    print("Results", results, flush=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONOPTIMIZE="0", PYTHONNOUSERSITE="1",
               SKYGLIDE_A_ROOT=str(A))
    for key in ("GEMINI_API_KEY","GOOGLE_API_KEY","PYTHONHOME","PYTHONSTARTUP","PYTHONINSPECT"):
        env.pop(key, None)

    def run(script, *params, runtime=A, cwd=ROOT):
        search = (C, C/"evaluation/track_c/live", D, runtime, runtime/"vendor/localdive/src")
        subprocess.run([sys.executable, "-B", "-X", "utf8", script, *params], check=True, cwd=cwd,
                       env=dict(env, PYTHONPATH=os.pathsep.join(map(str,search))))

    research = ROOT / "b/research"
    if args.mode == "preflight":
        run(ROOT/"draft/integration/contracts/v04_draft/supervised_v04.py",
            "--base", C/"integration/bc_handoff/SkyGlide_Contracts_v0.3.json",
            "--a-root", A, "--output", results/"contract.json")
        run(REVIEW/"learned_checks.py", research)
        tests = ["tests/track_d/test_" + t + ".mjs" for t in
                 ("privacy_gate","startup_cancel","supervised_voice_startup","shared_voice_audio_only")]
        subprocess.run(["node","--test",*tests], cwd=D, env=env, check=True)
        run("tests/track_d/check_shared_voice.py","--a-root",A,"--c-root",C,cwd=D)
    elif args.mode == "learned":
        run(REVIEW/"learned_demo.py", research/"SkyGlide_NB20_Learn_by_Watching.zip",
            results/"learned.json","--select",args.select,"--release",LAB,"--new",args.new,
            *(["--rehearse"] if args.rehearse else []), runtime=ROOT/"rename")
    elif args.mode == "transfer":
        run(REVIEW/"mac_transfer.py", results/"calculator.json")
    else:
        run(REVIEW/"mac_acceptance.py", args.mode, results/"native")
    print("PASS", args.mode, results)


if __name__ == "__main__":
    main()
