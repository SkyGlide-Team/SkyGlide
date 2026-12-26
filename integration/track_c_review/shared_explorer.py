"""Disposable supervised acceptance. Never loads B candidates or a user's directory."""
from argparse import ArgumentParser
from collections import deque
from contextlib import ExitStack, contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory, mkdtemp
from threading import Event, Thread
from time import monotonic, monotonic_ns, sleep

from skyglide import stream
from skyglide.explorer import OPERATIONS, ExplorerAdapter
from skyglide.explorer_runtime_port import ExplorerRuntimePort
from supervised_v04 import SupervisedContract
from track_d import live_app_server as broker
from track_d.approval import approval_decision
from track_d.intent_bridge import TaskSlots
from intelligence import Catalog, RuntimeDriver, SkyGlideBrain
from intelligence.event_host import EventHost
from intelligence.decision_router import DecisionRouter
from intelligence.explorer_review import ExplorerProfile, CREATE, FIND
from intelligence.explorer_session import ExplorerContract, ExplorerSkillProfile, ExplorerWireSession
from intelligence.semantic_stream import ControlRegions, SemanticStream
from intelligence.window_changes import WindowChanges
from intelligence.wire_v03 import stamp

C, A = (Path(os.environ["SKYGLIDE_"+x+"_ROOT"]) for x in ("C", "A"))
SID, TID, WID, SCOPE = "session_001", "task_001", "win_001", "scope_001"
FINAL, ORIGINAL, TARGET = "مجلد المراجعة ٢", "Original draft", "skyglide-lab-notes.txt"


def require(ok, error):
    if not ok:
        raise RuntimeError(error)


@contextmanager
def desktop(root, cap, native, matches):
    if not native:
        from unittest.mock import patch
        from PIL import Image
        from test_explorer import ExplorerBackend
        backend = ExplorerBackend(root)
        backend.results = tuple(matches)
        @contextmanager
        def source(*args, **kwargs):
            im = Image.new("RGB", (800,600), "white")
            im.putpixel((10,10), (0,0,0))
            yield lambda: (im, monotonic_ns())
        with patch.object(stream, "_open_source", source):
            yield 17, ExplorerAdapter(backend, root, cap.scope_id, cap.skill_id, session_id=SID)
        return
    from localdive.perception.win32 import Win32Windows
    from skyglide.windows_explorer import open_explorer
    windows = Win32Windows()
    previous = {w.id for w in windows.windows()}
    os.startfile(root)
    end = monotonic()+12
    while monotonic() < end:
        found = [w for w in windows.windows() if w.id not in previous and
                 (w.title == root.name or w.title.startswith(root.name+" - "))
                 and windows.program(w.pid) == "explorer.exe"]
        if len(found) == 1 and windows.activate(found[0]):
            window = found[0]
            break
        sleep(.2)
    else:
        raise RuntimeError("no unique disposable Explorer window")
    try:
        yield window.id, open_explorer(window.id, root, cap.scope_id, cap.skill_id, session_id=SID)
    finally:
        windows.close(window)


class Controls:
    """Two scoped non-repeating shortcuts. No keystroke capture or focus switch."""
    def __init__(self, control, native):
        self.control, self.native = control, native
        self.ready, self.ended, self.stopped, self.confirm = (Event() for _ in range(4))
        self.armed = self.receipt = None

    def stop(self):
        self.armed = None
        start = monotonic()
        self.receipt = self.control.stop()
        self.ms = round(1000*(monotonic()-start), 2)
        self.stopped.set()

    def pump(self):
        import ctypes
        from ctypes.wintypes import MSG
        api = ctypes.windll.user32
        registered = []
        try:
            for code, key in enumerate("SY",1):
                require(api.RegisterHotKey(None,code,0x4003,ord(key)), "shortcut unavailable")
                registered.append(code)
            self.ready.set()
            msg = MSG()
            while not self.ended.wait(.008):
                while api.PeekMessageW(ctypes.byref(msg), None, 0x312, 0x312, 1):
                    if msg.wParam == 1:
                        self.stop()
                        return
                    armed = self.armed
                    if msg.wParam == 2 and armed is not None and 0 < (msg.time-armed) % 2**32 < 60000:
                        self.armed = None
                        self.confirm.set()
        finally:
            for code in registered:
                api.UnregisterHotKey(None,code)
            if not self.ended.is_set() and not self.stopped.is_set():
                self.stop()

    def __enter__(self):
        if self.native:
            self.thread = Thread(target=self.pump, daemon=True)
            self.thread.start()
            if not self.ready.wait(3) or self.stopped.is_set():
                self.__exit__()
                raise RuntimeError("STOP unavailable")
        return self

    def __exit__(self, *args):
        self.ended.set()
        if self.native:
            self.thread.join(3)

    def request_stop(self):
        if self.native:
            print("Press Ctrl+Alt+S now to STOP", flush=True)
            require(self.stopped.wait(30), "missing STOP")
        else:
            self.stop()
        require(self.receipt["gate_closed"] and not self.receipt["faulted"], "STOP failed")

    def ask(self, action, value, host):
        if not self.native:
            return True
        import ctypes
        self.confirm.clear()
        print("Ctrl+Alt+Y to approve", action["op"], value, action["action_id"],
              "revision",action["intent_revision"],"until",action["expires_at"], flush=True)
        self.armed = ctypes.windll.kernel32.GetTickCount() % 2**32
        try:
            while not self.confirm.wait(.02):
                require(not self.stopped.is_set(), "local STOP")
                if host.view().approval_proposal != action:
                    return False
            return not self.stopped.is_set() and host.view().approval_proposal == action
        finally:
            self.armed = None


def scenario(name, native, base, stack):
    skill = FIND if name in {"search","ambiguous"} else CREATE
    root = Path(mkdtemp(prefix="SkyGlideLab-", dir=None if native else base)).resolve()
    matches = []
    if skill == FIND:
        (root/"Notes").mkdir()
        (root/"Notes"/"skyglide-lab-notes.csv").touch()
        matches = [root/"Notes"/TARGET]
        if name == "ambiguous":
            matches.append(root/TARGET)
        for item in matches:
            item.touch()
    validator = SupervisedContract(C/"integration/bc_handoff/SkyGlide_Contracts_v0.3.json", A,
        session_id=SID, task_id=TID, window_id=WID, scope_ref=SCOPE, skill_id=skill, supervised_test=True)
    contract = ExplorerContract(validator)
    manifest = json.loads((A/"docs/explorer_capabilities.json").read_bytes())
    cap = ExplorerProfile.from_sources(skill, manifest=manifest, operations=OPERATIONS, draft=validator.schema)
    plan = contract.plans[skill]
    fixture = dict(schema_version="0.4", message_type="Skill", session_id=SID,
        timestamp=stamp(datetime.now(timezone.utc)), skill_id=skill, version=1, application="files",
        parameters=[dict(name=cap.parameter,type="string",required=True)], steps=plan["steps"],
        preconditions=plan["preconditions"], expected_effects=plan["expected_effects"], review_status="reviewed",
        evidence=dict(demonstration_id="demo_001",frame_indices=list(range(len(plan["steps"]))),confidence=None))
    profile = ExplorerSkillProfile(contract, fixture, capability=cap)
    print("Supervised synthetic fixture", name, profile.digest, flush=True)
    if native:
        require(input("Type TEST to authorize this disposable lab and window capture: ").strip()=="TEST", "declined")
    routes = deque(maxlen=32)
    brain = SkyGlideBrain(base/"brain.db",decision_router_factory=lambda history:
        DecisionRouter(focus="search", history=history.decision_context, trace=lambda t:routes.append(t.route)))
    profile.register(brain, storage_authorized=True, reviewer="fixture", review_refs=("synthetic",),
                     review_authority=lambda digest,*_: digest == profile.digest)
    task = brain.create_task(task_id=TID, application="files", scope_id=cap.scope_id, window_id=WID)
    slots = TaskSlots(SID,TID,skill)
    hwnd, adapter = stack.enter_context(desktop(root,cap,native,matches))
    bound, seen, observations = None, set(), deque(maxlen=16)
    def approved(action,decision):
        return bound == (action,decision) and not slots.closed
    port = ExplorerRuntimePort(adapter,TID,WID,SCOPE,contract=validator,check_approval=approved)
    stack.callback(port.close)
    starts = []
    authorize = port.authorize_and_start
    def audited_start(action, approval):
        ok = authorize(action, approval)
        if ok:
            starts.append((action["op"],action["intent_revision"]))
        return ok
    port.authorize_and_start = audited_start
    capture, poll = port.capture, port.poll_result
    def read():
        data = capture()
        observations.append(deepcopy(data))
        return data
    def settled():
        pair = poll()
        if pair:
            observations.append(deepcopy(pair[1]))
        return pair
    port.capture, port.poll_result = read, settled
    def commit(revision, plan_revision, ref):
        require(slots.commit(pending,accepted=True) and slots.revision == revision, "slot rejected")
        seen.add(ref)
        port.set_intent(revision,plan_revision,ref,slots.resolve(ref))
    session = ExplorerWireSession(task=task,contract=contract,profile=profile,supervised_test=True,
        catalog=Catalog(C/"evaluation/track_c/fixtures/intent_catalog.v1.json"),
        session_id=SID,window_id=WID,scope_ref=SCOPE,slot_authority=slots.owns,
        evidence_slot_authority=lambda s,t,r:(s,t)==(SID,TID) and r in seen,
        approval_authority=lambda d,a:approved(a,d),local_read=adapter.observe,
        bind_intent=commit,trusted_observation=lambda msg:msg in tuple(observations))
    grant = Event()
    grant.set()
    def allowed(*ids):
        return grant.is_set() and ids==(SID,TID,WID,hwnd)
    controls = ControlRegions(lambda:observations[-1] if observations else None)
    visible = set()
    def regions(frame,previous,cancelled):
        hints = controls(frame,previous,cancelled)
        if not cancelled():
            visible.update(h.label for h in hints)
        return hints
    pipe = SemanticStream(regions,
        labels={op["target"] for spec in manifest["skills"].values() for op in spec["operations"]},
        authorize=lambda s,w:s is session and allowed(s.session_id,s.task_id,s.window_id,w))
    live = stack.enter_context(stream.WindowStream(hwnd,consent=grant.is_set,fps=8))
    changes = WindowChanges(live,native_window=hwnd,grant=allowed,max_age_ms=1000,semantics=pipe)
    host = EventHost(RuntimeDriver(session,port,stop_runtime=port.stop),poll_interval=.02,window_changes=changes)
    stack.callback(grant.clear)
    stack.callback(host.close)
    control = broker.bind_event_host(host,slots=slots)
    stack.callback(setattr,broker,"LOCAL_CONTROL",None)
    keys = stack.enter_context(Controls(control,native))
    pending = None
    def update(value):
        nonlocal pending
        epoch = host.begin_input()
        pending = slots.prepare(update_type="modify" if slots.revision else "new",parameters={cap.parameter:value})
        verdict = host.submit_intent(dict(pending,schema_version="0.4"),input_epoch=epoch)
        require(verdict.decision.status=="accepted_fixture","intent rejected")
    update(TARGET if skill==FIND else ORIGINAL)
    host.start()
    # Ensure capture and semantic processing have actually started.
    ready_until = monotonic()+3
    while (not pipe.accepted or not visible) and not pipe.errors and monotonic()<ready_until and not keys.stopped.is_set():
        sleep(.01)
    require(pipe.accepted and not pipe.errors and (native or visible),"initial semantic capture failed")
    end = monotonic()+120
    approvals, corrected = [], False
    while monotonic()<end:
        view = host.view()
        require(not view.faulted and view.status!="cancelled" and not keys.stopped.is_set(), "unexpected stop")
        action = view.approval_proposal
        if skill==FIND:
            proof = adapter.observe()
            # UIA reads can outlast a planning cycle. Recheck the current view.
            view = host.view()
            require(not view.faulted and view.status!="cancelled" and not keys.stopped.is_set(),
                    "stop during UIA read")
            if (proof.search_query_entered and proof.disk_exact_count==proof.search_exact_count==len(matches)):
                if (name,view.status) in {("ambiguous","no_plan"), ("search","succeeded")}:
                    break
                if not view.requires_reconciliation and view.status in {"no_plan", "action_pending", "budget_exhausted"}:
                    host.request_refresh()
            sleep(.15)
            continue
        if view.status=="succeeded":
            break
        if not action:
            sleep(.02)
            continue
        op = action["op"]
        if (name,op) in {("stop-before-create","choose_new_folder"),("stop-after-create","fill_folder_name")}:
            break
        require(name=="correction" or op=="choose_new_folder", "unexpected approval")
        if op=="confirm_folder_name" and not corrected:
            update(FINAL)
            require(not host.approve(approval_decision(action,approved=True)),"stale decision accepted")
            corrected = True
            continue
        if not keys.ask(action,slots.current_value(cap.parameter),host):
            if not keys.stopped.is_set():
                host.request_refresh()
            continue
        decision = approval_decision(action,approved=True)
        bound = (deepcopy(action),deepcopy(decision))
        if host.approve(decision):
            approvals.append(op)
        else:
            host.request_refresh()
    else:
        raise TimeoutError("no stable outcome")
    keys.request_stop()
    require(slots.closed and not host.view().requires_reconciliation, "unreconciled")
    state = session.state()
    expected = {"correction":"completed","stop-after-create":"partial_creation",
                "stop-before-create":"cancelled","search":"completed","ambiguous":"cancelled"}[name]
    require(state["status"]==expected,"unverified outcome "+state["status"])
    folders = [p for p in root.iterdir() if p.is_dir()]
    if skill==CREATE:
        require(len(folders)==int(name!="stop-before-create") and not (root/ORIGINAL).exists(), "disk effect")
        require((root/FINAL).is_dir()==corrected==(name=="correction"), "incorrect rename")
    else:
        require(not approvals and len(list(root.rglob(TARGET)))==len(matches), "search effect")
        require(name=="ambiguous" or state["total_steps"]==2, "unexpected Enter")
    require(host.close() and changes.frames and pipe.accepted and not pipe.errors,"stream or close failed")
    # Audit port acceptance, not just approvals shown. No optional Enter is
    # needed in these two search labs. A refused/stale proposal cannot count.
    create = [("open_new_menu",1),("choose_new_folder",1)]
    expected_starts = {
        "stop-before-create": create[:1],
        "stop-after-create": create,
        "correction": create+[("fill_folder_name",1),("fill_folder_name",2),("confirm_folder_name",2)],
        "search": [("focus_search",1),("type_filename",1)],
        "ambiguous": [("focus_search",1),("type_filename",1)],
    }
    require(starts==expected_starts[name],"unexpected operation or revision")
    return dict(port_starts=starts,state=state["status"],stop_ms=keys.ms,gate_closed=True,approvals=approvals,
        stale_rejected=corrected,frames=changes.frames,semantic_samples=pipe.accepted,
        routes=list(routes), distinct_region_labels=len(visible), visual_refreshes=changes.refreshes,coalesced=pipe.coalesced,exact_files=len(matches),
        folders=len(folders),passed=True)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--native",action="store_true")
    parser.add_argument("--report",type=Path,required=True)
    args = parser.parse_args()
    require(not args.native or sys.platform=="win32","Windows required")
    data = dict(native=args.native, cases={},passed=False)
    try:
        for case in ("stop-before-create","stop-after-create","correction","search","ambiguous"):
            data["stage"] = case
            with TemporaryDirectory() as tmp, ExitStack() as stack:
                data["cases"][case] = scenario(case,args.native,Path(tmp),stack)
        data["passed"] = True
    except Exception as exc:
        data["failure_class"] = type(exc).__name__
        # Never include arbitrary exception text, native titles or paths.
        if str(exc) in {"unexpected operation or revision","no stable outcome","unexpected stop",
                        "stop during UIA read","explorer_window_not_in_foreground",
                        "no unique disposable Explorer window","initial semantic capture failed"}:
            data["reason"] = str(exc)
        raise
    finally:
        args.report.write_text(json.dumps(data,indent=2),encoding="utf8")
