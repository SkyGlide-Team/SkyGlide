"""Supervised A–C EventHost acceptance, fixed v0.3 fixture with optional D controls and no LLM.
Only EventHost drives the RuntimeDriver; native input requires explicit approval.
"""
import argparse
from dataclasses import asdict
from threading import Event, current_thread
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import subprocess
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

    def submit(self, host, runtime, binding_ready, name):
        require(isinstance(name, str) and name.strip() and not any(ord(c) < 32 for c in name),
                "Invalid test folder name")
        require(name not in self.active.values(), "No-op modification")
        binding_ready.clear()
        epoch = host.begin_input()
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
            receipt = host.submit_intent(event, input_epoch=epoch)
            require(receipt.decision.status == "accepted_fixture",
                    f"C rejected input: {receipt.decision.status}")
            snap = host.view()
            self.active = dict(self.staged)
            self.evidence.update(self.active)
            self.revision = snap.intent_revision
            # The new intent invalidates the previous observation. The worker
            # must not capture its replacement until A has the new binding.
            runtime.set_intent(snap.intent_revision, snap.plan_revision, ref, name)
            binding_ready.set()
            return event
        except BaseException:
            host.stop()
            raise
        finally:
            self.staged.clear()


def foreground_hwnd():
    import ctypes
    from ctypes import wintypes
    api = ctypes.windll.user32
    api.GetForegroundWindow.restype = wintypes.HWND
    return int(api.GetForegroundWindow() or 0)



class MacSandbox:
    """Own a new Chrome process and profile; never authorize existing Chrome."""

    def __init__(self):
        self.process = None
        self.profile = None
        self.window_id = None

    def launch(self):
        chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        require(chrome.is_file(), "Install Google Chrome in /Applications first")
        from ApplicationServices import AXIsProcessTrusted
        require(AXIsProcessTrusted(), "Grant Accessibility to the trusted terminal/Python host first")
        self.profile = Path(tempfile.mkdtemp(prefix="skyglide-ac-chrome-"))
        self.process = subprocess.Popen(
            [str(chrome), f"--user-data-dir={self.profile}", "--no-first-run",
             "--no-default-browser-check", "--disable-sync", "--disable-background-networking",
             "--force-renderer-accessibility", "--lang=en-US", "--new-window",
             "chrome://bookmarks/"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        print("Disposable Chrome profile:", self.profile, flush=True)
        print("Select Bookmarks bar in the NEW Chrome window; keep it foreground.", flush=True)
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            require(self.process.poll() is None, "Isolated Chrome process exited")
            current = self.foreground()
            if current is not None:
                self.window_id = current
                return current
            time.sleep(.25)
        raise RuntimeError("Could not find foreground window of the isolated Chrome process")

    def foreground(self):
        from localdive.perception.macos import MacWindows
        require(self.process is not None and self.process.poll() is None,
                "Isolated Chrome process is no longer alive")
        windows = [w for w, _ in MacWindows().read()
                   if w.focused and w.pid == self.process.pid and
                   w.app.casefold() == "google chrome"]
        return windows[0].id if len(windows) == 1 else None

    def file_counts(self, revised, original, expected, timeout=15):
        # Independent of both the planner's facts and A's AX read. Chrome
        # may delay its atomic Bookmarks file writes, so wait for persistence.
        deadline = time.monotonic() + timeout
        last = None
        while time.monotonic() < deadline:
            try:
                last = bookmark_file_counts(self.profile / "Default" / "Bookmarks",
                                            revised, original)
                if last == expected:
                    return last
            except (FileNotFoundError, json.JSONDecodeError):
                pass
            time.sleep(.25)
        raise RuntimeError(f"Independent Chrome Bookmarks file mismatch/missing: {last!r}")


def bookmark_file_counts(path, revised, original):
    """Only exact direct-child folders under Bookmarks bar count as evidence."""
    data = json.loads(path.read_text(encoding="utf-8"))
    bar = data["roots"]["bookmark_bar"]
    require(bar.get("type") == "folder" and isinstance(bar.get("children"), list),
            "Unexpected Chrome bookmark root")
    names = [node.get("name") for node in bar["children"] if node.get("type") == "folder"]
    return names.count(revised), names.count(original)


def main(*, software_profile=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a-root", type=Path, required=True)
    parser.add_argument("--c-root", type=Path, required=True)
    parser.add_argument("--d-root", type=Path, help="Use pinned D TaskSlots and LocalControl")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--mock", action="store_true")
    mode.add_argument("--windows-sandbox", action="store_true")
    mode.add_argument("--macos-sandbox", action="store_true")
    parser.add_argument("--scenario", choices=("correction","stop-before-save","stop-after-save"),
                        default="correction")
    parser.add_argument("--report", type=Path, default=Path("ac_event_host_result.json"))
    parser.add_argument("--focus-wait", type=float, default=4.0)
    args = parser.parse_args()
    a, c = args.a_root.resolve(), args.c_root.resolve()
    verify_paths(a, c)
    require(software_profile is None or args.mock, "Synthetic compiler inputs require mock mode")
    require(not args.windows_sandbox or sys.platform == "win32", "Windows required")
    require(not args.macos_sandbox or sys.platform == "darwin", "macOS required")
    require(1 <= args.focus_wait <= 8, "Focus wait must be 1–8 seconds")
    sys.path[:0] = [str(a), str(c)]
    from intelligence import SkyGlideBrain, Catalog, WireContract, SkillProfile, WireSession, RuntimeDriver
    from intelligence.event_host import EventHost
    from intelligence.decision_router import DecisionRouter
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
    hwnd, backend, mac = None, None, None
    sid, tid, wid = ident("session"), ident("task"), ident("win")
    if args.d_root:
        sys.path.insert(0, str(args.d_root.resolve()))
        from d_acceptance import Slots, supervised_stop
        slots = Slots(sid, tid)
    else:
        slots = LocalTextSlots(sid, tid)
    report = {"mode": "mock" if args.mock else ("macos_sandbox" if args.macos_sandbox else "windows_sandbox"), "synthetic_test_inputs": True,
              "skill_source": "existing pre_save_correction fixture; not video-derived",
              "contract_sha256": contract.digest, "events": [], "passed": False,
              "llm_inference": False, "d_integration": bool(args.d_root), "approved_test_skill": profile.digest,
              "scenario": args.scenario, "synthetic_original_name": original, "synthetic_corrected_name": revised, "scheduler": "EventHost", "router": "instant_symbolic", "router_traces": [],
              "host_history": [], "old_approval_held_not_submitted": True}
    port = None
    driver = None
    host = None
    binding_ready = Event()
    db_dir = tempfile.TemporaryDirectory(prefix="skyglide-ac-")
    try:
        if args.mock:
            sys.path.insert(0, str(a / "tests"))
            from test_runtime import MockBookmarks
            backend = MockBookmarks()
        else:
            print("Use a disposable Chrome test profile, English Bookmark Manager (chrome://bookmarks),")
            print("with Bookmarks bar selected. Do not use real company or personal bookmarks.")
            print("The test creates at most one synthetic folder after separate explicit approval.")
            print("Reviewed test skill:", json.dumps(skill["steps"], ensure_ascii=False))
            require(input("Type TEST to authorize this isolated acceptance run: ").strip() == "TEST",
                    "Operator did not authorize test")
            if args.macos_sandbox:
                require((a / "skyglide/desktop.py").is_file(), "Track A native macOS backend required")
                mac = MacSandbox()
                hwnd = mac.launch()
                report["disposable_profile"] = str(mac.profile)
                print("Keep the new Bookmarks bar selected.", flush=True)
                time.sleep(args.focus_wait)
                require(mac.foreground() == hwnd, "Isolated Chrome window lost foreground")
            else:
                print(f"Switch to the approved Chrome window within {args.focus_wait:.0f}s.", flush=True)
                time.sleep(args.focus_wait)
                hwnd = foreground_hwnd()
            if (a / "skyglide/desktop.py").is_file():
                from skyglide.desktop import open_bookmarks
                backend = open_bookmarks(hwnd)
            else:
                from skyglide.windows import WindowsBookmarks, CHROME_BOOKMARKS
                backend = WindowsBookmarks(hwnd, CHROME_BOOKMARKS)

        initial = backend.read()
        require(initial.bar_selected and original not in initial.folder_names and revised not in initial.folder_names,
                "Start on Bookmarks bar; both test names must be absent")
        brain = SkyGlideBrain(Path(db_dir.name) / "brain.sqlite",
            decision_router_factory=lambda history: DecisionRouter(
                history=history.decision_context,
                trace=lambda trace: report["router_traces"].append(asdict(trace))))
        if software_profile is not None:
            profile = software_profile(brain, contract, skill, a)
            report["skill_source"] = "authored compiler fixture linked to reviewed wire profile"
            report["compiled"] = True
        local_review = ("supervised-acceptance-fixture",)
        profile.register(brain, storage_authorized=True, reviewer="local-acceptance-operator",
                         review_refs=local_review,
                         review_authority=lambda digest, reviewer, refs:
                         digest == profile.digest and reviewer == "local-acceptance-operator" and refs == local_review)
        task = brain.create_task(task_id=tid, application="browser", scope_id=profile.scope_id, window_id=wid)
        runtime = FolderRuntime(backend, sid, wid, tid)
        port = RuntimePort(runtime)
        observations = {}
        approved = {}
        raw_capture, raw_poll, raw_start = port.capture, port.poll_result, port.authorize_and_start
        def attest(obs):
            observations[obs["observation_id"]] = deepcopy(obs)
            return obs
        def capture():
            # No raw slot values are exposed to C. A must be bound before
            # the first observation of the accepted revision can be captured.
            require(binding_ready.wait(8), "Local intent binding not ready")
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
               "op":action["op"], "revision":action["intent_revision"], "started":started,
               "thread":current_thread().name})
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
        host = EventHost(driver, poll_interval=.025)
        host.start()

        def next_save_or_done():
            deadline = time.monotonic() + 35
            while time.monotonic() < deadline:
                view = host.view()
                require(not view.faulted, "EventHost worker faulted")
                if view.status == "succeeded":
                    return None
                if view.approval_proposal:
                    require(view.approval_proposal["op"] == "save", "Unexpected approval request")
                    return view.approval_proposal
                if view.status in {"no_plan", "budget_exhausted", "needs_review", "cancelled", "blocked"}:
                    raise RuntimeError(f"Host stopped: {view.status}")
                # Observe only. EventHost owns tick, refresh and settlement.
                time.sleep(.025)
            raise TimeoutError(f"Timed out waiting for EventHost: {host.view().status}")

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
                current = mac.foreground() if mac is not None else foreground_hwnd()
                require(current == hwnd, "Approved window is not foreground; stopping")

        print("Initial task:", original, flush=True)
        slots.submit(host, runtime, binding_ready, original)
        old = next_save_or_done()
        require(old is not None, "No pending old Save")
        if not args.mock:
            print("Switch to terminal now. This approval is HELD for stale-revision test only, never dispatched.")
            require(input("Type HOLD to stage old approval, or anything else to stop: ").strip()=="HOLD",
                    "Old approval not confirmed")
        stale = decision(old)
        # An EventHost can dispatch immediately after approve(). Never submit
        # the held approval before correction: it is intentionally staged only.
        print("Correcting task to:", revised, flush=True)
        focus_again()
        slots.submit(host, runtime, binding_ready, revised)
        require(not host.approve(stale), "Old approval unexpectedly accepted")
        # Verify stale dispatch is rejected via the same C gate without calling
        # A. This negative assertion is not an execution loop or native start.
        def must_not_start(*_):
            raise RuntimeError("BUG: stale action reached runtime")
        require(not session.dispatch(old, authorize_and_start=must_not_start), "Old action unexpectedly dispatched")
        report["events"].append({"type":"stale_rejected", "approval":True, "action":True,
                                 "old_intent_revision":old["intent_revision"]})
        fresh = next_save_or_done()
        require(fresh is not None and fresh["intent_revision"] > old["intent_revision"] and
                fresh["action_id"] != old["action_id"], "No new Save under corrected revision")
        def save_starts():
            return sum(e.get("type")=="start" and e.get("op")=="save" and e.get("started") is True
                       for e in report["events"])

        def artifact_counts():
            end = backend.read()
            return end.folder_names.count(revised), end.folder_names.count(original)

        def operator_stop():
            if args.d_root:
                return supervised_stop(host, slots, report, args)
            # Trusted local acceptance control; D's UI will call the same
            # EventHost method, never route emergency stop through an LLM.
            if not args.mock:
                print("Switch to terminal. Type STOP to trigger the local control.")
                require(input("STOP: ").strip()=="STOP", "STOP not confirmed")
            receipt = host.stop()
            report["local_stop"] = asdict(receipt)
            report["status_after_stop"] = host.view().status
            require(receipt.gate_closed and not receipt.requires_reconciliation,
                    "Expected settled STOP; preserve any in-flight effect for reconciliation")
            require(host.view().approval_proposal is None, "Approval survived STOP")

        if args.scenario == "stop-before-save":
            # Deliberately never submit the new approval before STOP.
            saved_decision = decision(fresh)
            operator_stop()
            require(not host.approve(saved_decision), "Pending approval accepted after STOP")
            require(not session.dispatch(fresh, authorize_and_start=must_not_start),
                    "Pending action dispatched after STOP")
            report["approval_rejected_after_stop"] = True
            report["action_rejected_after_stop"] = True
            focus_again()
            new_count, old_count = artifact_counts()
            saves = save_starts()
            state = session.state()
            require(state and state["status"]=="cancelled", "STOP did not cancel pending task")
            require(new_count==0 and old_count==0 and saves==0, "STOP before Save failed")
        else:
            if not args.mock:
                print("Switch to terminal. Review final name:", revised)
                require(input("Type SAVE to commit only the corrected test folder: ").strip()=="SAVE",
                        "Final save approval refused")
            focus_again()
            fresh_decision = decision(fresh)
            require(host.approve(fresh_decision), "New approval expired or rejected")
            require(next_save_or_done() is None, "Unexpected extra Save proposal")
            state = session.state()
            require(state and state["status"]=="completed", "C did not report completion")
            new_count, old_count = artifact_counts()
            saves = save_starts()
            require(new_count==1 and old_count==0 and saves==1,
                    "Independent artifact/count oracle failed")
            if args.scenario == "stop-after-save":
                report["verified_before_stop"] = {
                    "task_status":state["status"], "new_folder_count":new_count,
                    "old_folder_count":old_count, "actual_save_starts":saves}
                operator_stop()
                require(not host.approve(fresh_decision), "Consumed approval accepted after STOP")
                require(not session.dispatch(fresh, authorize_and_start=must_not_start),
                        "Consumed action dispatched after STOP")
                report["approval_rejected_after_stop"] = True
                report["action_rejected_after_stop"] = True
                focus_again()
                new_count, old_count = artifact_counts()
                saves = save_starts()
                require(new_count==1 and old_count==0 and saves==1, "STOP lost or repeated committed effect")
                # A post-commit STOP may mark the execution gate cancelled.
                # Keep the verified effect and completed-before-STOP state.
                report["wire_status_after_stop"] = session.state()["status"]
        if mac is not None:
            # Verified by Chrome's native UI AND independent persisted data.
            file_new, file_old = mac.file_counts(revised, original, (new_count, old_count))
            report["chrome_file_oracle"] = {"new_folder_count": file_new, "old_folder_count": file_old}
        report.update(new_folder_count=new_count, old_folder_count=old_count, actual_save_starts=saves,
                      final_task_status=state["status"])
        require(report["router_traces"], "Router was not used")
        require(all(e["thread"] == "skyglide-c-task" for e in report["events"]
                    if e["type"]=="start"), "Action start outside EventHost worker")
        report["passed"] = True
        print("PASS:", report["mode"], args.scenario,
              "old=",old_count,"new=",new_count,"Save starts=",saves)
    except BaseException as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        if host is not None:
            try:
                receipt = host.stop()
                report["stop_requires_reconciliation"] = receipt.requires_reconciliation
            except Exception:
                report["unreconciled"] = True
        print("FAIL:", report["error"], file=sys.stderr)
    finally:
        if host is not None:
            # Close gate before releasing the slot barrier; do not manually tick.
            try:
                host.stop()
                binding_ready.set()
                settled=host.close(timeout=5)
                report["host_closed_cleanly"]=settled
                report["unreconciled"]=not settled
                report["host_history"]=[asdict(e) for e in host.history.recall(limit=128)]
                if not settled:
                    report["passed"]=False
                    report["error"]="EventHost did not close/reconcile; do not retry Save"
            except Exception as exc:
                report["passed"]=False
                report["unreconciled"]=True
                report["error"]=f"Host cleanup: {type(exc).__name__}"
        if args.d_root:
            slots.actual.close()
        if port is not None:
            port.close()
        if hasattr(backend, "close"):
            backend.close()
        if mac is not None and mac.profile is not None:
            report["disposable_profile"] = str(mac.profile)
            print("Close the isolated Chrome window manually after reviewing the report. "
                  "Profile retained for evidence:", mac.profile, flush=True)
        try:
            db_dir.cleanup()
        except PermissionError:
            report["warning"] = "Windows temporary SQLite cleanup failed; no task values were persisted."
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2),encoding="utf-8")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
