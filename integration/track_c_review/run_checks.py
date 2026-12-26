"""Reproduce the offline review from local Git objects and pinned B ZIPs."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
C = HERE.parents[1]
PINS = json.loads((HERE / "pins.json").read_bytes())


def snapshot(ref, root, *paths):
    commit = PINS["refs"][ref]
    print(ref, commit, flush=True)
    with tempfile.TemporaryFile() as stream:
        subprocess.run(["git", "archive", "--format=tar", commit, *paths],
                       cwd=C, stdout=stream, check=True)
        stream.seek(0)
        with tarfile.open(fileobj=stream) as archive:
            archive.extractall(root, filter="data")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--packages", type=Path, help="Optional additional check of supplied ZIPs")
    parser.add_argument("--loopback", action="store_true",
                        help="Also run D's HTTP control check on 127.0.0.1")
    args = parser.parse_args()
    for name in PINS["packages"] if args.packages else ():
        if not (args.packages / name).is_file():
            parser.error(f"Missing pinned input {name}")
    with tempfile.TemporaryDirectory() as workspace:
        root = Path(workspace).resolve()
        a, d, interaction = root / "a", root / "d", root / "interaction"
        snapshot("review/3", a, "skyglide", "docs", "tests", "vendor/localdive")
        snapshot("review/5", d, "integration/contracts/v04_draft")
        snapshot("review/2", interaction, "track_d", "tests/track_d", "evaluation/track_d/bc_alignment_03",
                 "docs/track_d/closeout/evidence/freeze_verification.json")
        previous, rename = root/"previous", root/"rename"
        snapshot("nb16/a", previous, "skyglide", "docs")
        snapshot("skyglide/integration/nb20-rename-approval", rename, "skyglide", "integration/nb20_rename", "vendor/localdive")
        snapshot("skyglide/track-b-research-v06", root / "b",
                 *("research/" + name for name in (*PINS["packages"], *PINS["research"])))
        research = root / "b/research"
        draft = d / "integration/contracts/v04_draft"
        env = dict(os.environ, SKYGLIDE_A_ROOT=str(a), SKYGLIDE_C_ROOT=str(C),
                   SKYGLIDE_PACKAGES=str((args.packages or research).resolve()),
                   SKYGLIDE_RESEARCH=str(research), SKYGLIDE_D_DRAFT_DIR=str(draft),
                   SKYGLIDE_C_BASE=str(C / "integration/bc_handoff/SkyGlide_Contracts_v0.3.json"), PYTHONDONTWRITEBYTECODE="1",
                   PYTHONUTF8="1", PYTHONOPTIMIZE="0")

        def run(label, *command, cwd=C, paths=()):
            print(f"\n[{label}]", flush=True)
            subprocess.run([sys.executable, *command], cwd=cwd, check=True,
                           env=dict(env, PYTHONPATH=os.pathsep.join(map(str, paths))))

        run("C regression", "-m", "unittest", "discover", "-s", "tests/track_c", "-q")
        run("Track A software", "-m", "pytest", "-q", "-rs", "-p", "no:cacheprovider",
            "tests", "vendor/localdive/tests/test_a11y_uia.py", cwd=a, paths=(a / "vendor/localdive/src",))
        run("Track D draft", "-m", "unittest", "-q", cwd=draft)
        run("D supervised", "-m", "pytest", "-q", "-p", "no:cacheprovider",
            "test_supervised_v04.py", cwd=draft)
        run("Cross-track review", HERE / "review_checks.py", paths=(C, a, a / "tests", draft))
        run("NB16 and decision lock", HERE / "alignment_checks.py", paths=(C, a, a / "tests", draft, interaction))
        run("Explorer integration", HERE / "explorer_checks.py", paths=(C, a, a / "tests", draft))
        run("Shared Explorer", HERE / "shared_explorer.py", "--report", root / "explorer.json",
            paths=(C, a, a / "tests", a / "vendor/localdive/src", draft, interaction))
        alignment = interaction/"evaluation/track_d/bc_alignment_03"
        run("D policy", alignment/"test_score_v3.py")
        run("Candidate and freeze evidence", HERE/"closeout.py", previous, alignment, rename,
            interaction/"docs/track_d/closeout/evidence/freeze_verification.json", paths=(draft,alignment))
        run("NB20 release boundaries", HERE/"learned_checks.py", research, paths=(C,))
        run("NB20 isolated rename","-m","pytest","-q","-p","no:cacheprovider",
            "integration/nb20_rename/test_shared.py",cwd=rename,paths=(rename,rename/"vendor/localdive/src",C,interaction))
        run("Window stream", HERE / "window_checks.py", paths=(C, a, a / "vendor/localdive/src", C / "tests/track_c"))
        run("D interaction", "tests/track_d/check_c_handoff.py", "--c-root", C, cwd=interaction)
        if shutil.which("node"):
            for script in ("test_privacy_gate.mjs","test_startup_cancel.mjs"):
                subprocess.run(["node", "tests/track_d/" + script],cwd=interaction,check=True)
        else:
            print("D media revocation skipped (Node required)")
        if args.loopback:
            run("D HTTP control", "tests/track_d/check_event_host_control.py", "--c-root", C, cwd=interaction)
            run("Supervised STOP page", HERE / "stop_page_checks.py", paths=(
                C, C / "tests/track_c", C / "integration/ac_event_host", interaction, interaction / "tests/track_d"))
        else:
            print("D HTTP control omitted (use --loopback to include it)", flush=True)
        for scenario in ("correction", "stop-before-save", "stop-after-save"):
            report = root / f"{scenario}.json"
            run(f"A/C Chrome mock {scenario}", "integration/ac_event_host/run_event_host_acceptance.py",
                "--a-root", a, "--c-root", C, "--mock", "--scenario", scenario, "--report", report)
            result = json.loads(report.read_bytes())
            if (result["passed"] is not True or result["unreconciled"] is not False
                    or result["host_closed_cleanly"] is not True):
                raise RuntimeError("EventHost did not settle cleanly")
            run(f"A/C/D Chrome mock {scenario}", "integration/ac_event_host/run_event_host_acceptance.py",
                "--a-root", a, "--c-root", C, "--d-root", interaction, "--mock", "--scenario", scenario,
                "--report", root / f"d-{scenario}.json")
            result = json.loads((root / f"d-{scenario}.json").read_bytes())
            if (not result["d_integration"] or not result["passed"] or result["unreconciled"]
                    or not result["host_closed_cleanly"] or (scenario.startswith("stop-") and
                    (not result["same_event_host"] or result["d_stop"] != "local_call"))):
                raise RuntimeError("D control failed on the shared host")
            run(f"Compiled fixture A/C/D mock {scenario}", HERE / "compiled_chrome.py",
                "--a-root", a, "--c-root", C, "--d-root", interaction, "--mock", "--scenario", scenario,
                "--report", root / f"compiled-{scenario}.json", paths=(C, C / "integration/ac_event_host"))
            result = json.loads((root / f"compiled-{scenario}.json").read_bytes())
            if not (result["compiled"] and result["passed"] and result["host_closed_cleanly"]
                    and not result["unreconciled"] and result["d_integration"]):
                raise RuntimeError("compiled folder example failed")
    print("Selected software checks passed. No desktop execution or candidate authorization.")


if __name__ == "__main__":
    main()
