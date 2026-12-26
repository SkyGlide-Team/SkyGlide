"""Offline tests using the actual team v0.3 examples, no File Explorer mocks."""
import copy
import os
import unittest
from pathlib import Path
from validator_v04_draft import DraftValidator, FILE_SKILL

class DraftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v = DraftValidator(Path(os.environ["SKYGLIDE_C_ROOT"]) / "integration/bc_handoff/SkyGlide_Contracts_v0.3.json",
                               os.environ["SKYGLIDE_A_ROOT"])
    def examples(self, version):
        return [dict(copy.deepcopy(m), schema_version=version) for m in self.v.base["examples"]]
    def message(self, kind, version="0.4"):
        return next(m for m in self.examples(version) if m["message_type"] == kind)
    def test_v03_all_examples_and_trace(self):
        self.v.validate_trace(self.examples("0.3"))
    def test_v04_existing_examples_and_trace(self):
        self.v.validate_trace(self.examples("0.4"))
    def test_file_intent_allowed_only_as_slot(self):
        m = dict(self.message("IntentUpdate"), skill_id=FILE_SKILL)
        self.v.validate(m)
        for version in ("0.3","0.4"):
            for params in ({}, {"folder_name":"literal folder"}, {"folder_name":"slot_001","extra":"slot_002"}):
                with self.subTest(version=version,params=params):
                    with self.assertRaises(ValueError):
                        self.v.validate(dict(m,schema_version=version,parameters=params))
    def test_unknown_label_not_wire_skill(self):
        with self.assertRaises(ValueError):
            self.v.validate(dict(self.message("IntentUpdate"),skill_id="unknown",parameters={}))
    def test_file_execution_hard_blocked(self):
        for kind in ("Skill","Action","TaskState"):
            m = dict(self.message(kind), skill_id=FILE_SKILL)
            self.assertFalse(self.v.checker.is_valid(m))
            with self.assertRaisesRegex(ValueError,"blocked_pending_A"):
                self.v.validate(m)
    def test_old_v03_file_skill_still_rejected(self):
        with self.assertRaises(ValueError):
            self.v.validate(dict(self.message("Skill","0.3"),skill_id=FILE_SKILL))
    def test_unsupported_op_rejected(self):
        with self.assertRaises(ValueError):
            self.v.validate(dict(self.message("Action"),op="unsupported_operation"))
    def test_approval_stale_revision_rejected(self):
        t = self.examples("0.4")
        next(m for m in t if m["message_type"]=="ApprovalDecision")["intent_revision"] += 1
        with self.assertRaisesRegex(ValueError,"stale_revision"):
            self.v.validate_trace(t)
    def test_approval_wrong_action_rejected(self):
        t = self.examples("0.4")
        next(m for m in t if m["message_type"]=="ApprovalDecision")["action_id"] = "act_fff"
        with self.assertRaisesRegex(ValueError,"approval_binding"):
            self.v.validate_trace(t)
    def test_approval_denied_cannot_complete(self):
        t = self.examples("0.4")
        next(m for m in t if m["message_type"]=="ApprovalDecision")["decision"] = "denied"
        with self.assertRaises(ValueError):
            self.v.validate_trace(t)
    def test_mixed_version_trace_rejected(self):
        t = self.examples("0.4")
        t[0]["schema_version"] = "0.3"
        with self.assertRaisesRegex(ValueError,"mixed_contract_versions"):
            self.v.validate_trace(t)
    def test_existing_browser_plans_and_routing_unchanged(self):
        for sid,plan in self.v.base["x-operation-plans"].items():
            if sid.startswith("bookmarks."):
                self.assertEqual(plan,self.v.draft["x-operation-plans"][sid])
        for control,role in self.v.base["x-control-roles"].items():
            self.assertEqual(role,self.v.draft["x-control-roles"][control])
        for key in ("x-routing","x-intent-registry"):
            self.assertEqual(self.v.base[key],self.v.draft[key])
        self.assertEqual(self.v.base["definitions"]["Element"]["properties"]["role"],self.v.draft["definitions"]["Element"]["properties"]["role"])

    def test_explorer_observation_is_not_capability(self):
        note = self.v.draft["x-explorer-uia-review"]
        self.assertFalse(note["capability_manifest"])
        for kind, prop in (("Step","op"),("Element","control_id"),("Fact","predicate")):
            a=self.v.base["definitions"][kind]["properties"][prop]["enum"]
            b=self.v.draft["definitions"][kind]["properties"][prop]["enum"]
            self.assertTrue(set(a)<=set(b))
        for operation in note["proposed_create_sequence"]:
            m = dict(self.message("Action"), skill_id=FILE_SKILL, op=operation)
            self.assertFalse(self.v.checker.is_valid(m))
            with self.assertRaisesRegex(ValueError, "blocked_pending_A"):
                self.v.validate(m)

    def test_explorer_first_mutation_precedes_name_entry(self):
        note = self.v.draft["x-explorer-uia-review"]
        boundary = note["approval_boundary"]
        self.assertEqual(boundary["first_mutation"], "choose_new_folder")
        self.assertLess(note["proposed_create_sequence"].index(boundary["first_mutation"]),
                        note["proposed_create_sequence"].index("fill_folder_name"))
        self.assertTrue(boundary["require_current_action_and_intent_approval_before_first_mutation"])
        self.assertTrue(boundary["rename_is_separate_mutation"])
        self.assertTrue(boundary["no_automatic_second_create_or_delete"])

    def test_search_observed_ancestry_and_no_unconditional_enter(self):
        note = self.v.draft["x-explorer-uia-review"]
        search = note["proposed_control_ids"]["search_input"]
        self.assertEqual(search["parent_automation_id"], "FileExplorerSearchBox")
        self.assertNotEqual(search["parent_automation_id"], search["excluded_parent_automation_id"])
        self.assertTrue(note["search_observation"]["verify_query_scope_and_result_state_before_enter"])
        self.assertTrue(note["search_observation"]["existing_v03_sequence_unchanged"])
        self.assertEqual(self.v.draft["x-operation-plans"]["files.find_file"]["optional_step_indices"],[2])
        self.assertTrue(note["search_observation"]["require_exact_filename_and_resolved_parent_inside_authorized_root"])

    def create_action(self, i):
        from explorer_contract_review import STEPS
        step=STEPS[i]
        return dict(self.message("Action"),skill_id=FILE_SKILL,step_index=i,
                    op=step["op"],action_type=step["action_type"],key=step["key"],
                    expected_effect=step["expected_effect"],parameters={"folder_name":"slot_001"} if step["parameter"] else {},
                    requires_approval=i!=0,approval_id="approval_001" if i else None)

    def test_approved_ops_exact_shapes_and_hard_gate(self):
        for i in range(4):
            a=self.create_action(i)
            self.v.review_shape_only(a)
            self.assertFalse(self.v.checker.is_valid(a))
            with self.assertRaises(ValueError): self.v.review_shape_only(dict(a,op="save"))
            if i:
                with self.assertRaises(ValueError): self.v.review_shape_only(dict(a,requires_approval=False,approval_id=None))
        with self.assertRaises(ValueError):
            self.v.review_shape_only(dict(self.create_action(2),parameters={"folder_name":"raw literal"}))

    def test_create_skill_exact_plan(self):
        from explorer_contract_review import STEPS
        skill=dict(self.message("Skill"),skill_id=FILE_SKILL,application="files",preconditions=["app_is_open"],
                   steps=copy.deepcopy(STEPS),expected_effects=["folder_exact_name"])
        self.v.review_shape_only(skill)
        self.assertFalse(self.v.checker.is_valid(skill))
        skill["steps"][1]["control_id"]="save"
        with self.assertRaises(ValueError): self.v.review_shape_only(skill)

    def evidence_pair(self,find=False,final=False,n=2):
        from explorer_contract_review import CREATED,PARTIAL,FIND
        stage="search_verified" if find else "folder_final" if final else "created_pending_name"
        params={"filename":"slot_001"} if find else {"folder_name":"slot_001"}
        pred="document_found" if find else "folder_exact_name" if final else CREATED
        ev=dict(stage=stage,scope_ref="scope_001",artifact_ref="artifact_001",observed_name_ref="slot_abc",
                observed_parent_ref="dir_001",observation_id="obs_001",independent_match_count=1)
        state=dict(self.message("TaskState"),skill_id=FIND if find else FILE_SKILL,active_app="files",
                   status="completed" if find or final else PARTIAL,parameters=params,
                   total_steps=n if find else 4,completed_steps=n if find else 4 if final else 2,
                   pending_approval=None,last_observation_id="obs_001",
                   success_conditions=["document_found" if find else "folder_exact_name"],explorer_evidence=ev)
        obs=dict(self.message("Observation"),active_app="files",observation_id="obs_001",elements=[],
                 conditions=["app_is_open"],facts=[dict(predicate=pred,arguments=params if find or final else {})],explorer_evidence=copy.deepcopy(ev))
        return state,obs

    def test_partial_creation_requires_actual_artifact_evidence_shape(self):
        state,obs=self.evidence_pair()
        self.assertTrue(self.v.review_state_evidence(state,obs,expected_scope_ref="scope_001"))
        self.assertFalse(self.v.checker.is_valid(state))
        cancelled=dict(state,status="cancelled")
        with self.assertRaises(ValueError):self.v.review_shape_only(cancelled)
        no_ev=dict(state);no_ev.pop("explorer_evidence")
        with self.assertRaises(ValueError):self.v.review_shape_only(no_ev)
        with self.assertRaises(ValueError):self.v.review_state_evidence(state,obs,expected_scope_ref="scope_002")

    def test_search_completion_after_two_or_three_steps_requires_exact_fact(self):
        for n in (2,3):
            state,obs=self.evidence_pair(find=True,n=n)
            self.assertTrue(self.v.review_state_evidence(state,obs,expected_scope_ref="scope_001"))
            self.assertFalse(self.v.checker.is_valid(state))
            with self.assertRaises(ValueError):self.v.review_state_evidence(state,dict(obs,facts=[]),expected_scope_ref="scope_001")
            duplicate=copy.deepcopy(obs);duplicate["explorer_evidence"]["independent_match_count"]=2
            with self.assertRaises(ValueError):self.v.review_shape_only(duplicate)

    def test_partial_result_must_reference_fresh_post_observation(self):
        state,_=self.evidence_pair()
        m=dict(self.message("ActionResult"),status="partial_creation",error_code="cancelled",
               observation_before="obs_002",observation_after="obs_001",explorer_evidence=state["explorer_evidence"])
        self.v.review_shape_only(m)
        self.assertFalse(self.v.checker.is_valid(m))
        with self.assertRaises(ValueError):self.v.review_shape_only(dict(m,observation_after=None))
        with self.assertRaises(ValueError):self.v.review_shape_only(dict(m,observation_after="obs_003"))
        with self.assertRaisesRegex(ValueError,"missing_fresh_observation"):
            self.v.review_shape_only(dict(m,observation_before="obs_001"))

    def test_approval_bound_to_create_and_current_revision(self):
        action=self.create_action(1)
        approval=self.message("ApprovalDecision")
        for key in ("session_id","task_id","action_id","approval_id","observation_id","intent_revision","plan_revision"):
            approval[key]=action[key]
        approval["timestamp"]=action["timestamp"]
        self.assertTrue(self.v.review_approval_identity(action,approval,current_intent_revision=action["intent_revision"],current_plan_revision=action["plan_revision"]))
        with self.assertRaisesRegex(ValueError,"stale_revision"):
            self.v.review_approval_identity(action,approval,current_intent_revision=action["intent_revision"]+1,current_plan_revision=action["plan_revision"])

if __name__ == "__main__":
    unittest.main(verbosity=2)
