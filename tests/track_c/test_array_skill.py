"""Internal typed option skill, authored demonstration and software authorities."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from intelligence import EvidenceFact, SkyGlideBrain, WorldState
from intelligence.dynamic_binding import array_digest
from intelligence.dynamic_skill_adapter import (ActionCapability, FactCapability, CapabilityProfile,
    ReviewedMeaning, StepMeaning, canonical_digest, inspect_research_source, matching_skills)
from test_dynamic_skill_integration import FRAMES, cond, eff, source, target, compile_skill


def example():
    payload = source()
    choices = target("combobox", "Workflow stages")
    payload["candidate"].update(objective="Set workflow stages", description="Replace ordered stage options",
        parameters={"stages": "string[]"}, preconditions=[dict(target=choices, state="visible")],
        steps=[dict(action="select", target=choices, parameter="stages", key=None, frame=0)],
        expected_effects=["Ordered stages saved"], verification=[dict(target=choices, state="visible")])
    cap = CapabilityProfile(application="board", scope_id="local", revision=1,
        actions=(ActionCapability(role="combobox", name="Workflow stages", target="board.stages",
                  operation="set_options", effect_facts=("board.order",)),),
        facts=(FactCapability(fact="board.open", kind="boolean", literals=(True,)),
               FactCapability(fact="board.order", kind="string[]", goal_verifier=True)))
    initial = (cond("board.open", True),)
    review = ReviewedMeaning(candidate_digest=canonical_digest(payload), skill_id="board.configure", version=1,
        aliases=("حدّد المراحل",), initial=initial, goal=(cond("board.order", "$slot.stages"),),
        steps=(StepMeaning(step_index=0, preconditions=initial,
                expected_effects=(eff("board.order", "$slot.stages"),), evidence_frames=(0,)),),
        review_evidence_refs=("test_only",))
    return payload, cap, review


class ArraySkillTests(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.db = Path(root) / "brain.db"
        self.brain = SkyGlideBrain(self.db)
        payload, self.cap, review = example()
        self.registry = self.brain.dynamic_skills
        record = self.brain.compile_and_register_skill(payload, frame_hashes=FRAMES, meaning=review,
            capabilities=self.cap, storage_authority=lambda *_: True)
        self.assertEqual(record.status, "candidate")
        self.t = record.template
        self.registry.decide(scope_id="local", application="board", skill_id=self.t.skill_id, version=1,
            digest=record.digest, reviewer="fixture", decision="reviewed", evidence_refs=("fixture_only",),
            review_authority=lambda *_: True, capability_authority=self.cap.supports)

    def bind(self, ident, values, observed, *, reader=True):
        task = self.brain.create_task(task_id=ident, application="board", scope_id="local", window_id="window_" + ident)
        result = task.submit_dynamic_intent(dict(task_id=ident, intent_id="intent_001",
                update_type="new_task", base_intent_revision=0), input_epoch=task.begin_input(),
            skill_id=self.t.skill_id, version=1, digest=self.t.digest(), slots={"stages":"slot_list"},
            capability_authority=self.cap.supports, slot_authority=lambda *_: True,
            read_array=(lambda *_: values) if reader else None,
            observe_array=lambda t, oid, key: observed[(t, oid, key)])
        return task, result.status

    def start(self, ident, values, observed, echo=False):
        task, status = self.bind(ident, values, observed)
        self.assertEqual(status, "accepted")
        facts = {"board.open": True}
        if echo:
            facts["board.order"] = "slot_list"
        task.observe(dict(sanitized=True, observation_id="before", window_id="window_" + ident,
                          timestamp_ms=1, application="board"),
            grounded_facts=[EvidenceFact(key=k, value=v, observation_id="before") for k,v in facts.items()],
            capture_token=task.observation_token())
        lease = task.next_action()
        self.assertEqual(lease.transition.action.arguments, {"options": "slot_list"})
        return task, lease

    def run_once(self, ident, values, actual):
        task, lease = self.start(ident, values, {(ident, "after", "board.order"):actual}, echo=True)
        self.assertTrue(task.dispatch(lease, start_authorized=lambda _: True))
        after = WorldState(application="board", scope_id="local", window_id="window_" + ident,
            timestamp_ms=2, observation_id="after", facts={"board.order":EvidenceFact(
                key="board.order", value="slot_list", observation_id="after")})
        return task.finish_action(action_id=lease.action_id, intent_revision=lease.intent_revision,
            plan_revision=lease.plan_revision, status="completed", after=after).outcome

    def test_retrieve_and_reuse_with_distinct_ordered_arabic_values(self):
        records = self.registry.available(scope_id="local", application="board", capability_authority=self.cap.supports)
        self.assertEqual(len(matching_skills("حدد المراحل", records)), 1)
        for ident, items in (("task_a", ["أول", "جاري العمل"]), ("task_b", ["قيد المراجعة", "تم", "تم"])):
            self.assertEqual(self.run_once(ident, items, items.copy()), "verified")
            self.assertNotIn(items[0].encode(), self.db.read_bytes())
        self.assertNotIn(b"slot_list", self.db.read_bytes())

    def test_independent_read_rejects_reordered_or_missing_items(self):
        self.assertEqual(self.run_once("task_c", ["A", "B"], ["B", "A"]), "unknown")
        self.assertEqual(self.run_once("task_d", ["A", "B"], ["A"]), "unknown")

    def test_mutation_after_proposal_blocks_dispatch(self):
        items = ["a", "b"]
        task, lease = self.start("task_e", items, {})
        items.reverse()
        self.assertFalse(task.dispatch(lease, start_authorized=lambda _: self.fail("mutated list")))

    def test_bad_lists_or_missing_authority_fail_closed(self):
        for bad in ([], [" "], [False], [3], [["x"]], "one", ["x"]*65, ["أ"*256]*20):
            with self.assertRaises(ValueError):
                array_digest(bad)
        self.assertEqual(self.bind("task_f", ["x"], {}, reader=False)[1], "clarify")
        self.assertEqual(self.bind("task_g", [True], {})[1], "clarify")

    def test_no_generic_array_or_flattened_text_capability(self):
        payload, cap, review = example()
        with self.assertRaises(ValueError):
            compile_skill(payload, review, cap.model_copy(update={"actions":(
                cap.actions[0].model_copy(update={"operation":"type_text"}),)}))
        payload["candidate"]["parameters"]["stages"] = "array"
        with self.assertRaises(ValueError):
            inspect_research_source(payload, frame_hashes=FRAMES)
