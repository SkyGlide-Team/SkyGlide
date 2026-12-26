"""Run inside the extracted source kit. Desktop input requires explicit opt-in."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
C = HERE.parents[1]
ROOT = C.parent
A, D = ROOT / "a", ROOT / "interaction"
DRAFT = ROOT / "draft/integration/contracts/v04_draft"


def require(value, reason):
    if not value:
        raise RuntimeError(reason)


def verify_files():
    manifest = json.loads((ROOT / "manifest.json").read_bytes())
    for name, digest in manifest["sha256"].items():
        require(sha256((ROOT / name).read_bytes()).hexdigest() == digest, "Kit content changed")
    return manifest["commits"]


def run(*cmd, cwd=C):
    paths = [C, A, A/"vendor/localdive/src", A/"tests", DRAFT, C/"tests/track_c",
             C/"integration/ac_event_host", D, D/"tests/track_d"]
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, paths)), PYTHONUTF8="1",
               PYTHONDONTWRITEBYTECODE="1", PYTHONOPTIMIZE="0", SKYGLIDE_PACKAGES=str(ROOT),
               SKYGLIDE_A_ROOT=str(A), SKYGLIDE_C_ROOT=str(C), SKYGLIDE_D_DRAFT_DIR=str(DRAFT))
    subprocess.run([sys.executable, "-X", "utf8", "-B", *cmd], cwd=cwd, env=env, check=True)


def check_disk(path, data, expected):
    sys.path.insert(0, str(C/"integration/ac_event_host"))
    from run_event_host_acceptance import bookmark_file_counts
    deadline = monotonic() + 15
    stable = 0
    while monotonic() < deadline:
        try:
            counts = bookmark_file_counts(path, data["synthetic_corrected_name"], data["synthetic_original_name"])
            stable = stable + 1 if counts == (expected, 0) else 0
            if stable >= 4:
                return counts
        except (OSError, json.JSONDecodeError):
            stable = 0
        sleep(.5)
    raise RuntimeError("Chrome persisted counts did not settle. Inspect the sandbox, do not retry Save.")


def chrome(temp, report, bookmarks=None):
    native = bookmarks is not None
    mode = "windows_sandbox" if native else "mock"
    results = report[mode] = {}
    for scenario in ("correction", "stop-before-save", "stop-after-save"):
        if native:
            print("Restore selected Bookmarks bar in the same disposable window. Dismiss any old dialog manually.")
            require(input("Type READY for " + scenario + ": ").strip() == "READY", "operator declined")
        path = temp / f"{mode}-{scenario}.json"
        runner = (C/"integration/ac_event_host/run_event_host_acceptance.py" if native
                  else HERE/"compiled_chrome.py")
        run(runner, "--a-root", A, "--c-root", C,
            "--d-root", D, "--scenario", scenario, "--report", path, "--focus-wait", "6",
            "--windows-sandbox" if native else "--mock")
        data = json.loads(path.read_bytes())
        expected = int(scenario != "stop-before-save")
        require(data["mode"] == mode and data["passed"] and data["d_integration"]
                and data["host_closed_cleanly"] and not data["unreconciled"]
                and (data["actual_save_starts"], data["new_folder_count"], data["old_folder_count"])
                == (expected, expected, 0) and any(e["type"] == "stale_rejected" for e in data["events"]),
                "Chrome acceptance failed")
        if not native:
            require(data["compiled"] is True, "missing compiled software fixture")
        if scenario != "correction":
            require(data["same_event_host"] and data["d_stop"] == ("loopback_ui" if native else "local_call")
                    and data["local_stop"]["verified_before_stop"] is bool(expected), "STOP evidence mismatch")
        if native:
            data["disk_counts"] = check_disk(bookmarks, data, expected)
        results[scenario] = data


def shared(temp, report, *, native=False):
    key = "explorer_native" if native else "explorer_software"
    path = temp / (key + ".json")
    try:
        run(HERE / "shared_explorer.py", "--report", path, *(["--native"] if native else []))
    finally:
        if path.exists():
            report[key] = json.loads(path.read_bytes())
    result = report[key]
    require(result["native"] is native and result["passed"] and len(result["cases"]) == 5,
            "Shared Explorer acceptance failed")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--native-bookmarks", type=Path, help="Disposable Windows Chrome Bookmarks file")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("use a fresh ZIP path")
    if args.native_bookmarks and (sys.platform != "win32" or not args.native_bookmarks.is_file()
                                  or args.native_bookmarks.name != "Bookmarks"):
        parser.error("expected the existing disposable Windows profile Bookmarks file")
    report = dict(commits=verify_files(), python=sys.version.split()[0], platform=sys.platform,
                  native_requested=bool(args.native_bookmarks), passed=False)
    try:
        with TemporaryDirectory() as tmp:
            temp = Path(tmp)
            for script in ("explorer_checks.py", "window_checks.py", "stop_page_checks.py"):
                run(HERE / script)
                report[script] = "software passed"
            shared(temp, report)
            chrome(temp, report)
            if args.native_bookmarks:
                chrome(temp, report, args.native_bookmarks.resolve())
                print("Shared Explorer lab. Use Ctrl+Alt+Y for a shown action, Ctrl+Alt+S for STOP.")
                shared(temp, report, native=True)
                print("A-only Explorer suite creates test folders and files under the Windows temp directory.")
                require(input("Type EXPLORER to run all seven native scenarios: ").strip() == "EXPLORER",
                        "operator declined")
                path = temp/"explorer.json"
                run("-m", "examples.track_a_explorer_windows", "--report", path, cwd=A)
                result = json.loads(path.read_bytes())
                require(len(result["scenarios"]) == 7 and all(
                    case["passed"] is True for case in result["scenarios"].values()), "Explorer acceptance failed")
                report["a_only_explorer"] = result
            report["passed"] = True
    except BaseException as exc:
        report["failure_class"] = type(exc).__name__
        raise
    finally:
        with ZipFile(args.output, "x", ZIP_DEFLATED) as archive:
            archive.writestr("acceptance.json", json.dumps(report, indent=2, ensure_ascii=False))
        print("Review before sharing", args.output.resolve(), "passed", report["passed"])


if __name__ == "__main__":
    main()
