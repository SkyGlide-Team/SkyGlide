"""Controlled graph generation and stream interruption on the shared engine."""
import json
import unittest
from threading import Event, Thread
from time import monotonic_ns, sleep
from types import SimpleNamespace

from intelligence import AdaptiveEngine, Condition, GoalDelta
from intelligence.decision_router import DecisionRouter
from intelligence.intent_adapter import IntentEvent
from intelligence.recovery import Recovery
from intelligence.semantic_stream import SemanticStream, VisualHint
from test_adaptive import operator
from test_core import state, SCOPE
from test_event_host import wait_until


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.ops = (
            operator("unrelated", "inspect", {"panel":True}, {"metrics":True}),
            operator("choose", "format", {"panel":True}, {"format":"private_task_value"}),
            operator("commit", "export", {"format":"private_task_value"}, {"download":True}))
        self.goal = (Condition(fact="download", value=True),)
        self.world = state(1, {"panel":True, "sensitive":"email"})
        self.seen = []
        self.allowed = True

    def router(self, model, **kwargs):
        return DecisionRouter(recovery=Recovery(model, labels={"panel","format","download"},
            authorize=lambda:self.allowed, **kwargs), symbolic_limit=2, shadow=False, timeout_s=1)

    def engine(self, router):
        e = AdaptiveEngine(task_id="test", application="Reports", scope_id=SCOPE,
            window_id="w1", operators=lambda:self.ops, planner=router)
        e.apply_intent(IntentEvent(intent_id="i", task_id="test", update_type="new_task",
            base_intent_revision=0), input_epoch=e.begin_input(), resolution=GoalDelta(upserts=self.goal))
        e.observe(self.world, capture_token=e.observation_token())
        return e

    def test_generate_and_replan_after_independent_observation(self):
        def model(_, data, schema):
            self.seen.append(data)
            return '{"decision":"plan","steps":["o1","o2"]}'
        e = self.engine(self.router(model))
        lease = e.next_action()
        self.assertEqual(lease.transition.action.target, "format")
        self.assertNotIn("private_task_value", self.seen[0])
        self.assertNotIn("email", self.seen[0])
        self.assertTrue(e.dispatch(lease, start_authorized=lambda _: True))
        e.finish_action(action_id=lease.action_id, intent_revision=1, plan_revision=lease.plan_revision,
            status="completed", after=state(2, {"format":"private_task_value"}))
        self.assertEqual(e.next_action().transition.action.target, "export")
        self.assertEqual(len(self.seen),1)

    def test_malformed_unavailable_or_incomplete_plan(self):
        for answer in ('{"decision":"plan","steps":["o2"]}', '{"decision":"plan","steps":["o1"]}',
                       '{"decision":"plan","steps":["o1","o1","o2"]}', '{"decision":"plan","steps":["o99"]}',
                       '{"decision":"plan","steps":["o1","o2"],"steps":["o1","o2"]}',
                       '{"decision":"plan","steps":["o1","o2"],"tool":"click"}'):
            e = self.engine(self.router(lambda *_:answer))
            self.assertIsNone(e.next_action())
        self.allowed = False
        e = self.engine(self.router(lambda *_:self.seen.append("leak")))
        self.assertIsNone(e.next_action())
        self.assertFalse(self.seen)

    def test_inspection_has_no_authority_and_is_revision_bound(self):
        self.world = state(1, {})
        router = self.router(lambda *_:'{"decision":"inspect","steps":["o1"]}', inspectable=("format",))
        e = self.engine(router)
        self.assertIsNone(e.next_action())
        self.assertEqual((e.snapshot().status,e.snapshot().inspection_target),("no_plan","format"))
        token = e.observation_token()
        e.begin_input()
        self.assertIsNone(e.snapshot().inspection_target)
        with self.assertRaises(RuntimeError):
            e.observe(state(2,{"panel":True}),capture_token=token)
        self.world = state(1, {"panel":False})
        e = self.engine(router)
        self.assertIsNone(e.next_action())
        self.assertIsNone(e.snapshot().inspection_target)

    def test_clarification_and_concurrent_revision(self):
        e = self.engine(self.router(lambda *_:'{"decision":"clarify","steps":[]}'))
        self.assertIsNone(e.next_action())
        self.assertEqual(e.snapshot().review_reason,"clarification")
        entered, resume = Event(), Event()
        def blocked(*_):
            entered.set()
            resume.wait(2)
            return '{"decision":"plan","steps":["o1","o2"]}'
        e = self.engine(self.router(blocked))
        answer = []
        w = Thread(target=lambda:answer.append(e.next_action()))
        w.start()
        try:
            self.assertTrue(entered.wait(1))
            e.begin_input()
            w.join(.3)
            self.assertEqual(answer,[None])
        finally:
            resume.set()
            w.join(2)

    def test_static_expiry_reacquires_without_replaying_a_frame(self):
        e = self.engine(self.router(lambda *_:None))
        pipe = SemanticStream(lambda *_:(VisualHint("panel"),), labels={"panel"},
                              authorize=lambda *_:self.allowed,interval_s=.01,max_age_s=.06,max_calls=2)
        self.addCleanup(pipe.close)
        def offer(n):
            pipe.offer(e,SimpleNamespace(window_id=1,sequence=n,captured_at_ns=monotonic_ns()),changed=False)
        offer(1)
        wait_until(lambda:pipe.accepted==1)
        sleep(.08)
        self.assertFalse(pipe.context())
        offer(1)
        self.assertEqual(pipe.stale,1)
        offer(2)
        wait_until(lambda:pipe.accepted==2)
        self.assertTrue(pipe.context())
        self.allowed = False
        offer(3)
        self.assertFalse(pipe.context())
        self.assertEqual(pipe.calls,2)

    def test_coalesced_visual_context_cannot_grant_preconditions(self):
        entered, resume = Event(), Event()
        def perceive(frame, prior, cancelled):
            if frame.sequence == 1:
                entered.set()
                resume.wait(2)
            return (VisualHint("format", 4),)
        pipe = SemanticStream(perceive, labels={"format"}, authorize=lambda *_:True, interval_s=.01)
        self.addCleanup(pipe.close)
        def model(_, data, schema):
            self.seen.append(json.loads(data))
            return '{"decision":"plan","steps":["o2"]}'
        e = self.engine(self.router(model, vision=pipe))
        def offer(i):
            pipe.offer(e, SimpleNamespace(window_id=1, sequence=i, captured_at_ns=monotonic_ns()),changed=True)
        offer(1)
        try:
            self.assertTrue(entered.wait(1))
            for n in range(2,15):
                offer(n)
        finally:
            resume.set()
        wait_until(lambda:pipe.accepted==1)
        self.assertEqual((pipe.calls,pipe.stale,pipe.coalesced),(2,1,12))
        self.assertIsNone(e.next_action())
        self.assertEqual(self.seen[0]["unverified_visual_history"][0][0]["label"],"format")
        e.begin_input()
        self.assertFalse(pipe.context())
