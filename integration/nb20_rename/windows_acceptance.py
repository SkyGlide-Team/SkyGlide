"""Run the NB20 shared approval path against an already approved test profile."""

from argparse import ArgumentParser
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
from time import monotonic, sleep

from track_d.local_control import APPROVAL_IDENTITY

from skyglide.bookmarks_rename import rename_source
from skyglide.desktop import open_bookmarks

from .shared import supervised_rename


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def wait_for(workflow, condition, timeout=18):
    until = monotonic() + timeout
    while monotonic() < until:
        state = workflow.control.status()
        require(not state["faulted"], "shared host fault")
        if condition(state):
            return state
        sleep(.03)
    raise TimeoutError("shared host did not reach the expected state")


def approval(workflow):
    return wait_for(workflow, lambda s: s["approval"] and s["approval"]["can_approve"])["approval"]


def bar(profile):
    return json.loads(profile.read_bytes())["roots"]["bookmark_bar"]


def command(old, new):
    return f'غير اسم مجلد المفضلة "{old}" إلى "{new}"'


def identity(proposal):
    return {key: proposal[key] for key in APPROVAL_IDENTITY}


def run(args, evidence):
    profile = args.bookmarks.resolve(strict=True)
    old = args.old
    corrected = args.new
    initial, folder = rename_source(profile, old, corrected)
    draft = corrected + " draft"
    require(not any(n["name"] == draft for n in initial["children"]), "draft already exists")
    require(any(n["type"] == "folder" and n["name"] == args.conflict
                for n in initial["children"]), "expected sibling conflict missing")
    require(len(folder["children"]) >= 2, "fixture needs two or more ordered child records")
    with closing(open_bookmarks(args.hwnd)) as backend:
        evidence["stage"] = "duplicate"
        with supervised_rename(backend, profile) as workflow:
            require(workflow.submit_text(command(old, args.conflict)) == "submitted", "text rejected")
            state = wait_for(workflow, lambda s: s["status"] == "no_plan")
            require(state["approval"] is None and bar(profile) == initial, "duplicate not blocked")
        evidence["duplicate"] = "no_approval_no_write"

        evidence["stage"] = "denied"
        with supervised_rename(backend, profile) as workflow:
            require(workflow.submit_text(command(old, draft)) == "submitted", "text rejected")
            pending = approval(workflow)
            require(workflow.control.approve(identity(pending), approved=False)["accepted"], "denial rejected")
            require(wait_for(workflow, lambda s: s["status"] == "blocked")["approval"] is None
                    and bar(profile) == initial, "denial wrote to disk")
        evidence["denied"] = "no_write"

        evidence["stage"] = "stop_before_save"
        with supervised_rename(backend, profile) as workflow:
            require(workflow.submit_text(command(old, draft)) == "submitted", "text rejected")
            approval(workflow)
            stopped = workflow.control.stop()
            require(stopped["gate_closed"] and not stopped["requires_reconciliation"]
                    and bar(profile) == initial, "STOP left an unresolved write")
        evidence["stop_before_save"] = "no_write"

        evidence["stage"] = "correction"
        with supervised_rename(backend, profile) as workflow:
            require(workflow.submit_text(command(old, draft)) == "submitted", "text rejected")
            previous = approval(workflow)
            require(workflow.submit_text(command(old, corrected)) == "submitted", "correction rejected")
            current = approval(workflow)
            require(current["intent_revision"] > previous["intent_revision"]
                    and current["folder_name"] == old, "approval identity mismatch")
            require(current["new_folder_name"] == corrected and bar(profile) == initial,
                    "write before approval or wrong corrected name")
            try:
                workflow.control.approve(identity(previous), approved=True)
            except ValueError as exc:
                require(str(exc) == "stale_approval", "unexpected approval error")
            else:
                raise RuntimeError("stale approval accepted")
            evidence["stale_approval"] = "rejected"
            require(workflow.control.approve(identity(current), approved=True)["accepted"],
                    "fresh approval rejected")
            state = wait_for(workflow, lambda s: s["status"] in {"succeeded", "blocked", "cancelled"})
            require(state["status"] == "succeeded", f"rename did not verify: {workflow.session.outcome}")
            observed = bar(profile)
            matches = [n for n in observed["children"] if n["type"] == "folder" and n["name"] == corrected]
            require(len(matches) == 1 and not any(n["name"] in {old, draft} for n in observed["children"]),
                    "wrong persisted name counts")
            expected = deepcopy(folder)
            expected["name"] = corrected
            require(observed["guid"] == initial["guid"]
                    and [n["guid"] for n in observed["children"]] == [n["guid"] for n in initial["children"]]
                    and all(matches[0][key] == expected[key] for key in ("guid", "id", "name", "children")),
                    "parent, identity or children changed")
            evidence["correction"] = {"initial_name_count": 1, "old_name_count": 0,
                                      "draft_name_count": 0, "new_name_count": 1,
                                      "same_parent": True, "same_identity": True,
                                      "same_ordered_children": True,
                                      "verified_via": "chrome_bookmarks_store"}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--hwnd", type=int, required=True)
    parser.add_argument("--bookmarks", type=Path, required=True)
    parser.add_argument("--old", required=True)
    parser.add_argument("--new", required=True)
    parser.add_argument("--conflict", required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--automated-test-approval", action="store_true", required=True)
    args = parser.parse_args()
    with args.report.open("x", encoding="utf-8") as report:
        evidence = {"native": True, "automated_test_approval": True, "passed": False}
        try:
            run(args, evidence)
            evidence.update(stage="verified", passed=True)
        finally:
            json.dump(evidence, report, indent=2)
            report.write("\n")


if __name__ == "__main__":
    main()
