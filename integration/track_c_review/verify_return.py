"""Offline consistency checks for the single official Windows return, never an attestation."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

PINS = dict(a="24b07ba202d24b4b0ec2dd04821bdd3202900766",
            c="1afb4c61ff1457ef0a6836e32dde2f657e7394f3",
            draft="a343d7987046274d58342bf34dd1a25b031b95d9",
            interaction="bbd79b249d605ddbc20b35dec63ed883c13e24ba")


def check(condition, label):
    if not condition:
        raise ValueError(label)


def unique(items):
    result = dict(items)
    check(len(items) == len(result), "duplicate JSON field")
    return result


def chrome(cases, native):
    check(set(cases) == {"correction", "stop-before-save", "stop-after-save"}, "Chrome cases")
    for name, row in cases.items():
        save = int(name != "stop-before-save")
        expected = [("open_organize",1), ("choose_add_folder",1), ("fill_name",1), ("fill_name",2)]
        if save:
            expected.append(("save",2))
        starts = [e for e in row["events"] if e["type"] == "start"]
        settled = [e for e in row["events"] if e["type"] == "settlement"]
        ids = [e["action_id"] for e in starts]
        check(row["passed"] is True and row["host_closed_cleanly"] is True and row["unreconciled"] is False
              and row["d_integration"] is True and row["mode"] == ("windows_sandbox" if native else "mock")
              and (row["actual_save_starts"],row["new_folder_count"],row["old_folder_count"]) == (save,save,0)
              and [(e["op"],e["revision"]) for e in starts] == expected
              and all(e["started"] is True for e in starts)
              and ids == [e["action_id"] for e in settled] and len(ids) == len(set(ids))
              and all(e["status"] == "success" for e in settled)
              and any(e["type"] == "stale_rejected" for e in row["events"]), "Chrome trace")
        if native:
            check(row["disk_counts"] == [save,0], "Chrome disk")
        else:
            check(row["compiled"] is True, "missing compiler fixture")
        if name != "correction":
            stop = row["local_stop"]
            check(row["same_event_host"] is True and row["d_stop"] == ("loopback_ui" if native else "local_call")
                  and stop["gate_closed"] is True and stop["faulted"] is False
                  and stop["requires_reconciliation"] is False
                  and stop["verified_before_stop"] is bool(save), "Chrome STOP")


def explorer(report, native):
    create = [["open_new_menu",1],["choose_new_folder",1]]
    corrected = create + [["fill_folder_name",1],["fill_folder_name",2],["confirm_folder_name",2]]
    search = [["focus_search",1],["type_filename",1]]
    expected = {
        "stop-before-create": ("cancelled",0,0,create[:1]),
        "stop-after-create": ("partial_creation",1,0,create),
        "correction": ("completed",1,0,corrected),
        "search": ("completed",1,1,search),
        "ambiguous": ("cancelled",1,2,search),
    }
    check(report["passed"] is True and report["native"] is native and set(report["cases"]) == set(expected)
          and not report.get("failure_class"), "Explorer incomplete")
    for name, row in report["cases"].items():
        state, folders, files, steps = expected[name]
        check(row["passed"] is True and row["gate_closed"] is True and row["frames"] > 0
              and row["semantic_samples"] > 0 and row["state"] == state
              and row["folders"] == folders and row["exact_files"] == files
              and row["stale_rejected"] is (name == "correction")
              and row["port_starts"] == steps
              and row["approvals"] == ([] if files else [op for op,_ in steps[1:]]), name)


def standalone(report):
    cases = report["scenarios"]
    check(report["application"] == "File Explorer" and set(cases) == {
        "corrected_folder_and_stop_after_rename", "duplicate_folder", "stop_before_create",
        "stop_after_create", "unique_search_without_submit", "ambiguous_search_without_submit",
        "optional_submit_stays_unverified_without_result"} and all(c["passed"] is True for c in cases.values()),
        "A standalone scenarios")


def verify(path):
    check(path.stat().st_size < 8_000_000, "oversize")
    data = path.read_bytes()
    with ZipFile(BytesIO(data)) as z:
        check(z.namelist() == ["acceptance.json"] and z.infolist()[0].file_size < 8_000_000, "archive layout")
        report = json.loads(z.read("acceptance.json"), object_pairs_hook=unique)
    check(report["commits"] == PINS, "different kit")
    check(report["passed"] is True and not report.get("failure_class") and report["platform"] == "win32"
          and report["native_requested"] is True, "failed or software only")
    for key in ("explorer_checks.py","window_checks.py","stop_page_checks.py"):
        check(report[key] == "software passed", "software")
    chrome(report["mock"],False)
    chrome(report["windows_sandbox"],True)
    explorer(report["explorer_software"],False)
    explorer(report["explorer_native"],True)
    standalone(report["a_only_explorer"])
    return sha256(data).hexdigest()


if __name__ == "__main__":
    print("Consistent Windows report. Confirm operator and original run separately.", verify(Path(sys.argv[1])))
