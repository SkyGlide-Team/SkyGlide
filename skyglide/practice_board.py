"""Windows UIA adapter for the isolated two-route practice board."""

import argparse
from pathlib import Path
import json
import time


_TARGETS = {
    "open_menu": ("button", "Open actions menu", "PracticeOpenMenu"),
    "menu_new": ("button", "New folder from menu", "PracticeMenuNew"),
    "toolbar_new": ("button", "New folder from toolbar", "PracticeToolbarNew"),
    "name": ("textbox", "Folder name", "PracticeFolderName"),
    "save": ("button", "Save practice folder", "PracticeSave"),
}


def _unique(elements, role, name, automation_id):
    matches = [element for element in elements
               if element.visible and element.enabled and element.role == role
               and element.raw_name == name and element.automation_id == automation_id
               and not element.closes_window]
    if len(matches) != 1 or not matches[0].runtime_id:
        raise RuntimeError("practice_target_missing_or_ambiguous")
    return matches[0]


def execute_practice_route(hwnd, pid, layout, route, name):
    from localdive.a11y.uia import UiaSource
    from localdive.perception.win32 import Win32Windows

    if layout not in {"Standard", "Alternate"} or route not in {"menu", "toolbar"}:
        raise ValueError("invalid_practice_route_or_layout")
    if not name or name != name.strip() or len(name) > 80 or any(ord(ch) < 32 for ch in name):
        raise ValueError("invalid_practice_folder_name")
    windows = Win32Windows()
    expected_title = f"SkyGlide Practice Board - {layout}"

    def approved_window():
        if windows.program(pid).casefold() != "skyglidepracticeboard.exe":
            raise PermissionError("unapproved_practice_process")
        matches = [w for w in windows.windows() if w.id == hwnd and w.pid == pid
                   and w.focused and not w.elevated and w.title == expected_title]
        if len(matches) != 1:
            raise PermissionError("approved_practice_window_unavailable")
        return matches[0]

    approved_window()
    source = UiaSource(windows, bind_controls=True)
    steps = ("open_menu", "menu_new") if route == "menu" else ("toolbar_new",)
    trace = []

    def observe(window):
        snap = source.snapshot(max_elements=128, window=window)
        if snap.note:
            raise RuntimeError("practice_snapshot_unverified")
        _unique(snap.elements, "textbox", "SkyGlide Practice Board", "PracticeBoardMarker")
        return snap.elements

    try:
        for step in (*steps, "name", "save"):
            window = approved_window()
            elements = observe(window)
            target = _unique(elements, *_TARGETS[step])
            if step == "save" and _unique(elements, *_TARGETS["name"]).value != name:
                raise RuntimeError("practice_name_not_verified")

            def before_effect():
                if approved_window().box != window.box:
                    raise PermissionError("practice_window_moved")

            if not source.act_on_control(window, target, name if step == "name" else None,
                                         before_effect):
                raise RuntimeError("practice_native_action_refused")
            trace.append({"step": step, "role": target.role, "box": list(target.box)})
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            elements = observe(approved_window())
            result = _unique(elements, "textbox", "Practice result", "PracticeResult")
            if result.value == f"Folder created: {name}":
                return trace
            time.sleep(.05)
        raise RuntimeError("practice_outcome_unverified")
    finally:
        source.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--window", type=int, required=True)
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--layout", choices=("Standard", "Alternate"), required=True)
    parser.add_argument("--route", choices=("menu", "toolbar"), required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.report.exists():
        parser.error("choose a new report path")
    trace = execute_practice_route(args.window, args.pid, args.layout, args.route, args.name)
    with args.report.open("x", encoding="utf-8") as report:
        json.dump({"route": args.route, "layout": args.layout, "steps": trace,
                   "observed_result": "folder_created"}, report, indent=2)
        report.write("\n")


if __name__ == "__main__":
    main()
