import unittest
import tempfile
from pathlib import Path
from intelligence import (
    ActionTemplate, Condition, EvidenceFact, KnowledgeStore, build_world_state,
    compile_skill, plan, propose_transition, verify_effects,
)

SCOPE = "synthetic-demo"
SKILL = {
    "skill_id": "report", "skill_version": 1, "application": "Reports",
    "parameters": [],
    "steps": [
        {"step_id": "refresh", "action": "click", "target": "refresh_button",
         "preconditions": [{"fact":"report.status","operator":"equals","value":"dirty"}],
         "expected_effects": [{"fact":"report.status","value":"ready"}]},
        {"step_id":"export", "action":"click", "target":"export_button",
         "preconditions":[{"fact":"report.status","operator":"equals","value":"ready"},
                          {"fact":"report.exported","operator":"equals","value":False}],
         "expected_effects":[{"fact":"report.exported","value":True}]},
    ],
    "evidence_refs": ["synthetic-demo-1"],
}
GOAL = (Condition(fact="report.exported",value=True),)


def state(number, facts, *, source="observed", sanitized=True, window="w1", scope=SCOPE):
    obs = {"observation_id": f"obs_{number}", "application": "Reports", "window_id": window,
           "timestamp_ms": number * 100, "sanitized": sanitized,
           "elements": [{"element_id":"e1","label":"تحديث"}]}
    return build_world_state(obs, scope_id=scope, grounded_facts=[
        EvidenceFact(key=k, value=v, observation_id=obs["observation_id"],
                     element_ids=("e1",), source=source) for k,v in facts.items()])


class TrackCTests(unittest.TestCase):
    def test_existing_postcondition_is_not_a_new_verified_effect(self):
        op = compile_skill(SKILL, scope_id=SCOPE)[-1]
        facts = {"report.exported": True}
        self.assertEqual(verify_effects(op, state(1, facts), state(2, facts)), "unknown")

    def test_duplicate_element_identity_is_ambiguous(self):
        with self.assertRaises(ValueError):
            build_world_state(dict(sanitized=True, observation_id="obs", window_id="win",
                                  application="Reports", timestamp_ms=1,
                                  elements=[{"element_id": "x"}] * 2),
                              scope_id=SCOPE, grounded_facts=[])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "knowledge.sqlite"
        self.db = KnowledgeStore(self.path)
        self.candidates = compile_skill(SKILL, scope_id=SCOPE)
        for item in self.candidates:
            self.db.add_candidate(item, approved_for_storage=True)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def approve_all(self):
        return tuple(self.db.review(c.transition_id, reviewer="synthetic-test-reviewer",
                                   approve=True, reviewed_evidence_refs=("synthetic-test-evidence",),
                                   expected_revision=1) for c in self.candidates)

    def test_unsanitized_observation_is_rejected(self):
        with self.assertRaises(ValueError):
            state(1, {"status": "ready"}, sanitized=False)

    def test_reject_unknown_element(self):
        obs = {"observation_id":"o","application":"Reports","window_id":"w","timestamp_ms":1,
               "sanitized":True,"elements":[]}
        with self.assertRaises(ValueError):
            build_world_state(obs,scope_id=SCOPE,grounded_facts=[
                EvidenceFact(key="x",value=True,observation_id="o",element_ids=("invalid",))])

    def test_candidates_cannot_drive_planning(self):
        result = plan(state(1, {"report.status":"ready","report.exported":False}), GOAL,
                      self.candidates)
        self.assertEqual(result.status, "no_plan")

    def test_search_and_skip_already_satisfied_step(self):
        operators = self.approve_all()
        dirty = state(1, {"report.status":"dirty","report.exported":False})
        ready = state(2, {"report.status":"ready","report.exported":False})
        self.assertEqual([t.action.target for t in plan(dirty,GOAL,operators).transitions],
                         ["refresh_button","export_button"])
        self.assertEqual([t.action.target for t in plan(ready,GOAL,operators).transitions],
                         ["export_button"])
        self.assertEqual(dirty.known_values()["report.exported"], False)

    def test_goal_already_satisfied(self):
        self.assertEqual(plan(state(1,{"report.exported":True}),GOAL,[]).status,
                         "goal_satisfied")

    def test_unknown_and_inferred_facts_not_treated_as_true(self):
        operators = self.approve_all()
        self.assertEqual(plan(state(1,{"report.exported":False}),GOAL,operators).status,"no_plan")
        self.assertEqual(plan(state(2,{"report.status":"ready","report.exported":False},
                                    source="inferred"),GOAL,operators).status, "no_plan")

    def test_boolean_is_not_integer(self):
        operators = self.approve_all()
        self.assertEqual(plan(state(1,{"report.status":"ready","report.exported":0}),GOAL,
                              operators).status,"no_plan")

    def test_scope_isolation(self):
        operators = self.approve_all()
        self.assertEqual(plan(state(1,{"report.status":"ready","report.exported":False},
                                    scope="other"),GOAL,operators).status,"no_plan")

    def test_budget(self):
        operators = self.approve_all()
        self.assertEqual(plan(state(1,{"report.status":"dirty","report.exported":False}),
                              GOAL,operators,max_depth=1).status, "budget_exhausted")

    def test_verification_uses_new_actual_evidence(self):
        op = self.approve_all()[1]
        before = state(1,{"report.exported":False})
        self.assertEqual(verify_effects(op,before,state(2,{"report.exported":True})), "verified")
        self.assertEqual(verify_effects(op,before,state(2,{"report.exported":False})), "mismatch")
        self.assertEqual(verify_effects(op,before,state(2,{})), "unknown")
        self.assertEqual(verify_effects(op,before,before), "unknown")
        self.assertEqual(verify_effects(op,before,state(2,{"report.exported":True},window="w2")),
                         "unknown")

    def test_learning_candidate_needs_review(self):
        before = state(1,{"report.status":"dirty"})
        after = state(2,{"report.status":"ready"})
        candidate = propose_transition(before,ActionTemplate(type="click",target="refresh_button"),
                                       after,action_id="act_01",
                                       learnable_facts=frozenset({"report.status"}))
        self.assertEqual(candidate.status,"candidate")
        self.assertEqual(candidate.expected_effects[0].value,"ready")
        self.assertEqual(propose_transition(before,ActionTemplate(type="click",target="refresh_button"),
                                            after,action_id="act_01",learnable_facts=frozenset()),None)
        with self.assertRaises(ValueError):
            propose_transition(before,ActionTemplate(type="click",target="refresh_button"),
                               state(2,{"report.status":"ready"},window="w2"),action_id="act_01",
                               learnable_facts=frozenset({"report.status"}))

    def test_continual_learning_changes_available_plan(self):
        before = state(1,{"dialog.open":False,"report.exported":False})
        after = state(2,{"dialog.open":True,"report.exported":False})
        goal = (Condition(fact="dialog.open",value=True),)
        self.assertEqual(plan(before,goal,self.db.active(application="Reports",scope_id=SCOPE)).status,
                         "no_plan")
        candidate = propose_transition(before,ActionTemplate(type="click",target="open_dialog"),
                                       after,action_id="act_learn",
                                       learnable_facts=frozenset({"dialog.open"}))
        self.db.add_candidate(candidate,approved_for_storage=True)
        self.assertEqual(plan(before,goal,self.db.active(application="Reports",scope_id=SCOPE)).status,
                         "no_plan")
        self.db.review(candidate.transition_id,reviewer="synthetic-reviewer",approve=True,
                       reviewed_evidence_refs=("synthetic-observed-transition",),expected_revision=1)
        result = plan(before,goal,self.db.active(application="Reports",scope_id=SCOPE))
        self.assertEqual(result.status,"planned")
        self.assertEqual(result.transitions[0].action.target,"open_dialog")
        # Search alone does not mutate the actual state or mark the goal completed.
        self.assertFalse(before.known_values()["dialog.open"])

    def test_storage_authorization_required(self):
        with self.assertRaises(PermissionError):
            self.db.add_candidate(self.candidates[0],approved_for_storage=False)

    def test_revisions_persist_and_stale_update_rejected(self):
        op = self.approve_all()[0]
        with self.assertRaises(ValueError):
            self.db.review(op.transition_id,reviewer="reviewer",approve=False,
                           reviewed_evidence_refs=("safe-evidence",),expected_revision=1)
        self.db.review(op.transition_id,reviewer="reviewer",approve=False,
                       reviewed_evidence_refs=("safe-evidence",),expected_revision=2)
        with KnowledgeStore(self.path) as reopened:
            self.assertEqual(reopened.get(op.transition_id).revision,3)
            self.assertNotIn(op.transition_id,[t.transition_id for t in
                                             reopened.active(application="Reports",scope_id=SCOPE)])

    def test_skill_parameter_binding(self):
        skill = {**SKILL,"parameters":[{"name":"month","type":"string","required":True}],
                 "steps":[{"step_id":"pick","action":"type_text","target":"month_input",
                           "arguments":{"text":{"parameter":"month"}},
                           "expected_effects":[{"fact":"report.month","value":{"parameter":"month"}}]}]}
        with self.assertRaises(ValueError):
            compile_skill(skill,scope_id=SCOPE)
        bound = compile_skill(skill,scope_id=SCOPE,parameters={"month":"نوفمبر"})[0]
        self.assertEqual(bound.action.arguments["text"],"نوفمبر")

if __name__ == "__main__":
    unittest.main()
