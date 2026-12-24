import copy
import json
import unittest
from pathlib import Path
from constrained_discovery import schema, prompt, compile_wire
from novel_gateway import Blocked


def sample():
    # Authored, unrelated scenario; not a model result or evaluation reference.
    t = {"role": "textbox", "name": "Document title"}
    b = {"role": "button", "name": "Confirm"}
    return {"objective": "Rename a document", "description": "Enter a new title and confirm",
            "parameters": [{"name": "new_title", "type": "string"}],
            "preconditions": [{"target": t, "state": "visible"}],
            "steps": [{"action": "fill", "target": t, "parameter": "new_title", "key": None, "frame": 0},
                      {"action": "click", "target": b, "parameter": None, "key": None, "frame": 1}],
            "expected_effects": ["Title changes"],
            "verification": [{"target": b, "state": "hidden"}], "uncertainties": []}


class Tests(unittest.TestCase):
    def compile(self, item):
        return compile_wire(json.dumps(item), 2)

    def blocked(self, edit, reason):
        item = sample()
        edit(item)
        with self.assertRaisesRegex(Blocked, reason):
            self.compile(item)

    def test_lossless(self):
        item = sample()
        result = self.compile(item)
        expected = copy.deepcopy(item)
        expected["parameters"] = {"new_title": "string"}
        self.assertEqual(result["candidate"], expected)
        self.assertFalse(result["execution_allowed"])

    def test_literal_value(self):
        self.blocked(lambda x: x["steps"][0].update(parameter="Fixed title"), "slot")

    def test_duplicate_slot(self):
        self.blocked(lambda x: x["parameters"].append(x["parameters"][0]), "wire_parameter")

    def test_unused_slot(self):
        self.blocked(lambda x: x["parameters"].append({"name": "control", "type": "string"}), "unused_parameter")

    def test_bad_target(self):
        self.blocked(lambda x: x["verification"][0]["target"].update(role="text"), "target")

    def test_bad_condition(self):
        self.blocked(lambda x: x["verification"][0].update(state="checked"), "condition_role")

    def test_bad_action_role(self):
        self.blocked(lambda x: x["steps"][0]["target"].update(role="button"), "fill_role")

    def test_out_of_range(self):
        self.blocked(lambda x: x["steps"][1].update(frame=2), "action_or_frame")

    def test_uncertain(self):
        self.blocked(lambda x: x["uncertainties"].append("Action not observed"), "uncertain_candidate")

    def test_private_text(self):
        self.blocked(lambda x: x.update(description="Contact fake@example.invalid"), "description")

    def test_empty_steps(self):
        self.blocked(lambda x: x.update(steps=[]), "steps")

    def test_duplicate_json(self):
        with self.assertRaises(Blocked):
            compile_wire('{"objective":"a","objective":"b"}', 2)

    def test_schema(self):
        s = schema(12)
        self.assertFalse(s["additionalProperties"])
        self.assertEqual(s["properties"]["steps"]["items"]["properties"]["frame"]["maximum"], 11)
        self.assertNotIn("Review status", prompt())
        self.assertNotIn("Ready", prompt())

    def test_historical_results_not_repaired(self):
        evidence = Path("nb04_blind_experiment_evidence.json")
        if not evidence.exists():
            self.skipTest("Historical evidence not bundled in this runtime")
        for row in json.loads(evidence.read_text(encoding="utf-8"))["attempts"]:
            with self.assertRaises(Blocked):
                compile_wire(json.dumps(row["output"]), 12)


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    raise SystemExit(not result.wasSuccessful())
