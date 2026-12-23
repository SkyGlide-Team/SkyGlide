import json
import unittest

from intelligence import Condition, GoalDelta, ground_intent, goal_catalog, parse_intent_update
from test_adaptive import OPS
from test_core import SCOPE


class GroundingTests(unittest.TestCase):
    def setUp(self):
        self.event = parse_intent_update({"intent_id":"i2", "task_id":"t",
                                          "update_type":"modify", "base_intent_revision":1})
        self.goals = (Condition(fact="report.format",value="CSV"),
                      Condition(fact="report.month",value="نوفمبر"))
        self.calls = []

    def ground(self, result, *, approved=True, payload=None, operators=OPS):
        def fake_model(system, user, schema):
            self.calls.append((system,json.loads(user),schema))
            return result if isinstance(result,str) else json.dumps(result,ensure_ascii=False)
        return ground_intent(self.event, sanitized_payload=payload or {
            "goal":"لا خله PDF", "parameters":{}, "language":"ar-SA"},
            current_goals=self.goals, operators=operators, application="Reports", scope_id=SCOPE,
            generate_json=fake_model, approved_for_model=approved)

    def test_saudi_code_switch_structured_result(self):
        result = self.ground({"status":"resolved","delta":{"upserts":[
            {"fact":"report.format","value":"PDF"}]}})
        self.assertEqual(result.status,"resolved")
        self.assertEqual(result.delta.upserts[0].value,"PDF")
        self.assertEqual(self.calls[0][1]["intent"]["goal"],"لا خله PDF")
        self.assertEqual(set(self.calls[0][1]["goal_catalog"]["report.format"]),{"CSV","PDF"})
        self.assertIn("Saudi dialect",self.calls[0][0])

    def test_invalid_fact_or_value_fails_closed(self):
        for fact,value in [("permissions.admin",True),("report.format","DOCX"),
                           ("report.ready",1)]:
            with self.subTest(fact=fact,value=value):
                r = self.ground({"status":"resolved","delta":{"upserts":[{"fact":fact,"value":value}]}})
                self.assertEqual(r.status,"needs_clarification")
                self.assertIsNone(r.delta)

    def test_remove_unknown_goal_rejected(self):
        r = self.ground({"status":"resolved","delta":{"remove_facts":["not_existing"]}})
        self.assertEqual(r.status,"needs_clarification")

    def test_wrong_target_rejected(self):
        r = self.ground({"status":"resolved","delta":{"block_targets":["not_existing"]}})
        self.assertEqual(r.status,"needs_clarification")

    def test_ambiguous_model_result_returns_question(self):
        r = self.ground({"status":"needs_clarification","question":"تقصدين PDF أو CSV؟"})
        self.assertEqual(r.question,"تقصدين PDF أو CSV؟")

    def test_privacy_approval_required_before_inference(self):
        with self.assertRaises(PermissionError):
            self.ground({},approved=False)
        self.assertEqual(self.calls,[])

    def test_raw_media_fields_not_allowed(self):
        with self.assertRaises(ValueError):
            self.ground({},payload={"goal":"hello","video":"unsafe"})
        self.assertEqual(self.calls,[])

    def test_catalog_excludes_unapproved_and_other_scope(self):
        # Typed model copies only for fixture construction.
        operators = [OPS[0],OPS[1].model_copy(update={"status":"candidate"}),
                     OPS[2].model_copy(update={"scope_id":"other"})]
        catalog,targets = goal_catalog(operators,application="Reports",scope_id=SCOPE)
        self.assertEqual(catalog,{"report.ready":(True,)})
        self.assertEqual(targets,frozenset({"refresh"}))

    def test_unparseable_output_clarifies(self):
        r = self.ground("not JSON")
        self.assertEqual(r.status,"needs_clarification")


if __name__ == "__main__":
    unittest.main()
