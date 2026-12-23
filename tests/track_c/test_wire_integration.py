"""Independent stateful contract tests, never claimed as desktop/model scores."""
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from copy import deepcopy

from intelligence import SkyGlideBrain, Catalog, WireContract, SkillProfile, WireSession
from intelligence.wire_v03 import stamp, fact_key
from intelligence.models import ActionTemplate, Condition, Effect, EvidenceFact, Transition, WorldState
from intelligence.planner import plan

FIX=Path(__file__).parent/"fixtures"
CAT=Path(__file__).resolve().parents[2]/"evaluation/track_c/fixtures/intent_catalog.v1.json"
CONTRACT=WireContract(FIX/"SkyGlide_Contracts_v0.3.json")


def load(kind):
    return json.loads((FIX/f"{kind}.json").read_text())


class Clock:
    def __init__(self): self.now=datetime(2026,12,23,12,tzinfo=timezone.utc)
    def __call__(self): return self.now
    def tick(self,seconds=1): self.now+=timedelta(seconds=seconds)


class Environment:
    """Independent task state, explicit UI semantics, not a recorded trace.
    The ground truth artifact has literal values; C sees opaque slots only.
    This is a software environment, not Chromium or OS computer use.
    """
    def __init__(self,skill_id,clock,start="bar"):
        self.skill_id,self.clock,self.stage=skill_id,clock,start
        self.name,self.url=None,None
        self.artifacts=[]
        self.serial=0
        self.history=[]
        self.disabled=set()
        self.duplicate=set()
        self.hide=set()
        self.fault=None
        self.slots={"slot_001":"المشاريع","slot_002":"المشروع الجديد","slot_003":"https://example.invalid/a",
                    "slot_004":"https://example.invalid/b","slot_005":"دراسة"}
        self.active=set(self.slots)
        self.roles=CONTRACT.roles
        self.param="folder_name" if skill_id.endswith("create_folder") else "bookmark_name"

    def visible(self):
        if self.skill_id.endswith(".search"): return ["search_input"]
        if self.stage=="bar":return ["organize"]
        if self.stage=="menu":return ["add_folder" if self.param=="folder_name" else "add_bookmark"]
        if self.stage=="dialog":
            return ["name_input","save"] if self.param=="folder_name" else ["name_input","url_input","save"]
        return []

    def observe(self):
        self.serial+=1
        oid=f"obs_{self.serial:03x}"
        elements=[]
        for c in self.visible():
            if c in self.hide: continue
            for _ in range(2 if c in self.duplicate else 1):
                n=len(elements)+1
                elements.append(dict(element_id=f"el_{self.serial:03x}{n:x}",control_id=c,
                    role=self.roles[c],bbox=[10*n,20,10*n+8,40],enabled=c not in self.disabled,confidence=1))
        conditions=["target_bookmark_exists"] if self.skill_id.endswith(".search") else (
            ["bookmarks_bar_selected"] if self.stage=="bar" else [])
        facts=[]
        def fact(predicate,**args):facts.append(dict(predicate=predicate,arguments=args))
        if self.stage=="menu":fact("menu_visible")
        if self.stage=="dialog":
            fact("folder_dialog_visible" if self.param=="folder_name" else "bookmark_dialog_visible")
            if self.name: fact("name_entered",**{self.param:self.name})
            if self.url: fact("url_entered",url=self.url)
        if self.stage=="saved":
            if self.param=="folder_name":fact("folder_exact_name",folder_name=self.name)
            else: fact("bookmark_exact_title_and_url",bookmark_name=self.name,url=self.url)
        if self.stage=="searched":fact("exact_row_visible",query=self.name)
        self.last=dict(schema_version="0.3",message_type="Observation",session_id="session_001",
            timestamp=stamp(self.clock()),observation_id=oid,active_app="browser",window_id="win_001",
            screenshot_ref=None,screen_size=dict(width=960,height=640),elements=elements,facts=facts,
            capture_scope="approved_window",conditions=conditions)
        return deepcopy(self.last)

    def start(self,msg,consent):
        matches=[e for e in self.last["elements"] if e["element_id"]==msg["target_element_id"]]
        if (len(matches)!=1 or not matches[0]["enabled"] or matches[0]["control_id"] not in self.visible()
                or msg["observation_id"]!=self.last["observation_id"] or
                matches[0]["control_id"] in self.hide|self.disabled|self.duplicate):
            return False
        if msg["requires_approval"] and (not consent or consent["decision"]!="approved"):return False
        op=msg["op"];self.history.append(op)
        if self.fault=="exception":raise RuntimeError("uncertain runtime")
        if op=="open_organize" and self.stage=="bar":self.stage="menu"
        elif op.startswith("choose_add") and self.stage=="menu":self.stage="dialog"
        elif op=="fill_name" and self.stage=="dialog":
            self.name=msg["parameters"][self.param]
            if self.fault=="wrong_value":self.name="slot_005"
        elif op=="fill_url" and self.stage=="dialog":self.url=msg["parameters"]["url"]
        elif op=="save" and self.stage=="dialog":
            if not self.name or (self.param=="bookmark_name" and not self.url):return False
            self.artifacts.append((self.slots[self.name],self.slots.get(self.url)))
            self.stage="saved"
        elif op=="fill_search":
            self.name=msg["parameters"]["query"];self.stage="searched"
        else:return False
        return True


class Harness:
    def __init__(self,kind="pre_save_correction",start="bar"):
        self.temp=tempfile.TemporaryDirectory()
        self.brain=SkyGlideBrain(Path(self.temp.name)/"world.db")
        self.clock=Clock()
        trace=load(kind)
        self.skill=next(x for x in trace if x["message_type"]=="Skill")
        self.initial=next(x for x in trace if x["message_type"]=="IntentUpdate")
        self.env=Environment(self.skill["skill_id"],self.clock,start)
        self.profile=SkillProfile(CONTRACT,self.skill,scope_id="sandbox")
        self.profile.register(self.brain,storage_authorized=True,reviewer="fixture-review",
                              review_refs=("fixture-reviewed-evidence",),review_authority=lambda *args:True)
        self.task=self.brain.create_task(task_id="task_001",application="browser",scope_id="sandbox",window_id="win_001")
        self.session=WireSession(self.task,contract=CONTRACT,catalog=Catalog(CAT),profile=self.profile,
             session_id="session_001",window_id="win_001",clock=self.clock,
             trusted_observation=lambda msg:msg==self.env.last,
             slot_authority=lambda s,t,r:r in self.env.active,
             evidence_slot_authority=lambda s,t,r:r in self.env.slots,
             approval_authority=lambda decision,msg:decision.get("decision") in {"approved","denied"})
        self.rev=0

    def close(self):self.temp.cleanup()
    def capture(self):
        tok=self.session.capture_token()
        data=self.env.observe()
        self.session.observe(data,capture_token=tok)
        return data

    def intent(self,params=None,kind="new",references=None):
        base=self.initial
        self.rev+=1
        msg=dict(base,session_id="session_001",task_id="task_001",timestamp=stamp(self.clock()),intent_id=f"intent_{self.rev:03x}",
                 base_intent_revision=self.session.snapshot().intent_revision,update_type=kind,
                 parameters=base["parameters"] if params is None else params,references=references)
        return self.session.submit_intent(msg,input_epoch=self.session.begin_input())

    def decision(self,msg,state="approved",**extra):
        result={k:msg[k] for k in ("schema_version","session_id","task_id","intent_revision","plan_revision",
                 "action_id","observation_id","approval_id")}
        return dict(result,message_type="ApprovalDecision",timestamp=stamp(self.clock()),decision=state,**extra)

    def finish(self,msg,status="success",*,learning=False):
        self.clock.tick()
        after=self.env.observe()
        result={k:msg[k] for k in ("schema_version","session_id","task_id","intent_revision","plan_revision","action_id")}
        result.update(message_type="ActionResult",timestamp=stamp(self.clock()),status=status,
                      observation_before=msg["observation_id"],observation_after=after["observation_id"] if status=="success" else None,
                      execution_time_ms=1000,error_code=None if status=="success" else "adapter_error")
        return self.session.settle(result,after,learning_storage_authorized=learning)
    def step(self,approve=True,learning=False):
        msg=self.session.propose()
        if not msg:return None
        if msg["requires_approval"]:
            if not approve:return msg
            assert self.session.approve(self.decision(msg))
        assert self.session.dispatch(msg,authorize_and_start=self.env.start)
        self.finish(msg,learning=learning)
        return msg
    def run(self):
        for _ in range(16):
            if self.session.snapshot().status=="succeeded":return True
            if not self.step():return False
        return False


class WireIntegrationTests(unittest.TestCase):
    def use(self,*args):
        h=Harness(*args);self.addCleanup(h.close);return h
    def test_folder_end_to_end(self):
        h=self.use();self.assertEqual(h.intent().status,"accepted_fixture");h.capture()
        self.assertTrue(h.run());self.assertEqual(h.env.artifacts,[("المشاريع",None)])
        self.assertEqual(h.session.state()["status"],"completed")
        self.assertEqual(h.env.history,["open_organize","choose_add_folder","fill_name","save"])
    def test_begin_inside_dialog_skips_steps(self):
        h=self.use("pre_save_correction","dialog");h.intent();h.capture()
        self.assertTrue(h.run());self.assertEqual(h.env.history,["fill_name","save"])
    def test_pre_filled_correct_value_skips_typing(self):
        h=self.use("pre_save_correction","dialog");h.env.name="slot_001";h.intent();h.capture()
        self.assertTrue(h.run());self.assertEqual(h.env.history,["save"])
    def test_goal_already_satisfied(self):
        h=self.use("pre_save_correction","saved");h.env.name="slot_001";h.intent();h.capture()
        self.assertTrue(h.run());self.assertEqual(h.env.history,[])
    def test_bookmark_full_and_partial(self):
        h=self.use("bookmarks.add_bookmark","dialog")
        # Intent sample uses slot_002 for URL; values are only meaningful in D.
        params={"bookmark_name":"slot_001","url":"slot_003"}
        h.env.url="slot_003";h.intent(params);h.capture()
        self.assertTrue(h.run());self.assertEqual(h.env.history,["fill_name","save"])
        self.assertEqual(h.env.artifacts,[("المشاريع","https://example.invalid/a")])
    def test_bookmark_from_start(self):
        h=self.use("bookmarks.add_bookmark");h.intent({"bookmark_name":"slot_001","url":"slot_003"});h.capture()
        self.assertTrue(h.run());self.assertEqual(len(h.env.history),5)
    def test_search(self):
        h=self.use("bookmarks.search");h.intent({"query":"slot_005"});h.capture()
        self.assertTrue(h.run());self.assertEqual(h.env.history,["fill_search"])
    def test_mid_execution_modify_revokes_and_repairs(self):
        h=self.use();h.intent();h.capture()
        for _ in range(3):h.step()
        pending=h.step(approve=False);self.assertEqual(pending["op"],"save")
        old_approval=h.decision(pending)
        ref={"observation_id":h.env.last["observation_id"],"element_id":None}
        self.assertTrue(h.session.approve(old_approval))
        self.assertEqual(h.intent({"folder_name":"slot_002"},"modify",ref).status,"accepted_fixture")
        h.env.active.discard("slot_001")
        self.assertFalse(h.session.dispatch(pending,authorize_and_start=h.env.start))
        self.assertFalse(h.session.approve(old_approval))
        h.capture();self.assertTrue(h.run())
        self.assertEqual(h.env.artifacts,[("المشروع الجديد",None)])
        self.assertEqual(h.env.history,["open_organize","choose_add_folder","fill_name","fill_name","save"])
    def test_never_save_with_missing_precommit_evidence(self):
        h=self.use("bookmarks.add_bookmark","dialog");h.env.name="slot_001";h.env.url="slot_003"
        h.intent({"bookmark_name":"slot_001","url":"slot_003"})
        token=h.session.capture_token();m=h.env.observe()
        m["facts"]=[f for f in m["facts"] if f["predicate"]!="name_entered"]
        # Missing name evidence, no available way to re-observe or fill it.
        m["elements"]=[e for e in m["elements"] if e["control_id"]!="name_input"]
        h.env.last=deepcopy(m);h.session.observe(m,capture_token=token)
        self.assertIsNone(h.session.propose());self.assertEqual(h.session.snapshot().status,"no_plan")
    def test_ambiguous_target_and_denied_save(self):
        h=self.use("pre_save_correction","dialog");h.env.duplicate.add("name_input")
        h.intent();h.capture();self.assertIsNone(h.session.propose())
        h.env.duplicate.clear();h.capture();h.step();m=h.step(approve=False)
        self.assertFalse(h.session.dispatch(m,authorize_and_start=h.env.start))
        self.assertTrue(h.session.approve(h.decision(m,"denied")))
        self.assertIsNone(h.session.propose());self.assertEqual(h.env.artifacts,[])
        self.assertEqual(h.session.state()["status"],"blocked")
    def test_freshness_and_window_switch(self):
        h=self.use();h.intent();h.capture();m=h.session.propose();h.clock.tick(21)
        self.assertFalse(h.session.dispatch(m,authorize_and_start=h.env.start))
        tok=h.session.capture_token();obs=h.env.observe();obs["window_id"]="win_002"
        with self.assertRaises(ValueError):h.session.observe(obs,capture_token=tok)
        h.capture();self.assertTrue(h.run())
    def test_stale_reference_and_wrong_element(self):
        h=self.use();h.capture()
        self.assertEqual(h.intent(references={"observation_id":"obs_999","element_id":None}).status,"invalid")
        self.assertEqual(h.intent(references={"observation_id":h.env.last["observation_id"],
                         "element_id":h.env.last["elements"][0]["element_id"]}).status,"invalid")
    def test_wrong_result_then_reconcile(self):
        h=self.use();h.intent();h.capture();msg=h.session.propose()
        self.assertTrue(h.session.dispatch(msg,authorize_and_start=h.env.start))
        with self.assertRaises(ValueError):h.finish(dict(msg,action_id="act_999"))
        self.assertIsNotNone(h.session.snapshot().in_flight_action_id)
        h.finish(msg);self.assertTrue(h.run())
    def test_inflight_cancellation_reconciles(self):
        h=self.use();h.intent();h.capture();msg=h.session.propose()
        self.assertTrue(h.session.dispatch(msg,authorize_and_start=h.env.start));h.session.stop()
        h.finish(msg);self.assertEqual(h.session.snapshot().status,"cancelled")
        self.assertIsNone(h.session.propose())
    def test_no_automatic_retry_after_uncertainty(self):
        h=self.use();h.intent();h.capture();msg=h.session.propose();h.env.fault="exception"
        with self.assertRaises(RuntimeError):h.session.dispatch(msg,authorize_and_start=h.env.start)
        self.assertIsNone(h.session.propose())
        h.finish(msg,"failed");self.assertEqual(h.session.snapshot().status,"needs_review")
    def test_conflicting_outcome_suspends_exact_template(self):
        h=self.use("pre_save_correction","dialog");h.intent();h.capture();h.env.fault="wrong_value"
        msg=h.step(learning=True)
        self.assertEqual(msg["op"],"fill_name")
        self.assertEqual(h.session.snapshot().status,"needs_review")
        op=h.profile.operators[2]
        with h.brain._store() as db:
            reviewed=db.get(op.transition_id)
            self.assertTrue(db.rule_feedback(op.transition_id,reviewed.revision)["suspended"])
            self.assertNotIn(op.transition_id,{x.transition_id for x in db.active(application="browser",scope_id="sandbox")})
        # No slot values, no auto repair or promotion from untrusted model output.
        self.assertIsNone(h.session.propose())
    def test_reject_candidate_and_missing_review(self):
        skill=load("kit_candidates")[0]
        with self.assertRaises(ValueError):SkillProfile(CONTRACT,skill,scope_id="sandbox")
        h=self.use()
        with self.assertRaises(PermissionError):h.profile.register(h.brain,storage_authorized=True,reviewer="x",
                      review_refs=("fake",),review_authority=lambda *args:False)
    def test_replay_and_bad_timestamp(self):
        h=self.use();h.intent();before=h.capture()
        with self.assertRaises(ValueError):h.session.observe(before,capture_token=h.session.capture_token())
    def test_same_second_fresh_observation(self):
        h=self.use();h.intent();h.capture();h.capture()
        self.assertEqual(h.session.snapshot().status,"ready")
    def test_stale_capture_after_input(self):
        h=self.use();h.intent();token=h.session.capture_token()
        h.intent({"folder_name":"slot_002"},"modify")
        with self.assertRaises(ValueError):h.session.observe(h.env.observe(),capture_token=token)


class PlanningTests(unittest.TestCase):
    def test_cost_aware_with_invalidation(self):
        s=WorldState(application="app",scope_id="sandbox",window_id="w",observation_id="obs",
            timestamp_ms=0,facts={"open":EvidenceFact(key="open",value=True,observation_id="obs")})
        def op(i,pre,eff,cost=1,invalid=()):
            return Transition(transition_id=i,application="app",scope_id="sandbox",
                action=ActionTemplate(type="click",target=i),preconditions=tuple(Condition(fact=k,value=v) for k,v in pre.items()),
                expected_effects=tuple(Effect(fact=k,value=v) for k,v in eff.items()),planning_cost=cost,
                invalidates=invalid,status="approved",evidence_refs=("e",),reviewed_by="test",reviewed_evidence_refs=("e",))
        expensive=op("risky",{"open":True},{"done":True},20)
        first=op("first",{"open":True},{"draft":True},invalid=("open",))
        second=op("second",{"draft":True},{"done":True})
        invalid_shortcut=op("bad",{"draft":True,"open":True},{"done":True})
        p=plan(s,(Condition(fact="done",value=True),),(expensive,first,second,invalid_shortcut))
        self.assertEqual([x.transition_id for x in p.transitions],["first","second"])
        p=plan(s,(Condition(fact="done",value=True),),(expensive,first,second),max_depth=1)
        self.assertEqual(p.transitions[0].transition_id,"risky")

class RuntimeDriverTests(unittest.TestCase):
    def test_driver_no_implicit_approval_and_poll(self):
        from intelligence.runtime_driver import RuntimeDriver
        h=Harness(start="dialog");self.addCleanup(h.close);h.intent()
        class Port:
            pending=None
            def capture(self):return h.env.observe()
            def authorize_and_start(self,msg,approval):
                ok=h.env.start(msg,approval)
                if ok:self.pending=msg
                return ok
            def poll_result(self):
                if self.pending is None:return None
                m=self.pending;self.pending=None;h.clock.tick()
                after=h.env.observe()
                r={k:m[k] for k in ("schema_version","session_id","task_id","intent_revision","plan_revision","action_id")}
                r.update(message_type="ActionResult",timestamp=stamp(h.clock()),status="success",
                         observation_before=m["observation_id"],observation_after=after["observation_id"],
                         execution_time_ms=1000,error_code=None)
                return r,after
        d=RuntimeDriver(h.session,Port())
        self.assertEqual(d.tick().status,"ready")
        self.assertEqual(d.tick().status,"in_flight")
        self.assertEqual(d.tick().outcome,"verified")
        approval=d.tick()
        self.assertEqual(approval.status,"approval_or_refresh_required")
        self.assertEqual(h.env.artifacts,[])
        self.assertEqual(d.tick().proposal,approval.proposal)
        h.session.approve(h.decision(approval.proposal))
        self.assertEqual(d.tick().status,"in_flight")
        self.assertEqual(d.tick().status,"succeeded")
        self.assertEqual(h.env.artifacts,[("المشاريع",None)])

    def test_runtime_refusal_stops_preventing_automatic_retry(self):
        from intelligence.runtime_driver import RuntimeDriver
        h=Harness();self.addCleanup(h.close);h.intent()
        class Port:
            attempts=0
            def capture(self):return h.env.observe()
            def authorize_and_start(self,action,approval):self.attempts+=1;return False
            def poll_result(self):return None
        port=Port();d=RuntimeDriver(h.session,port);d.tick()
        self.assertEqual(d.tick().status,"runtime_refused")
        self.assertEqual(d.tick().status,"cancelled")
        self.assertEqual(port.attempts,1)

    def test_slot_template_not_available_to_generic_task(self):
        h=Harness();self.addCleanup(h.close)
        self.assertEqual(h.task._active_operators(),())
        h.intent();self.assertEqual(len(h.task._active_operators()),4)
