"""Deterministic execution fixtures: no actual GUI, ASR or language model."""
import threading
import unittest
from unittest.mock import patch

from intelligence import (AdaptiveEngine, Condition, GoalDelta, parse_intent_update,
                          ActionTemplate, Effect, Transition)
from intelligence.planner import plan
from intelligence.logic import predict
from test_core import state, SCOPE


def operator(name, target, before, after):
    return Transition(transition_id=name, application="Reports", scope_id=SCOPE,
                      action=ActionTemplate(type="click", target=target),
                      preconditions=tuple(Condition(fact=k, value=v) for k, v in before.items()),
                      expected_effects=tuple(Effect(fact=k, value=v) for k, v in after.items()),
                      evidence_refs=("fixture",), status="approved", reviewed_by="fixture",
                      reviewed_evidence_refs=("fixture",))


OPS = (
    operator("prepare", "refresh", {"report.ready": False}, {"report.ready": True}),
    operator("csv", "export_csv", {"report.ready": True, "report.format": "none"},
             {"report.format": "CSV"}),
    operator("pdf", "export_pdf", {"report.ready": True, "report.format": "none"},
             {"report.format": "PDF"}),
    operator("select_nov", "november", {"report.month": "أكتوبر"}, {"report.month": "نوفمبر"}),
)
INITIAL = {"report.ready": False, "report.format": "none", "report.month": "أكتوبر"}


def goal(**facts):
    return tuple(Condition(fact=k, value=v) for k, v in facts.items())


class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        self.ops = list(OPS)
        self.engine = AdaptiveEngine(task_id="task-1", application="Reports", scope_id=SCOPE,
                                     window_id="w1", operators=lambda: tuple(self.ops))
        self.n = 0
        self.events = 0
        self.started = []
        self.values = INITIAL.copy()

    def update(self, kind, delta=None, *, raw="أبي التقرير", base=None, token=None):
        self.events += 1
        if token is None:
            token = self.engine.begin_input()
        event = parse_intent_update({
            "intent_id": f"i{self.events}", "task_id": "task-1",
            "update_type": kind, "base_intent_revision":
                self.engine.snapshot().intent_revision if base is None else base,
            "language": "ar-SA", "raw_input": raw, "goal": raw, "parameters": {},
            "confidence": 0.9,
        })
        return self.engine.apply_intent(event, input_epoch=token, resolution=delta)

    def observe(self, **kwargs):
        self.n += 1
        self.engine.observe(state(self.n, self.values, **kwargs),
                            capture_token=self.engine.observation_token())

    def test_revision_interrupts_slow_ranking_without_waiting_for_transport(self):
        from intelligence.decision_router import DecisionRouter
        entered, release = threading.Event(), threading.Event()
        def rank(data):
            entered.set()
            release.wait(3)
            return "c1"
        self.engine._planner = DecisionRouter(rank, shadow=False, timeout_s=2)
        self.ops.append(operator("alt", "alternate", {"report.ready": False}, {"report.ready": True}))
        self.init()
        result = []
        worker = threading.Thread(target=lambda: result.append(self.engine.next_action()))
        worker.start()
        try:
            self.assertTrue(entered.wait(1))
            self.assertTrue(self.update("modify", GoalDelta(upserts=goal(**{"report.format": "PDF"}))))
            worker.join(.5)
            self.assertEqual(result, [None])
            self.observe()
            self.assertIsNotNone(self.engine.next_action())
        finally:
            release.set()
            worker.join(2)

    def init(self):
        self.assertTrue(self.update("new_task", GoalDelta(upserts=goal(**{"report.format": "CSV"}))))
        self.observe()

    def start(self, action):
        return self.engine.dispatch(action, start_authorized=lambda lease:
                                    self.started.append(lease.transition.action.target) is None)

    def finish(self, action, *, actual=True, status="completed", **kwargs):
        self.n += 1
        if actual:
            self.values = predict(self.values, action.transition.expected_effects)
        return self.engine.finish_action(
            action_id=action.action_id, intent_revision=action.intent_revision,
            plan_revision=action.plan_revision, status=status,
            after=state(self.n, self.values, **kwargs),
        )

    def test_planner_cannot_assert_success_or_invent_an_action(self):
        from intelligence.models import Plan
        self.init()
        for status, actions, oid in [
            ("goal_satisfied", (), "obs_1"), ("planned", (), "obs_2"),
            ("planned", (OPS[0],), "obs_1"),
            ("planned", (operator("extra", "other", {}, {"report.ready": True}),), "obs_4"),
            ("planned", (OPS[1],), "obs_5"),
        ]:
            self.engine._planner = lambda *args, **kw: Plan(
                status=status, transitions=actions, explored_states=1, based_on_observation_id=oid)
            self.assertIsNone(self.engine.next_action())
            self.assertEqual(self.engine.snapshot().review_reason, "invalid_plan")
            self.engine.acknowledge_review()
            self.observe()

    def test_return_to_same_state_stops_repeat_before_second_start(self):
        self.init()
        first = self.engine.next_action()
        self.assertTrue(self.start(first))
        self.assertEqual(self.finish(first), "verified")
        self.values = INITIAL.copy()
        self.observe()
        self.assertIsNone(self.engine.next_action())
        self.assertEqual(self.engine.snapshot().review_reason, "repeated_action")
        self.assertEqual(self.started, ["refresh"])
        self.engine.acknowledge_review()
        self.assertIsNone(self.engine.next_action())
        self.observe()
        self.assertIsNotNone(self.engine.next_action())

    def test_stop_can_overtake_a_blocked_registry_lookup(self):
        self.init()
        entered, release = threading.Event(), threading.Event()
        out = []
        def read():
            entered.set()
            release.wait(3)
            return OPS
        self.engine._operators = read
        worker = threading.Thread(target=lambda: out.append(self.engine.next_action()))
        worker.start()
        self.assertTrue(entered.wait(2))
        stopper = threading.Thread(target=self.engine.emergency_stop)
        stopper.start()
        try:
            stopper.join(1)
            self.assertFalse(stopper.is_alive())
        finally:
            release.set()
            worker.join(3)
        self.assertEqual(out, [None])

    def test_observation_budget_reserves_the_last_settlement(self):
        self.engine._max_observations = 2
        self.init()
        lease = self.engine.next_action()
        self.assertTrue(self.start(lease))
        self.assertEqual(self.finish(lease), "verified")
        self.assertEqual(self.engine.snapshot().review_reason, "observation_budget")
        self.assertIsNone(self.engine.next_action())
        with self.assertRaises(RuntimeError):
            self.observe()

    def test_earlier_observation_id_rejected_even_with_new_timestamp(self):
        self.init()
        self.observe()
        with self.assertRaisesRegex(ValueError, "stale"):
            self.engine.observe(state(1, self.values).model_copy(update={"timestamp_ms": 900}),
                                capture_token=self.engine.observation_token())

    def test_mid_execution_modify_keeps_completed_work(self):
        self.init()
        action = self.engine.next_action()
        self.assertEqual(action.transition.action.target, "refresh")
        self.assertTrue(self.start(action))
        self.assertEqual(self.finish(action), "verified")
        obsolete = self.engine.next_action()
        self.assertEqual(obsolete.transition.action.target, "export_csv")
        token = self.engine.begin_input()
        self.assertFalse(self.start(obsolete))  # stopped before language model returns
        self.assertTrue(self.update("modify", GoalDelta(upserts=goal(**{"report.format": "PDF"})),
                                    raw="لا خلاص خله بي دي اف", token=token))
        self.assertIsNone(self.engine.next_action())
        self.observe()
        new = self.engine.next_action()
        self.assertEqual(new.transition.action.target, "export_pdf")
        self.assertGreater(new.intent_revision, obsolete.intent_revision)
        self.assertGreater(new.plan_revision, obsolete.plan_revision)
        self.assertFalse(self.start(obsolete))
        self.assertTrue(self.start(new))
        self.assertEqual(self.finish(new), "verified")
        self.assertEqual(self.engine.snapshot().status, "succeeded")
        self.assertEqual(self.started, ["refresh", "export_pdf"])

    def test_modify_preserves_unrelated_goal_replace_drops_it(self):
        self.assertTrue(self.update("new_task", GoalDelta(upserts=goal(
            **{"report.month": "نوفمبر", "report.format": "CSV"}))))
        self.assertTrue(self.update("modify", GoalDelta(upserts=goal(**{"report.format": "PDF"}))))
        self.assertEqual({g.fact:g.value for g in self.engine.snapshot().goals},
                         {"report.month": "نوفمبر", "report.format":"PDF"})
        self.assertTrue(self.update("replace", GoalDelta(upserts=goal(**{"report.ready":True}))))
        self.assertEqual(self.engine.snapshot().goals, goal(**{"report.ready":True}))

    def test_modify_while_action_in_flight_reconciles_actual_state(self):
        self.init()
        refresh = self.engine.next_action()
        self.assertTrue(self.start(refresh))
        self.assertTrue(self.update("modify", GoalDelta(upserts=goal(**{"report.format":"PDF"}))))
        self.assertIsNone(self.engine.next_action())
        self.assertEqual(self.finish(refresh), "verified")
        self.assertEqual(self.engine.snapshot().status, "awaiting_observation")
        self.assertIsNone(self.engine.next_action())
        self.observe()
        self.assertEqual(self.engine.next_action().transition.action.target, "export_pdf")

    def test_cancellation_while_in_flight_never_reopens(self):
        self.init()
        refresh = self.engine.next_action()
        self.assertTrue(self.start(refresh))
        self.engine.emergency_stop()
        self.assertIsNone(self.engine.next_action())
        self.assertEqual(self.finish(refresh), "verified")
        self.assertEqual(self.engine.snapshot().status, "cancelled")
        self.assertEqual(self.started, ["refresh"])
        with self.assertRaises(ValueError):
            self.engine.begin_input()

    def test_pause_resume_needs_fresh_state(self):
        self.init()
        old = self.engine.next_action()
        self.assertTrue(self.update("pause"))
        self.assertIsNone(self.engine.next_action())
        self.assertTrue(self.update("resume"))
        self.assertFalse(self.start(old))
        self.assertIsNone(self.engine.next_action())
        self.observe()
        self.assertIsNotNone(self.engine.next_action())

    def test_stale_model_response_never_resumes_task(self):
        self.init()
        t1 = self.engine.begin_input()
        t2 = self.engine.begin_input()
        self.assertFalse(self.update("modify", GoalDelta(upserts=goal(**{"report.format":"PDF"})),
                                     token=t1))
        self.assertFalse(self.update("modify", GoalDelta(upserts=goal(**{"report.format":"PDF"})),
                                     token=t2, base=0))
        self.assertEqual(self.engine.snapshot().status, "grounding_intent")
        self.assertIsNone(self.engine.next_action())
        self.assertTrue(self.update("modify", GoalDelta(upserts=goal(**{"report.format":"PDF"})),
                                    token=t2))

    def test_ambiguous_update_holds_until_clarified(self):
        self.init()
        old = self.engine.next_action()
        self.assertFalse(self.update("modify", raw="غيره"))
        self.assertIsNone(self.engine.next_action())
        self.assertFalse(self.start(old))
        self.assertTrue(self.update("clarify", GoalDelta(upserts=goal(**{"report.format":"PDF"}))))

    def test_initial_ambiguity_can_be_resolved(self):
        self.assertFalse(self.update("new_task", raw="سو اللي قلت لك"))
        self.assertTrue(self.update("clarify", GoalDelta(upserts=goal(**{"report.format":"PDF"}))))
        self.observe()
        self.assertIsNotNone(self.engine.next_action())

    def test_observation_captured_before_update_rejected(self):
        self.init()
        token = self.engine.observation_token()
        self.assertTrue(self.update("modify", GoalDelta(upserts=goal(**{"report.format":"PDF"}))))
        with self.assertRaises(ValueError):
            self.engine.observe(state(2, self.values), capture_token=token)
        self.assertIsNone(self.engine.next_action())

    def test_environment_change_invalidates_prepared_action(self):
        self.init()
        old = self.engine.next_action()
        self.values["report.ready"] = True  # user manually refreshed
        self.observe()
        self.assertFalse(self.start(old))
        self.assertEqual(self.engine.next_action().transition.action.target, "export_csv")

    def test_approval_or_grounding_denial_does_not_execute(self):
        self.init()
        action = self.engine.next_action()
        self.assertFalse(self.engine.dispatch(action, start_authorized=lambda _: False))
        self.assertFalse(self.start(action))
        self.assertEqual(self.engine.snapshot().status, "awaiting_observation")

    def test_retired_operator_cannot_start(self):
        self.init()
        action = self.engine.next_action()
        self.ops.remove(action.transition)
        self.assertFalse(self.start(action))
        self.assertEqual(self.started, [])

    def test_user_blocked_target_never_proposed(self):
        self.assertTrue(self.update("new_task", GoalDelta(
            upserts=goal(**{"report.format":"CSV"}), block_targets=("export_csv",))))
        self.observe()
        self.assertIsNone(self.engine.next_action())
        self.assertEqual(self.engine.snapshot().status, "no_plan")
        self.assertEqual(self.started, [])

    def test_failed_outcome_halts_until_review(self):
        self.init()
        action = self.engine.next_action()
        self.assertTrue(self.start(action))
        self.assertEqual(self.finish(action, actual=False), "mismatch")
        self.assertEqual(self.engine.snapshot().status, "needs_review")
        self.assertIsNone(self.engine.next_action())
        self.engine.acknowledge_review()
        self.assertIsNone(self.engine.next_action())
        self.observe()
        self.assertIsNotNone(self.engine.next_action())

    def test_runtime_exception_prevents_duplicate_attempt(self):
        self.init()
        action = self.engine.next_action()
        def unknown_start(_):
            raise TimeoutError("cannot establish whether action started")
        with self.assertRaises(TimeoutError):
            self.engine.dispatch(action, start_authorized=unknown_start)
        self.assertIsNone(self.engine.next_action())
        with self.assertRaises(RuntimeError):
            self.engine.acknowledge_review()
        self.assertEqual(self.finish(action, actual=False, status="failed"), "failed")
        self.assertIsNone(self.engine.next_action())
        self.assertEqual(self.engine.snapshot().status, "needs_review")

    def test_result_wrong_revision_rejected(self):
        self.init()
        action = self.engine.next_action()
        self.assertTrue(self.start(action))
        with self.assertRaises(ValueError):
            self.engine.finish_action(action_id=action.action_id, intent_revision=0,
                                      plan_revision=action.plan_revision, status="completed",
                                      after=state(2, self.values))
        self.assertIsNotNone(self.engine.snapshot().in_flight_action_id)
        self.assertEqual(self.finish(action), "verified")

    def test_wrong_window_rejected(self):
        self.init()
        with self.assertRaises(ValueError):
            self.observe(window="other-window")

    def test_proposal_tampering_detected(self):
        self.init()
        action = self.engine.next_action()
        action.transition.action.arguments["unexpected"] = "value"
        self.assertFalse(self.start(action))

    def test_concurrent_input_during_search_discards_old_result(self):
        self.init()
        entered, release = threading.Event(), threading.Event()
        output = []
        def slow_plan(*args, **kwargs):
            entered.set()
            if not release.wait(2):
                raise TimeoutError("test barrier")
            return plan(*args, **kwargs)
        with patch("intelligence.adaptive.plan", side_effect=slow_plan):
            t = threading.Thread(target=lambda: output.append(self.engine.next_action()))
            t.start()
            try:
                self.assertTrue(entered.wait(2))
                self.assertTrue(self.update("modify", GoalDelta(upserts=goal(**{"report.format":"PDF"}))))
            finally:
                release.set()
                t.join(3)
            self.assertFalse(t.is_alive())
        self.assertEqual(output, [None])
        self.observe()
        self.assertEqual(self.engine.next_action().transition.action.target, "refresh")

    def test_duplicate_dispatch_of_same_lease_starts_only_once(self):
        self.init()
        action = self.engine.next_action()
        self.assertTrue(self.start(action))
        self.assertFalse(self.start(action))
        self.assertEqual(self.started, ["refresh"])

    def test_completed_goal_not_assumed_from_plan(self):
        self.init()
        refresh = self.engine.next_action()
        self.assertTrue(self.start(refresh))
        self.finish(refresh)
        export = self.engine.next_action()
        self.assertNotEqual(self.engine.snapshot().status, "succeeded")
        self.assertTrue(self.start(export))
        self.finish(export)
        self.assertEqual(self.engine.snapshot().status, "succeeded")


if __name__ == "__main__":
    unittest.main()
