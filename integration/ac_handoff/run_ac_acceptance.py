"""Supervised A–C bookmark acceptance; fixed v0.3 test profile, not production.
Mock reproduces integration locally; Windows uses the real A backend in a
disposable Chrome profile, with local operator approval. No D or LLM inference.
"""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile
import time
from uuid import uuid4


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def stamp():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ident(prefix):
    return prefix + "_" + uuid4().hex[:20]


def verify_paths(a, c):
    for path in [a / "skyglide/runtime_port.py", c / "intelligence/runtime_driver.py",
                 c / "tests/track_c/fixtures/pre_save_correction.json"]:
        if not path.is_file():
            raise FileNotFoundError(path)


class LocalTextSlots:
    """Acceptance-only, local trusted text adapter.
    Stage handles for validation, commit only upon C's acceptance.
    Dispatch authority is current handles; old handles are evidence-only.
    """
    def __init__(self, session_id, task_id):
        self.sid, self.tid = session_id, task_id
        self.active, self.staged, self.evidence = {}, {}, {}
        self.revision = 0

    def owns(self, sid, tid, ref):
        return (sid, tid) == (self.sid, self.tid) and (ref in self.active or ref in self.staged)

    def owns_evidence(self, sid, tid, ref):
        return (sid, tid) == (self.sid, self.tid) and ref in self.evidence

    def submit(self, driver, runtime, name):
        require(isinstance(name, str) and name.strip() and not any(ord(c) < 32 for c in name),
                "Invalid test folder name")
        require(name not in self.active.values(), "No-op modification")
        epoch = driver.begin_input()
        ref = ident("slot")
        # v0.3 slot pattern allows hexadecimal, no raw literal in C.
        self.staged = {ref: name}
        event = dict(schema_version="0.3", message_type="IntentUpdate",
                     session_id=self.sid, task_id=self.tid, timestamp=stamp(),
                     intent_id=ident("intent"), update_type="new" if not self.revision else "modify",
                     base_intent_revision=self.revision, source="text", language="ar-SA",
                     skill_id="bookmarks.create_folder", parameters={"folder_name": ref},
                     references=None, confidence=None)
        try:
            receipt = driver.submit_intent(event, input_epoch=epoch)
            require(receipt.decision.status == "accepted_fixture",
                    f"C rejected input: {receipt.decision.status}")
            snap = driver.session.snapshot()
            self.active = dict(self.staged)
            self.evidence.update(self.active)
            self.revision = snap.intent_revision
            # Do not call tick until both C and A hold the same accepted revision.
            runtime.set_intent(snap.intent_revision, snap.plan_revision, ref, name)
            return event
        finally:
            self.staged.clear()


def foreground_hwnd():
    import ctypes
    from ctypes import wintypes
    api = ctypes.windll.user32
    api.GetForegroundWindow.restype = wintypes.HWND
    return int(api.GetForegroundWindow() or 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a-root", type=Path, required=True)
    parser.add_argument("--c-root", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--mock", action="store_true")
    mode.add_argument("--windows-sandbox", action="store_true")
    parser.add_argument("--report", type=Path, default=Path("ac_acceptance_result.json"))
    parser.add_argument("--focus-wait", type=float, default=4.0)
    args = parser.parse_args()
    a, c = args.a_root.resolve(), args.c_root.resolve()
    verify_paths(a, c)
    require(not args.windows_sandbox or sys.platform == "win32", "Windows required")
    require(1 <= args.focus_wait <= 8, "Focus wait must be 1–8 seconds")
    sys.path[:0] = [str(a), str(c)]
    from intelligence import SkyGlideBrain, Catalog, WireContract, SkillProfile, WireSession, RuntimeDriver
    from skyglide.runtime import FolderRuntime
    from skyglide.runtime_port import RuntimePort
    fixture = c / "tests/track_c/fixtures"
    contract_path = fixture / "SkyGlide_Contracts_v0.3.json"
    contract = WireContract(contract_path)
    require(json.loads(contract_path.read_text(encoding="utf-8")) ==
            json.loads((a / "skyglide/SkyGlide_Contracts_v0.3.json").read_text(encoding="utf-8")),
            "A/C contract mismatch")
    skill = next(x for x in json.loads((fixture / "pre_save_correction.json").read_text(encoding="utf-8"))
                 if x["message_type"] == "Skill")
    profile = SkillProfile(contract, skill, scope_id="sandbox")
    cat = Catalog(c / "evaluation/track_c/fixtures/intent_catalog.v1.json")
    suffix = uuid4().hex[:6]
    original, revised = f"دراستي_{suffix}", f"مصادري_{suffix}"
    hwnd = None
    if args.mock:
        sys.path.insert(0, str(a / "tests"))
        from test_runtime import MockBookmarks
        backend = MockBookmarks()
    else:
        print("Use a disposable Chrome test profile, English Bookmark Manager (chrome://bookmarks),")
        print("with Bookmarks bar selected. Do not use real company or personal bookmarks.")
        print("The test creates exactly one synthetic folder after separate explicit approval.")
        print("Reviewed test skill:", json.dumps(skill["steps"], ensure_ascii=False))
        require(input("Type TEST to authorize this isolated acceptance run: ").strip() == "TEST",
                "Operator did not authorize test")
        print(f"Switch to the approved Chrome window within {args.focus_wait:.0f}s.", flush=True)
        time.sleep(args.focus_wait)
        hwnd = foreground_hwnd()
        if (a / "skyglide/desktop.py").is_file():
            from skyglide.desktop import open_bookmarks
            backend = open_bookmarks(hwnd)
        else:
            from skyglide.windows import WindowsBookmarks, CHROME_BOOKMARKS
            backend = WindowsBookmarks(hwnd, CHROME_BOOKMARKS)

    sid, tid, wid = ident("session"), ident("task"), ident("win")
    slots = LocalTextSlots(sid, tid)
    report = {"mode": "mock" if args.mock else "windows_sandbox", "synthetic_test_inputs": True,
              "skill_source": "existing pre_save_correction fixture; not video-derived",
              "contract_sha256": contract.digest, "events": [], "passed": False,
              "llm_inference": False, "d_integration": False, "approved_test_skill": profile.digest}
    port = None
    driver = None
    db_dir = tempfile.TemporaryDirectory(prefix="skyglide-ac-")
    try:
        initial = backend.read()
        require(initial.bar_selected and original not in initial.folder_names and revised not in initial.folder_names,
                "Start on Bookmarks bar; both test names must be absent")
        brain = SkyGlideBrain(Path(db_dir.name) / "brain.sqlite")
        local_review = ("supervised-acceptance-fixture",)
        profile.register(brain, storage_authorized=True, reviewer="local-acceptance-operator",
                         review_refs=local_review,
                         review_authority=lambda digest, reviewer, refs:
                         digest == profile.digest and reviewer == "local-acceptance-operator" and refs == local_review)
        task = brain.create_task(task_id=tid, application="browser", scope_id="sandbox", window_id=wid)
        runtime = FolderRuntime(backend, sid, wid, tid)
        port = RuntimePort(runtime)
        observations = {}
        approved = {}
        raw_capture, raw_poll, raw_start = port.capture, port.poll_result, port.authorize_and_start
        def attest(obs):
            observations[obs["observation_id"]] = deepcopy(obs)
            return obs
        def capture():
            return attest(raw_capture())
        def poll():
            settled = raw_poll()
            if settled:
                result, obs = settled
                attest(obs)
                report["events"].append({"type":"settlement", "action_id":result["action_id"],
                   "status":result["status"], "observation_id":obs["observation_id"],
                   "predicates":[f["predicate"] for f in obs["facts"]]})
            return settled
        def start(action, approval):
            started = raw_start(action, approval)
            report["events"].append({"type":"start", "action_id":action["action_id"],
               "op":action["op"], "revision":action["intent_revision"], "started":started})
            print("A start:", action["op"], "revision:", action["intent_revision"], "started:", started, flush=True)
            return started
        port.capture, port.poll_result, port.authorize_and_start = capture, poll, start
        session = WireSession(task, contract=contract, catalog=cat, profile=profile,
                 session_id=sid, window_id=wid,
                 trusted_observation=lambda obs: observations.get(obs["observation_id"]) == obs,
                 slot_authority=slots.owns, evidence_slot_authority=slots.owns_evidence,
                 approval_authority=lambda decision, proposal:
                     approved.get(proposal["action_id"]) == decision)
        driver = RuntimeDriver(session, port)

        def next_save_or_done():
            deadline = time.monotonic() + 35
            while time.monotonic() < deadline:
                tick = driver.tick()
                if tick.status == "succeeded":
                    return None
                if tick.proposal and tick.status == "approval_or_refresh_required":
                    require(tick.proposal["op"] == "save", "Unexpected approval request")
                    return tick.proposal
                if tick.status in {"no_plan", "budget_exhausted", "needs_review", "runtime_refused", "cancelled", "blocked"}:
                    raise RuntimeError(f"Planner stopped: {tick.status}")
                if tick.status == "observation_refresh_required":
                    driver.refresh()
                time.sleep(.025)
            raise TimeoutError("Timed out waiting for a planner outcome")

        def decision(action):
            result = {key:action[key] for key in ("schema_version","session_id","task_id",
                "intent_revision","plan_revision","action_id","observation_id","approval_id")}
            result.update(message_type="ApprovalDecision", decision="approved", timestamp=stamp())
            approved[action["action_id"]] = deepcopy(result)
            return result

        def focus_again():
            if not args.mock:
                print(f"Return to the SAME Chrome window within {args.focus_wait:.0f}s.", flush=True)
                time.sleep(args.focus_wait)
                require(foreground_hwnd() == hwnd, "Approved window is not foreground; stopping")

        print("Initial task:", original, flush=True)
        slots.submit(driver, runtime, original)
        old = next_save_or_done()
        require(old is not None, "No pending old Save")
        if not args.mock:
            print("Switch to terminal now. This approval is HELD for stale-revision test only, never dispatched.")
            require(input("Type HOLD to stage old approval, or anything else to stop: ").strip()=="HOLD",
                    "Old approval not confirmed")
        stale = decision(old)
        require(session.approve(stale), "Old approval expired or rejected; restart with a fresh sandbox")
        # Do not tick between the held approval and the correction.
        print("Correcting task to:", revised, flush=True)
        slots.submit(driver, runtime, revised)
        require(not session.approve(stale), "Old approval unexpectedly accepted")
        def must_not_start(*_):
            raise RuntimeError("BUG: stale action reached runtime")
        require(not session.dispatch(old, authorize_and_start=must_not_start), "Old action unexpectedly dispatched")
        report["events"].append({"type":"stale_rejected", "approval":True, "action":True,
                                 "old_intent_revision":old["intent_revision"]})
        focus_again()
        fresh = next_save_or_done()
        require(fresh is not None and fresh["intent_revision"] > old["intent_revision"] and
                fresh["action_id"] != old["action_id"], "No new Save under corrected revision")
        if not args.mock:
            print("Switch to terminal. Review final name:", revised)
            require(input("Type SAVE to commit only the corrected test folder: ").strip()=="SAVE",
                    "Final save approval refused")
        require(session.approve(decision(fresh)), "New approval expired or rejected")
        focus_again()
        require(next_save_or_done() is None, "Unexpected extra Save proposal")
        state = session.state()
        require(state and state["status"]=="completed", "C did not report completion")
        end = backend.read()
        new_count, old_count = end.folder_names.count(revised), end.folder_names.count(original)
        saves = sum(e.get("type")=="start" and e.get("op")=="save" and e.get("started") is True
                    for e in report["events"])
        report.update(new_folder_count=new_count, old_folder_count=old_count, actual_save_starts=saves,
                      final_task_status=state["status"])
        require(new_count==1 and old_count==0 and saves==1, "Independent artifact/count oracle failed")
        report["passed"] = True
        print("PASS:", report["mode"], "old=0, new=1, exactly one Save")
    except BaseException as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        if driver is not None:
            try:
                receipt = driver.stop()
                report["stop_requires_reconciliation"] = receipt.requires_reconciliation
                # No retry, no rollover. If in-flight, attempt to reconcile only
                # while the selected window is still valid and foreground.
                deadline = time.monotonic()+3
                while driver.session.in_flight_identity() and time.monotonic()<deadline:
                    driver.tick()
                    time.sleep(.05)
                report["unreconciled"] = bool(driver.session.in_flight_identity())
            except Exception:
                report["unreconciled"] = True
        print("FAIL:", report["error"], file=sys.stderr)
    finally:
        if port is not None:
            port.close()
        if hasattr(backend, "close"):
            backend.close()
        try:
            db_dir.cleanup()
        except PermissionError:
            report["warning"] = "Windows temporary SQLite cleanup failed; no task values were persisted."
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2),encoding="utf-8")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
