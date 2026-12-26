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
    def test_no_new_operations_roles_or_routing(self):
        for key in ("x-operation-plans","x-control-roles","x-routing","x-intent-registry"):
            self.assertEqual(self.v.base[key],self.v.draft[key])

if __name__ == "__main__":
    unittest.main(verbosity=2)
