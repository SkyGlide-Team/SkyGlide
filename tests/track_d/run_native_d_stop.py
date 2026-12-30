"""Supervised D STOP acceptance using the existing A/C Windows runner.

Run from the D checkout (not A or C). The C source stays immutable: this
test composes its existing task and replaces only its terminal STOP callback.
Native action approval and independent bookmark oracle remain C/A's originals.
"""
import argparse
import ast
import hashlib
from http.server import ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
from threading import Thread
import time

EXPECTED_C = "9933de9"
EXPECTED_A = "6062472"
RUNNER = "integration/ac_event_host/run_event_host_acceptance.py"


class AcceptanceSlots:
    """Expose the runner's actual local slot store; no copy or new task."""
    skill_id = "bookmarks.create_folder"

    def __init__(self, actual):
        self.actual = actual
        self.session_id = actual.sid
        self.task_id = actual.tid
        self.closed = False

    @property
    def revision(self):
        return self.actual.revision

    def current_value(self, field):
        if self.closed or field != "folder_name" or len(self.actual.active) != 1:
            return None
        return next(iter(self.actual.active.values()))

    def close(self):
        # No more dispatch authority. Evidence-only identities remain intact.
        self.actual.active.clear()
        self.actual.staged.clear()
        self.closed = True


def d_stop_control(host, slots, report, args):
    from track_d import live_app_server as broker

    # These scenarios deliberately expose the page only at the STOP checkpoint,
    # not during the runner's native action execution or approval/focus prompts.
    before = host.view()
    expected = "succeeded" if args.scenario == "stop-after-save" else "action_pending"
    if before.status != expected or before.faulted or before.requires_reconciliation:
        raise RuntimeError(f"Unexpected/uncertain STOP checkpoint: {before.status}")
    control = broker.bind_event_host(host, slots=AcceptanceSlots(slots))
    if control.bridge.c.host is not host:
        raise RuntimeError("Different EventHost")
    original_status = control.status

    def stop_only_status():
        # Native Save authority remains in the original runner: HOLD and SAVE
        # at terminal, then return to the native Chrome foreground HWND.
        result = original_status()
        result["approval"] = None
        return result

    control.status = stop_only_status
    server = None
    thread = None
    try:
        server = ThreadingHTTPServer(("127.0.0.1", 8766), broker.Handler)
        thread = Thread(target=server.serve_forever, name="skyglide-d-local-controls", daemon=True)
        thread.start()
        print("\nD STOP checkpoint:", args.scenario, "| C:", before.status, flush=True)
        print("Open http://127.0.0.1:8766/control in a SEPARATE browser window.", flush=True)
        print("Click the local STOP button. Do NOT close or change the test Chrome window.", flush=True)
        deadline = time.monotonic() + 120
        result = None
        while time.monotonic() < deadline:
            result = control.status()["stop"]
            if result is not None and result["gate_closed"]:
                break
            time.sleep(.05)
        else:
            raise TimeoutError("D STOP not received; C runner will close the gate safely")
        report["local_stop"] = result
        report["status_after_stop"] = host.view().status
        report["d_integration"] = True
        report["same_event_host"] = True
        report["stop_control"] = "D authenticated loopback UI /control/stop"
        expected_saved = args.scenario == "stop-after-save"
        if (not result["gate_closed"] or result["requires_reconciliation"]
                or result["faulted"] or host.view().approval_proposal is not None
                or result["verified_before_stop"] is not expected_saved):
            raise RuntimeError("D STOP receipt did not meet settled acceptance")
        print("D message:", result["message"], flush=True)
        print("The gate is closed. Check the displayed Arabic message and take a screenshot if desired.", flush=True)
        shown = input("After confirming the message on the D page, type DISPLAYED: ").strip()
        if shown != "DISPLAYED":
            raise RuntimeError("Operator did not confirm the displayed D message")
        report["operator_confirmed_display"] = True
    finally:
        if server is not None:
            if thread is not None:
                server.shutdown()
                thread.join(timeout=3)
            server.server_close()
        broker.LOCAL_CONTROL = None


def checked_checkout(root, expected, tracked=None):
    full = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    if not full.startswith(expected):
        raise RuntimeError(f"Unexpected checkout {root.name}: {full}; expected {expected}")
    if tracked:
        dirty = subprocess.check_output(
            ["git", "-C", str(root), "status", "--porcelain", "--", tracked], text=True
        ).strip()
    else:
        dirty = subprocess.check_output(
            ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"], text=True
        ).strip()
    if dirty:
        raise RuntimeError(f"Tracked checkout files changed: {root.name}; review before acceptance")
    return full


def compose_source(source):
    """Replace exactly the known operator_stop function, not the C runner file."""
    tree = ast.parse(source)
    found = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
             and n.name == "operator_stop"]
    if len(found) != 1:
        raise RuntimeError("Unexpected C runner: operator_stop not unique")
    node = found[0]
    old = ast.get_source_segment(source, node)
    for required in ("host.stop()", 'input("STOP: ")', 'report["local_stop"]',
                     'receipt.requires_reconciliation', 'host.view().approval_proposal'):
        if required not in old:
            raise RuntimeError("Unexpected C STOP callback; inspect this revision first")
    lines = source.splitlines(keepends=True)
    indentation = " " * node.col_offset
    lines[node.lineno-1:node.end_lineno] = [
        indentation + "def operator_stop():\n",
        indentation + "    d_stop_control(host, slots, report, args)\n",
    ]
    return "".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a-root", required=True, type=Path)
    parser.add_argument("--c-root", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--windows-sandbox", action="store_true")
    mode.add_argument("--mock", action="store_true",
                      help="Existing team A software regression only; no native claims")
    parser.add_argument("--scenario", required=True, choices=("stop-before-save", "stop-after-save"))
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--focus-wait", type=float, default=6)
    args = parser.parse_args()
    d = Path.cwd().resolve()
    if not (d / "track_d/live_app_server.py").is_file():
        parser.error("Run inside the D checkout (SkyGlide_Recovery_Test)")
    a, c = args.a_root.resolve(), args.c_root.resolve()
    if args.windows_sandbox and sys.platform != "win32":
        parser.error("Windows required")
    a_sha = checked_checkout(a, EXPECTED_A)
    c_sha = checked_checkout(c, EXPECTED_C)
    runner = c / RUNNER
    raw = runner.read_bytes()
    script = compose_source(raw.decode("utf-8-sig"))
    print("A:", a_sha, "| C:", c_sha, flush=True)
    print("C runner SHA256:", hashlib.sha256(raw).hexdigest(), flush=True)
    print("Only terminal operator_stop is replaced in-memory; A/C checkouts unchanged.", flush=True)
    sys.path.insert(0, str(d))
    # Use the original runner arguments and assertions, not a new execution path.
    sys.argv = [str(runner), "--a-root", str(a), "--c-root", str(c),
                "--windows-sandbox" if args.windows_sandbox else "--mock",
                "--scenario", args.scenario, "--report", str(args.report.resolve()),
                "--focus-wait", str(args.focus_wait)]
    namespace = {"__name__": "__main__", "__file__": str(runner), "d_stop_control": d_stop_control}
    exec(compile(script, str(runner) + " [D STOP acceptance]", "exec"), namespace)


if __name__ == "__main__":
    main()
