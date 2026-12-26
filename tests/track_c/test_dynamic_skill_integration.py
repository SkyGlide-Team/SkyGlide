"""Contract-shaped authored test inputs, not B's actual demonstrations.

Actual SQLite, production C compiler and scheduler. A/D are explicit test
authorities and observations; no claim of autonomous Windows or dialect eval.
"""
import hashlib
from pathlib import Path
import tempfile
import unittest

from intelligence import SkyGlideBrain, Condition, Effect, EvidenceFact
from intelligence.dynamic_skill_adapter import (
    ActionCapability, FactCapability, CapabilityProfile, ReviewedMeaning, StepMeaning,
    canonical_digest, compile_research_candidate, inspect_research_source, matching_skills,
)


def cond(fact, value):
    return Condition(fact=fact, value=value)


def eff(fact, value):
    return Effect(fact=fact, value=value)


def target(role, name):
    return {"role": role, "name": name}


def source():
    return {"schema_version": "research-04.1", "status": "candidate",
            "execution_allowed": False, "candidate": {
                "objective": "Export a named report", "description": "Export through the report dialog",
                "parameters": {"filename": "string"},
                "preconditions": [{"target": target("button", "Export"), "state": "visible"}],
                "steps": [
                    {"action": "click", "target": target("button", "Export"), "parameter": None, "key": None, "frame": 0},
                    {"action": "fill", "target": target("textbox", "Report name"), "parameter": "filename", "key": None, "frame": 1},
                    {"action": "click", "target": target("button", "Save"), "parameter": None, "key": None, "frame": 2},
                ],
                "expected_effects": ["A report is exported"],
                "verification": [{"target": target("button", "Export"), "state": "visible"}],
                "uncertainties": [],
            }}


def profile():
    return CapabilityProfile(application="report_app", scope_id="team.local", revision=1,
        actions=(
            ActionCapability(role="button", name="Export", target="report.export", operation="click",
                             effect_facts=("dialog.open",)),
            ActionCapability(role="textbox", name="Report name", target="report.name", operation="type_text",
                             effect_facts=("field.name",)),
            ActionCapability(role="button", name="Save", target="report.save", operation="click",
                             effect_facts=("artifact.saved_name",), invalidatable_facts=("dialog.open", "field.name")),
        ),
        facts=(
            FactCapability(fact="dialog.open", kind="boolean", literals=(True, False)),
            FactCapability(fact="field.name", kind="string"),
            FactCapability(fact="artifact.saved_name", kind="string", goal_verifier=True),
        ))


FRAMES = tuple(hashlib.sha256(f"authored_fixture_{i}".encode()).hexdigest() for i in range(3))


def meaning(payload, version=1, skill_id="reports.new_export"):
    return ReviewedMeaning(candidate_digest=canonical_digest(payload), skill_id=skill_id, version=version,
        aliases=("طلّعي التقرير", "export report"), initial=(cond("dialog.open", False),),
        goal=(cond("artifact.saved_name", "$slot.filename"),),
        steps=(
            StepMeaning(step_index=0, preconditions=(cond("dialog.open", False),),
                        expected_effects=(eff("dialog.open", True),), evidence_frames=(0,)),
            StepMeaning(step_index=1, preconditions=(cond("dialog.open", True),),
                        expected_effects=(eff("field.name", "$slot.filename"),), evidence_frames=(1,)),
            StepMeaning(step_index=2, preconditions=(cond("dialog.open", True), cond("field.name", "$slot.filename")),
                        expected_effects=(eff("artifact.saved_name", "$slot.filename"),),
                        invalidates=("dialog.open", "field.name"), evidence_frames=(2,)),
        ), review_evidence_refs=("fixture_review_1",))


def compile_skill(payload=None, review=None, cap=None, version=1, skill_id="reports.new_export"):
    payload = source() if payload is None else payload
    return compile_research_candidate(payload, frame_hashes=FRAMES,
        meaning=review or meaning(payload, version, skill_id), capabilities=cap or profile())


class AdapterTests(unittest.TestCase):
    def test_review_is_detached_and_never_resolves_uncertainty(self):
        payload = source()
        payload["candidate"]["uncertainties"] = ["No independent confirmation"]
        digest, data = inspect_research_source(payload, frame_hashes=FRAMES)
        self.assertEqual(digest, canonical_digest(payload))
        data["uncertainties"].clear()
        with self.assertRaisesRegex(ValueError, "uncertainty"):
            compile_skill(payload)
        self.assertEqual(digest, canonical_digest(payload))

    def test_review_rejects_malformed_evidence_and_uncertainties(self):
        with self.assertRaisesRegex(ValueError, "frame evidence"):
            inspect_research_source(source(), frame_hashes=("invalid",))
        for invalid in (None, [True], [""], ["a"] * 17):
            payload = source()
            payload["candidate"]["uncertainties"] = invalid
            with self.assertRaises(ValueError):
                inspect_research_source(payload, frame_hashes=FRAMES)

    def test_exact_candidate_to_inert_symbolic_skill(self):
        t = compile_skill()
        self.assertEqual(t.skill_id, "reports.new_export")
        self.assertTrue(all(o.status == "candidate" for o in t.operators))
        self.assertEqual(t.operators[1].action.arguments, {"text": "$slot.filename"})
        self.assertEqual(t.goal[0].fact, "artifact.saved_name")
        self.assertTrue(any(r.startswith("candidate:") for r in t.operators[0].evidence_refs))
        self.assertEqual(t.digest(), compile_skill().digest())

    def test_b_envelope_mutation_and_unreviewed_candidate(self):
        x = source(); r = meaning(x); x["candidate"]["objective"] = "Different report"
        with self.assertRaisesRegex(ValueError, "different candidate"):
            compile_skill(x, r)
        x = source(); x["execution_allowed"] = True
        with self.assertRaisesRegex(ValueError, "inert"):
            compile_skill(x)
        x = source(); x["candidate"]["uncertainties"] = ["Uncertain final save"]
        with self.assertRaisesRegex(ValueError, "uncertainty"):
            compile_skill(x)

    def test_unsupported_select_and_ambiguous_mapping(self):
        x = source(); x["candidate"]["steps"][1]["action"] = "select"
        with self.assertRaisesRegex(ValueError, "unsupported"):
            compile_skill(x)
        cap = profile()
        with self.assertRaises(ValueError):
            CapabilityProfile.model_validate({**cap.model_dump(), "actions": cap.actions + (cap.actions[0],)})

    def test_missing_evidence_and_missing_step(self):
        x = source(); r = meaning(x)
        with self.assertRaisesRegex(ValueError, "missing or reordered"):
            compile_skill(x, r.model_copy(update={"steps": r.steps[:-1]}))
        changed = r.steps[1].model_copy(update={"evidence_frames": (0,)})
        with self.assertRaisesRegex(ValueError, "exact step evidence"):
            compile_skill(x, r.model_copy(update={"steps": (r.steps[0], changed, r.steps[2])}))

    def test_no_visibility_only_or_unreachable_goal(self):
        x = source(); r = meaning(x)
        # A's field edit is not the independent artifact verifier.
        with self.assertRaisesRegex(ValueError, "independently observable"):
            compile_skill(x, r.model_copy(update={"goal": (cond("field.name", "$slot.filename"),)}))
        # A valid-looking but incomplete B candidate cannot reach final artifact.
        x["candidate"]["steps"].pop()
        r = meaning(x).model_copy(update={"steps": r.steps[:-1]})
        with self.assertRaisesRegex(ValueError, "not reachable"):
            compile_skill(x, r)

    def test_disallowed_effect_and_parameter_type(self):
        x = source(); r = meaning(x)
        wrong = r.steps[0].model_copy(update={"expected_effects": (eff("artifact.saved_name", "$slot.filename"),)})
        with self.assertRaisesRegex(ValueError, "cannot assert"):
            compile_skill(x, r.model_copy(update={"steps": (wrong, *r.steps[1:])}))
        x["candidate"]["parameters"]["filename"] = "number"
        with self.assertRaisesRegex(ValueError, "type mismatch"):
            compile_skill(x)

    def test_does_not_accept_raw_values_or_unknown_fact(self):
        x = source(); r = meaning(x)
        wrong = r.steps[1].model_copy(update={"expected_effects": (eff("field.name", "private_user_value"),)})
        with self.assertRaises(ValueError):
            compile_skill(x, r.model_copy(update={"steps": (r.steps[0], wrong, r.steps[2])}))


class DynamicBrainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "brain.sqlite"
        self.brain = SkyGlideBrain(self.path)
        self.registry = self.brain.dynamic_skills
        self.cap = profile()
        self.cap_enabled = True
        self.slots = {"slot_first", "slot_second"}
        self.t = compile_skill()
        self.registry.register(self.t, storage_authority=lambda t, digest: True)
        self.task = self.brain.create_task(task_id="task_novel", application=self.t.application,
                                          scope_id=self.t.scope_id, window_id="window_1")
        self.index = 0

    def capability(self, t):
        return self.cap_enabled and self.cap.supports(t)

    def slot(self, task_id, name, kind, ref):
        return (task_id, name, kind) == ("task_novel", "filename", "string") and ref in self.slots

    def review(self, t=None, decision="reviewed"):
        t = t or self.t
        return self.registry.decide(scope_id=t.scope_id, application=t.application, skill_id=t.skill_id,
                    version=t.version, digest=t.digest(), reviewer="fixture_reviewer",
                    decision=decision, evidence_refs=("fixture_evidence",),
                    review_authority=lambda *a: True, capability_authority=self.capability)

    def send(self, handle="slot_first", kind="new_task", t=None, epoch=None, revision=None):
        t = t or self.t
        epoch = self.task.begin_input() if epoch is None else epoch
        self.index += 1
        return self.task.submit_dynamic_intent(
            {"intent_id": f"intent_{self.index}", "task_id": "task_novel", "update_type": kind,
             "base_intent_revision": self.task.snapshot().intent_revision if revision is None else revision},
            input_epoch=epoch, skill_id=t.skill_id, version=t.version, digest=t.digest(),
            slots={"filename": handle}, capability_authority=self.capability, slot_authority=self.slot)

    def world(self, facts, inferred=()):
        from intelligence import WorldState
        self.index += 1; ident = f"obs_{self.index}"
        return WorldState(application=self.t.application, scope_id=self.t.scope_id, window_id="window_1",
                          observation_id=ident, timestamp_ms=self.index,
                          facts={k: EvidenceFact(key=k, value=v, observation_id=ident,
                                  source="inferred" if k in inferred else "observed") for k,v in facts.items()})

    def observe(self, facts, inferred=()):
        token = self.task.observation_token()
        self.task.controller.observe(self.world(facts, inferred), capture_token=token)

    def settle(self, lease, facts, status="completed"):
        return self.task.finish_action(action_id=lease.action_id, intent_revision=lease.intent_revision,
                    plan_revision=lease.plan_revision, status=status, after=self.world(facts),
                    approved_for_learning_storage=True, learnable_facts=frozenset({"artifact.saved_name"}))

    def accept(self):
        self.review()
        self.assertEqual(self.send().status, "accepted")

    def test_full_learned_skill_uses_existing_brain_and_verifies_actual_facts(self):
        self.accept(); self.observe({"dialog.open": False})
        lease = self.task.next_action()
        self.assertEqual(lease.transition.action.target, "report.export")
        self.assertTrue(self.task.dispatch(lease, start_authorized=lambda l: True))
        self.assertEqual(self.settle(lease, {"dialog.open": True}).outcome, "verified")
        lease = self.task.next_action()
        self.assertEqual(lease.transition.action.arguments["text"], "slot_first")
        self.assertTrue(self.task.dispatch(lease, start_authorized=lambda l: True))
        self.assertEqual(self.settle(lease, {"dialog.open": True, "field.name": "slot_first"}).outcome, "verified")
        lease = self.task.next_action()
        self.assertEqual(lease.transition.action.target, "report.save")
        self.assertTrue(self.task.dispatch(lease, start_authorized=lambda l: True))
        done = self.settle(lease, {"artifact.saved_name": "slot_first"})
        self.assertEqual(done.learning, "not_recorded")
        self.assertEqual(self.task.snapshot().status, "succeeded")
        self.assertEqual(self.task.snapshot().verified_actions, 3)
        self.assertEqual(self.brain.approved_operators(self.t.application, self.t.scope_id), ())
        self.assertNotIn(b"slot_first", self.path.read_bytes())

    def test_new_input_and_different_starting_state_skip_completed_steps(self):
        self.accept(); self.observe({"dialog.open": True, "field.name": "slot_first"})
        old = self.task.next_action()
        self.assertEqual(old.transition.action.target, "report.save")
        self.assertEqual(self.send("slot_second", "modify").status, "accepted")
        self.assertFalse(self.task.dispatch(old, start_authorized=lambda _: self.fail("stale action")))
        self.observe({"dialog.open": True, "field.name": "slot_first"})
        new = self.task.next_action()
        self.assertEqual(new.transition.action.target, "report.name")
        self.assertEqual(new.transition.action.arguments["text"], "slot_second")
        self.assertTrue(self.task.dispatch(new, start_authorized=lambda _: True))
        self.settle(new, {"dialog.open": True, "field.name": "slot_second"})
        last = self.task.next_action()
        self.assertEqual(last.transition.action.target, "report.save")
        self.assertTrue(self.task.dispatch(last, start_authorized=lambda _: True))
        self.settle(last, {"artifact.saved_name": "slot_second"})
        self.assertEqual(self.task.snapshot().status, "succeeded")
        self.assertEqual(self.task.snapshot().verified_actions, 2)

    def test_in_flight_revision_reconciles_without_restoring_old_goal(self):
        self.accept(); self.observe({"dialog.open": True})
        old = self.task.next_action()
        self.assertTrue(self.task.dispatch(old, start_authorized=lambda _: True))
        self.assertEqual(self.send("slot_second", "modify").status, "accepted")
        self.assertIsNone(self.task.next_action())
        self.settle(old, {"dialog.open": True, "field.name": "slot_first"})
        self.assertEqual(self.task.snapshot().status, "awaiting_observation")
        self.observe({"dialog.open": True, "field.name": "slot_first"})
        self.assertEqual(self.task.next_action().transition.action.arguments["text"], "slot_second")

    def test_candidate_is_inert_wrong_slot_or_untrusted_capability_fail_closed(self):
        self.assertEqual(self.send().status, "clarify")
        self.review()
        self.assertEqual(self.send("raw_private_value").status, "clarify")
        self.assertEqual(self.send("slot_unowned").status, "clarify")
        self.cap_enabled = False
        self.assertEqual(self.send().status, "clarify")
        self.assertIsNone(self.task.next_action())

    def test_retire_or_newer_review_blocks_pending_proposal(self):
        self.accept(); self.observe({"dialog.open": False})
        lease = self.task.next_action()
        newer = compile_skill(version=2)
        self.registry.register(newer, storage_authority=lambda *a: True)
        self.review(newer)
        self.assertFalse(self.task.dispatch(lease, start_authorized=lambda _: self.fail("old release")))
        self.assertIsNone(self.task.next_action())
        self.review(newer, "retired")
        self.assertEqual(self.registry.available(scope_id=self.t.scope_id, application=self.t.application,
                         capability_authority=self.capability), ())

    def test_runtime_authority_rechecked_after_proposal(self):
        self.accept(); self.observe({"dialog.open": False})
        lease = self.task.next_action(); self.slots.remove("slot_first")
        self.assertFalse(self.task.dispatch(lease, start_authorized=lambda _: self.fail("revoked slot")))
        self.assertEqual(self.task.snapshot().verified_actions, 0)

    def test_unknown_facts_and_inferred_goal_do_not_claim_success(self):
        self.accept()
        self.observe({"artifact.saved_name": "slot_first"}, inferred=("artifact.saved_name",))
        self.assertIsNone(self.task.next_action())
        self.assertEqual(self.task.snapshot().status, "no_plan")

    def test_runtime_completion_without_evidence_needs_review(self):
        self.accept(); self.observe({"dialog.open": True, "field.name": "slot_first"})
        lease = self.task.next_action()
        self.assertTrue(self.task.dispatch(lease, start_authorized=lambda _: True))
        self.assertEqual(self.settle(lease, {}).outcome, "unknown")
        self.assertEqual(self.task.snapshot().status, "needs_review")
        self.assertIsNone(self.task.next_action())

    def test_rejected_stale_or_noop_update_never_changes_binding(self):
        self.accept()
        epoch = self.task.begin_input(); latest = self.task.begin_input()
        self.assertEqual(self.send("slot_second", "modify", epoch=epoch).status, "stale_or_invalid")
        self.assertEqual(self.send("slot_first", "modify", epoch=latest).status, "stale_or_invalid")
        self.assertEqual(self.task.snapshot().intent_revision, 1)
        self.assertEqual(self.task.snapshot().goals[0].value, "slot_first")
        self.assertEqual(self.send("slot_second", "modify", epoch=latest).status, "accepted")
        self.assertEqual(self.send("slot_first", "modify").status, "stale_or_invalid")
        self.assertEqual(self.task.snapshot().goals[0].value, "slot_second")

    def test_reviewed_alternative_route_from_new_world_state(self):
        # Alternative route is explicitly evidence-reviewed, not invented at
        # execution time. A semantic target can resolve at any pixel location.
        x = source()
        x["candidate"]["steps"].insert(1, {"action": "click",
            "target": target("menuitem", "Export from menu"), "parameter": None, "key": None, "frame": 0})
        cap = self.cap
        cap = CapabilityProfile.model_validate({**cap.model_dump(),
            "facts": cap.facts + (FactCapability(fact="view.quick", kind="boolean", literals=(True, False)),
                                  FactCapability(fact="view.menu", kind="boolean", literals=(True, False))),
            "actions": cap.actions + (ActionCapability(role="menuitem", name="Export from menu",
                target="report.menu_export", operation="click", effect_facts=("dialog.open",)),)})
        r = meaning(x)
        first = r.steps[0].model_copy(update={"preconditions": (cond("dialog.open", False), cond("view.quick", True))})
        alternate = StepMeaning(step_index=1, preconditions=(cond("dialog.open", False), cond("view.menu", True)),
                            expected_effects=(eff("dialog.open", True),), evidence_frames=(0,))
        r = r.model_copy(update={"skill_id": "reports.adaptive_export", "initial": (
                                  cond("dialog.open", False), cond("view.quick", True), cond("view.menu", False)),
                    "steps": (first, alternate, r.steps[1].model_copy(update={"step_index": 2}),
                              r.steps[2].model_copy(update={"step_index": 3}))})
        self.cap = cap
        self.t = compile_skill(x, r, cap)
        self.registry.register(self.t, storage_authority=lambda *a: True); self.review()
        self.assertEqual(self.send().status, "accepted")
        self.observe({"dialog.open": False, "view.quick": False, "view.menu": True})
        lease = self.task.next_action()
        self.assertEqual(lease.transition.action.target, "report.menu_export")

    def test_registry_writer_cannot_delay_or_bypass_start_gate(self):
        import sqlite3
        from time import monotonic
        self.accept(); self.observe({"dialog.open": False})
        lease = self.task.next_action()
        with sqlite3.connect(self.path) as writer:
            writer.execute("BEGIN IMMEDIATE")
            started = monotonic()
            self.assertFalse(self.task.dispatch(lease, start_authorized=lambda _: self.fail("registry locked")))
            self.assertLess(monotonic() - started, 0.75)

    def test_new_input_during_binding_validation_does_not_commit_old_binding(self):
        self.review()
        epoch = self.task.begin_input()
        # Simulates a slow D slot check superseded by another user utterance.
        def overtaken(*args):
            self.task.begin_input()
            return True
        result = self.task.submit_dynamic_intent(
            {"intent_id":"old_input","task_id":"task_novel","update_type":"new_task","base_intent_revision":0},
            input_epoch=epoch, skill_id=self.t.skill_id, version=self.t.version,digest=self.t.digest(),
            slots={"filename":"slot_first"},capability_authority=self.capability,slot_authority=overtaken)
        self.assertEqual(result.status, "stale_or_invalid")
        self.assertEqual(self.task.snapshot().intent_revision, 0)
        self.assertIsNone(self.task._dynamic_binding)
        self.assertEqual(self.send().status,"accepted")

    def test_retrieval_outside_static_catalog_and_ambiguous_alias(self):
        self.review()
        records = self.registry.available(scope_id=self.t.scope_id, application=self.t.application,
                                          capability_authority=self.capability)
        self.assertEqual(matching_skills("طلعي التقرير", records)[0].template.skill_id, self.t.skill_id)
        self.assertEqual(matching_skills("not export report", records), ())
        t2 = compile_skill(skill_id="reports.second_export")
        self.registry.register(t2, storage_authority=lambda *a: True); self.review(t2)
        records = self.registry.available(scope_id=self.t.scope_id, application=self.t.application,
                                          capability_authority=self.capability)
        self.assertEqual(len(matching_skills("EXPORT REPORT", records)), 2)
        self.assertEqual(self.registry.available(scope_id="other.scope", application=self.t.application,
                         capability_authority=self.capability), ())


if __name__ == "__main__":
    unittest.main()
