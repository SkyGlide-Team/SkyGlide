"""Run native Explorer acceptance on newly created, disposable fixtures.

Run from the checkout with python -m examples.track_a_explorer_windows.
Requires an interactive Windows desktop. The fixture folders are left on disk
for independent inspection.
"""

from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from tempfile import mkdtemp
from time import monotonic, sleep
import argparse
import json
import os
import sys

from skyglide.explorer import ExplorerApproval
from skyglide.windows_explorer import open_explorer


@contextmanager
def fixture(root, scope, skill, name):
    from localdive.perception.win32 import Win32Windows

    windows = Win32Windows()
    previous = {window.id for window in windows.windows()}
    os.startfile(root)
    deadline = monotonic() + 12
    while monotonic() < deadline:
        found = [window for window in windows.windows() if window.id not in previous
                 and (window.title == root.name or window.title.startswith(root.name + " - "))
                 and windows.program(window.pid) == "explorer.exe"]
        if len(found) == 1 and windows.activate(found[0]):
            window = found[0]
            break
        sleep(0.2)
    else:
        raise RuntimeError("The disposable Explorer window could not be identified")
    adapter = None
    try:
        adapter = open_explorer(window.id, root, scope, skill)
        adapter.set_intent(1, "test.slot.1", name)
        yield adapter
    finally:
        if adapter:
            adapter.close()
        windows.close(window)


def run(adapter, operation, expected="verified"):
    action = adapter.propose(operation)
    result = adapter.execute(action, ExplorerApproval(action, True))
    if result.status != expected:
        raise AssertionError(f"{operation} returned {result.status}: {result.observed}")
    return result.observed


def corrected_folder(root):
    root.mkdir()
    final = "مجلد المراجعة"
    with fixture(root, "folder_lab", "files.create_folder", "Original draft") as adapter:
        initial = adapter.capture()
        assert initial.size and "files_new_menu" in initial.targets
        run(adapter, "open_new_menu")
        old = adapter.propose("choose_new_folder")
        adapter.set_intent(2, "test.slot.2", "Corrected draft")
        assert adapter.execute(old, ExplorerApproval(old, True)).status == "stale_action"
        assert not list(root.iterdir())
        partial = run(adapter, "choose_new_folder")
        assert partial.folder_state == "partial" and partial.new_directory_count == 1
        partial_proof = adapter.capture().proof
        assert partial_proof is not None and partial_proof.stage == "created_pending_name"
        assert run(adapter, "fill_folder_name").name_entered
        old = adapter.propose("confirm_folder_name")
        adapter.set_intent(3, "test.slot.3", final)
        assert adapter.execute(old, ExplorerApproval(old, True)).status == "stale_action"
        assert run(adapter, "fill_folder_name").name_entered
        complete = run(adapter, "confirm_folder_name")
        adapter.stop()
        stopped = adapter.observe()
        proof = adapter.capture().proof
        assert complete.folder_exact_count == 1 and stopped.folder_state == "exact"
        assert proof is not None and proof.stage == "folder_final" and proof.identity == partial_proof.identity
        assert stopped.artifact_slot_ref == "test.slot.3" and stopped.stopped
        assert [path.name for path in root.iterdir() if path.is_dir()] == [final]
        return {"stale_create_approval_rejected": True, "stale_rename_approval_rejected": True,
                "native_target_geometry_captured": True, "artifact_identity_survived_rename": True,
                "read_after_create": asdict(partial), "read_after_stop": asdict(stopped)}


def duplicate_folder(root):
    root.mkdir()
    (root / "Existing").mkdir()
    with fixture(root, "folder_lab", "files.create_folder", "Existing") as adapter:
        observed = run(adapter, "open_new_menu", "duplicate_name")
        assert observed.duplicate_name and list(root.iterdir()) == [root / "Existing"]
        return asdict(observed)


def stopped_folder(root, *, after):
    root.mkdir()
    with fixture(root, "folder_lab", "files.create_folder", "Requested") as adapter:
        run(adapter, "open_new_menu")
        if after:
            run(adapter, "choose_new_folder")
            rename = adapter.propose("fill_folder_name")
            adapter.stop()
            result = adapter.execute(rename)
            assert not result.dispatched and result.observed.folder_state == "partial"
            assert result.observed.artifact_present and len(list(root.iterdir())) == 1
            assert not (root / "Requested").exists()
        else:
            action = adapter.propose("choose_new_folder")
            adapter.stop()
            result = adapter.execute(action, ExplorerApproval(action, True))
            assert not result.dispatched and not list(root.iterdir())
        assert result.status == "stopped"
        return asdict(result.observed)


def searched_file(root, *, duplicate):
    root.mkdir()
    name = "skyglide-lab-notes.txt"
    (root / "Notes").mkdir()
    (root / "Notes" / name).touch()
    (root / "Notes" / "skyglide-lab-notes.csv").touch()
    if duplicate:
        (root / name).touch()
    with fixture(root, "search_lab", "files.find_file", name) as adapter:
        initial = adapter.capture()
        assert initial.size and "search_input" in initial.targets
        run(adapter, "focus_search")
        run(adapter, "type_filename")
        target_count = 2 if duplicate else 1
        deadline = monotonic() + 15
        while monotonic() < deadline:
            observed = adapter.observe()
            if observed.search_exact_count == observed.disk_exact_count == target_count:
                break
            sleep(0.2)
        assert observed.search_query_entered and observed.search_exact_count == target_count, observed
        assert observed.disk_exact_count == target_count, observed
        assert observed.file_exact_match != duplicate, observed
        assert len(list(root.rglob(name))) == target_count
        proof = adapter.capture().proof
        if duplicate:
            assert proof is None
        else:
            assert proof is not None and proof.stage == "search_verified" and proof.path == root / "Notes" / name
        return {"submit_search_dispatched": False, "native_target_geometry_captured": True,
                "unique_artifact_proof": proof is not None, "observation": asdict(observed)}


def optional_submit(root):
    root.mkdir()
    with fixture(root, "search_lab", "files.find_file", "missing-skyglide-file.txt") as adapter:
        run(adapter, "focus_search")
        run(adapter, "type_filename")
        deadline = monotonic() + 15
        while monotonic() < deadline:
            before = adapter.observe()
            if before.search_result_count == 0 and before.search_query_entered:
                break
            sleep(0.2)
        assert before.search_result_count == 0 and before.search_query_entered, before
        result = adapter.execute(adapter.propose("submit_search"))
        assert result.dispatched and result.status == "unverified", result
        assert result.observed.search_exact_count == result.observed.disk_exact_count == 0
        return {"submit_search_dispatched": True, "observation": asdict(result.observed)}


def main():
    if sys.platform != "win32":
        raise SystemExit("Native acceptance requires Windows")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    options = parser.parse_args()
    lab = Path(mkdtemp(prefix="skyglide-explorer-lab-"))
    scenarios = {
        "corrected_folder_and_stop_after_rename": corrected_folder,
        "duplicate_folder": duplicate_folder,
        "stop_before_create": lambda root: stopped_folder(root, after=False),
        "stop_after_create": lambda root: stopped_folder(root, after=True),
        "unique_search_without_submit": lambda root: searched_file(root, duplicate=False),
        "ambiguous_search_without_submit": lambda root: searched_file(root, duplicate=True),
        "optional_submit_stays_unverified_without_result": optional_submit,
    }
    report = {"windows_build": sys.getwindowsversion().build, "application": "File Explorer",
              "adapter": "Track A local host", "scenarios": {}}
    for case, execute in scenarios.items():
        report["scenarios"][case] = {"passed": True, "evidence": execute(lab / case)}
        print(f"PASS {case}", flush=True)
    with options.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
