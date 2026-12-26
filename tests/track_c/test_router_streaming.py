import io
import json
import unittest
from pathlib import Path
from intelligence.decision_router import DecisionRouter, JsonChoice
from intelligence.streaming_model import read_sse
from intelligence.models import ActionTemplate, Condition, Effect, EvidenceFact, Transition, WorldState
from intelligence.rolling_context import EventKind, RollingContext
from intelligence.dynamic_skill_adapter import CapabilityProfile
from intelligence.wire_v03 import WireContract
from test_dynamic_skill_integration import source, meaning, profile, FRAMES

def transition(name, effect, *, status="approved", cost=1, scope="scope"):
    return Transition(transition_id=name,application="app",scope_id=scope,
                      action=ActionTemplate(type="click",target=name),
                      expected_effects=(Effect(fact=effect,value=True),),
                      evidence_refs=("fixture",),status=status,planning_cost=cost,
                      reviewed_by="fixture" if status=="approved" else None,
                      reviewed_evidence_refs=("fixture",) if status=="approved" else ())

def state():
    return WorldState(application="app",scope_id="scope",window_id="w",observation_id="o",
                      timestamp_ms=1,facts={"secret":EvidenceFact(key="secret",value="secret-data",
                          observation_id="o")})

class RouterTests(unittest.TestCase):
    def test_instant_and_no_untrusted_ops(self):
        t=[]; r=DecisionRouter(lambda _:self.fail("unexpected neural call"),trace=t.append)
        result=r(state(),(Condition(fact="goal",value=True),),
                 (transition("ok","goal"),transition("bad","goal",status="candidate"),transition("other","goal",scope="x")))
        self.assertEqual(result.transitions[0].transition_id,"ok")
        self.assertEqual(t[-1].route,"instant")
    def test_neural_and_fallback(self):
        seen=[]; t=[]
        ops=(transition("a","goal"),transition("b","goal"),transition("expensive","goal",cost=2))
        def model(data):
            seen.append(data); return "c1"
        result=DecisionRouter(model,trace=t.append,shadow=False)(state(),(Condition(fact="goal",value=True),),ops)
        self.assertEqual(result.transitions[0].transition_id,"b")
        self.assertNotIn("secret",json.dumps(seen))
        self.assertEqual(len(seen[0]["choices"]),2)
        result=DecisionRouter(lambda _:"arbitrary_click",trace=t.append)(state(),(Condition(fact="goal",value=True),),ops)
        self.assertEqual(result.transitions[0].transition_id,"a")
        self.assertTrue(t[-1].fallback)
    def test_timeout_falls_back_with_a_single_outstanding_call(self):
        from threading import Event
        release = Event()
        calls = []
        def blocked(data):
            calls.append(1)
            release.wait(2)
            return "c1"
        router = DecisionRouter(blocked, timeout_s=.05, shadow=False)
        try:
            for _ in range(4):
                answer = router(state(), (Condition(fact="goal", value=True),),
                                (transition("a", "goal"), transition("b", "goal")))
                self.assertEqual(answer.transitions[0].transition_id, "a")
            self.assertEqual(calls, [1])
        finally:
            release.set()

    def test_unreachable_and_history(self):
        h=RollingContext(2)
        h.append(EventKind.APPROVAL_ACCEPTED,input_epoch=1,intent_revision=1,plan_revision=1)
        h.append(EventKind.INPUT_ONSET,input_epoch=2,intent_revision=2,plan_revision=2)
        self.assertEqual(h.decision_context()["recent_events"],["input_onset"])
        self.assertEqual(h.decision_context()["prior_revision_events"],1)
        r=DecisionRouter(lambda _:self.fail("no plan cannot call model"))
        self.assertEqual(r(state(),(Condition(fact="goal",value=True),),(transition("a","unrelated"),)).status,"no_plan")

def stream(*events):
    return io.BytesIO(b"".join(b"data: "+(e if isinstance(e,bytes) else json.dumps(e).encode())+b"\n\n" for e in events))
def chunk(text=None,finish=None):
    return {"choices":[{"delta":{"content":text},"finish_reason":finish}]}

class StreamingTests(unittest.TestCase):
    def test_complete_and_partial(self):
        self.assertEqual(read_sse(stream(chunk('{"choice":'),chunk('"c0"}'),chunk(finish="stop"),b"[DONE]")),'{"choice":"c0"}')
        for s in (stream(chunk("partial")),stream(chunk("partial"),chunk(finish="length"),b"[DONE]"),
                  stream(chunk("partial"),b"[DONE]")):
            with self.assertRaises(ValueError): read_sse(s)
    def test_cancel(self):
        with self.assertRaises(InterruptedError): read_sse(stream(chunk("x")),cancelled=lambda:True)
    def test_json_choice_constraints(self):
        with self.assertRaises(ValueError): JsonChoice(lambda *a:'{"choice":"bad"}')({"choices":[{"id":"c0"}]})

class HandoffTests(unittest.TestCase):
    def test_handoff_exact(self):
        root=Path(__file__).resolve().parents[2]
        hand=root/"integration/bc_handoff"
        self.assertEqual((hand/"SkyGlide_Contracts_v0.3.json").read_bytes(),
                         (Path(__file__).parent/"fixtures/SkyGlide_Contracts_v0.3.json").read_bytes())
        cap=CapabilityProfile.model_validate_json((hand/"chrome_bookmarks_capabilities.json").read_text())
        self.assertEqual({x.target for x in cap.actions},{"organize","add_folder","name_input","save"})
        WireContract(hand/"SkyGlide_Contracts_v0.3.json")
    def test_compile_register_no_auto_review(self):
        import tempfile
        from intelligence import SkyGlideBrain
        with tempfile.TemporaryDirectory() as directory:
            brain=SkyGlideBrain(Path(directory)/"db")
            payload=source()
            record=brain.compile_and_register_skill(payload,frame_hashes=FRAMES,meaning=meaning(payload),
                       capabilities=profile(),storage_authority=lambda *_:True)
            self.assertEqual(record.status,"candidate")
            self.assertEqual(brain.dynamic_skills.available(scope_id=record.template.scope_id,
                        application=record.template.application,capability_authority=lambda *_:True),())
