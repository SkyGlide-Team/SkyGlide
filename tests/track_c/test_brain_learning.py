import json
import tempfile
import unittest
from pathlib import Path
from intelligence import (ActionTemplate, Condition, KnowledgeStore, LocalChatModel,
                          SkyGlideBrain, GoalDelta, make_experience, plan)
from test_core import state, SCOPE, SKILL
from test_adaptive import goal


ACTION = ActionTemplate(type="click", target="save_report")


def experience(n, *, value=True, scope=SCOPE, inferred=False):
    return make_experience(
        state(n * 2, {"saved":False,"format":"CSV"}, scope=scope),
        ACTION,
        state(n * 2 + 1, {"saved":value,"format":"CSV"}, scope=scope,
              source="inferred" if inferred else "observed"),
        action_id=f"action-{n}", learnable_facts=frozenset({"saved"}),
        context_facts=frozenset({"format"}),
    )


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "world.db"
        self.db = KnowledgeStore(self.path)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def record(self, n, **kwargs):
        return self.db.record_experience(experience(n, **kwargs), approved_for_storage=True)

    def test_two_observations_review_and_reuse(self):
        first = self.record(1)
        self.assertIsNone(first.candidate)
        second = self.record(2)
        self.assertEqual(second.supports, 2)
        op = self.db.publish_experience_candidate(second.pattern_id, approved_for_storage=True)
        before = state(10, {"saved":False,"format":"CSV"})
        target = (Condition(fact="saved",value=True),)
        self.assertEqual(plan(before,target,self.db.active(application="Reports",scope_id=SCOPE)).status,"no_plan")
        self.db.review(op.transition_id,reviewer="tester",approve=True,
                       reviewed_evidence_refs=second.evidence_refs,expected_revision=1)
        with KnowledgeStore(self.path) as later:
            self.assertEqual(plan(before,target,later.active(application="Reports",scope_id=SCOPE)).status,"planned")
            self.assertEqual(later.experience_summary(second.pattern_id).supports,2)

    def test_replay_does_not_inflate_support(self):
        one = self.record(1)
        again = self.record(1)
        self.assertEqual(one,again)
        self.assertEqual(again.supports,1)
        with self.assertRaises(ValueError):
            self.db.record_experience(experience(1).model_copy(update={"action_id":"renamed"}),
                                      approved_for_storage=True)

    def test_partial_replay_cannot_inflate_learning_support(self):
        one = self.record(1)
        for field in ("before_id", "after_id"):
            replay = experience(2).model_copy(update={field: getattr(experience(1), field)})
            with self.assertRaises(ValueError):
                self.db.record_experience(replay, approved_for_storage=True)
        self.assertEqual(self.db.experience_summary(one.pattern_id).supports, 1)

    def test_task_slot_cannot_become_a_persistent_literal(self):
        with self.assertRaises(ValueError):
            make_experience(state(1, {"saved":False}), ACTION, state(2, {"saved":"slot_secret"}),
                action_id="example", learnable_facts=frozenset({"saved"}))

    def test_no_change_is_counterevidence_and_suspends_rule(self):
        self.record(1)
        second = self.record(2)
        op = self.db.publish_experience_candidate(second.pattern_id,approved_for_storage=True)
        self.db.review(op.transition_id,reviewer="tester",approve=True,
                       reviewed_evidence_refs=second.evidence_refs,expected_revision=1)
        self.assertEqual(len(self.db.active(application="Reports",scope_id=SCOPE)),1)
        conflicting = self.record(3,value=False)
        self.assertEqual(conflicting.conflicts,1)
        self.assertIsNone(conflicting.candidate)
        self.assertEqual(self.db.active(application="Reports",scope_id=SCOPE),())
        self.assertEqual(self.db.get(op.transition_id).status,"approved")
        with self.assertRaises(ValueError):
            self.db.review(op.transition_id,reviewer="tester",approve=True,
                           reviewed_evidence_refs=second.evidence_refs,expected_revision=2)

    def test_no_change_alone_never_yields_candidate(self):
        self.record(1,value=False)
        summary = self.record(2,value=False)
        self.assertIsNone(summary.candidate)

    def test_scope_isolation_and_inferred_exclusion(self):
        one = self.record(1)
        other = self.record(2,scope="other-account")
        self.assertNotEqual(one.pattern_id,other.pattern_id)
        self.assertEqual(other.supports,1)
        self.assertIsNone(experience(3,inferred=True))

    def test_learning_storage_requires_permission(self):
        with self.assertRaises(PermissionError):
            self.db.record_experience(experience(1),approved_for_storage=False)
        with self.assertRaises(KeyError):
            self.db.experience_summary(experience(1).pattern_id)

    def test_unrecorded_review_evidence_rejected(self):
        self.record(1)
        second = self.record(2)
        op = self.db.publish_experience_candidate(second.pattern_id,approved_for_storage=True)
        with self.assertRaises(ValueError):
            self.db.review(op.transition_id,reviewer="tester",approve=True,
                           reviewed_evidence_refs=("invented",),expected_revision=1)


class BrainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "brain.db"
        def fixture_model(system,user,schema):
            return json.dumps({"status":"resolved","delta":{"upserts":[
                {"fact":"report.exported","value":True}]}})
        self.brain = SkyGlideBrain(self.path,generate_json=fixture_model)
        for op in self.brain.import_skill(SKILL,scope_id=SCOPE,approved_for_storage=True):
            self.brain.review_knowledge(op.transition_id,reviewer="tester",approve=True,
                                        evidence_refs=op.evidence_refs,expected_revision=1)

    def tearDown(self):
        self.tmp.cleanup()

    def task(self, task_id):
        return self.brain.create_task(task_id=task_id, application="Reports", scope_id=SCOPE,
                                      window_id="w1")

    def test_single_brain_task_flow_and_learning(self):
        task = self.task("t")
        epoch = task.begin_input()
        event = {"task_id":"t","intent_id":"i","update_type":"new_task","base_intent_revision":0}
        decision = task.submit_intent(event,input_epoch=epoch,approved_for_model=True,
                                      sanitized_semantics={"goal":"طلعي التقرير","language":"ar-SA"})
        self.assertEqual(decision.status,"accepted")
        before = state(1,{"report.status":"dirty","report.exported":False})
        obs = {"application":before.application,"window_id":before.window_id,
               "timestamp_ms":before.timestamp_ms,"observation_id":before.observation_id,
               "sanitized":True,"elements":[{"element_id":"e1"}]}
        task.observe(obs,grounded_facts=before.facts.values(),capture_token=task.observation_token())
        lease = task.next_action()
        self.assertEqual(lease.transition.action.target,"refresh_button")
        self.assertTrue(task.dispatch(lease,start_authorized=lambda _:True))
        outcome = task.finish_action(action_id=lease.action_id,intent_revision=lease.intent_revision,
                                     plan_revision=lease.plan_revision,status="completed",
                                     after=state(2,{"report.status":"ready","report.exported":False}),
                                     approved_for_learning_storage=True,
                                     learnable_facts=frozenset({"report.status"}))
        self.assertEqual(outcome.outcome,"verified")
        self.assertEqual(outcome.learning,"recorded")
        self.assertEqual(outcome.evidence.supports,1)
        self.assertEqual(task.next_action().transition.action.target,"export_button")

    def test_no_second_scheduler_for_same_window(self):
        self.task("t")
        with self.assertRaises(RuntimeError):
            self.task("other")
        self.brain.release_task("t")
        self.task("other")

    def test_stale_input_rejected(self):
        task = self.task("t")
        old = task.begin_input()
        task.begin_input()
        event = {"task_id":"t","intent_id":"i","update_type":"new_task","base_intent_revision":0}
        result = task.submit_intent(event,input_epoch=old,
                                    resolved_delta=GoalDelta(upserts=goal(**{"report.exported":True})))
        self.assertEqual(result.status,"stale_or_invalid")


class LocalModelTests(unittest.TestCase):
    def test_cloud_and_redirect_style_urls_rejected(self):
        for url in ("https://api.example.com/v1","http://127.0.0.1@other.com/v1",
                    "http://localhost/v1?proxy=remote","file:///tmp"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                LocalChatModel(url,"qwen")
        self.assertIsInstance(LocalChatModel("http://127.0.0.1:11434/v1","qwen"),LocalChatModel)


if __name__ == "__main__":
    unittest.main()
