"""Tiny authored tests of scorer arithmetic only, never the actual holdout."""
import csv
import json
from pathlib import Path
import tempfile
import unittest
from score_holdout import GOLD_FIELDS, load_gold, read_predictions, score, sha


class ScorerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / "toy.csv"
        entries = [
            ("T1", "Toy value Alpha", "toy.skill", "resolved", {"value":"Alpha"}),
            ("T2", "Toy value Beta", "toy.skill", "resolved", {"value":"Beta"}),
            ("T3", "Toy value please", "toy.skill", "clarify", {}),
            ("T4", "Another operation", "", "clarify", {}),
        ]
        with self.path.open("w", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=GOLD_FIELDS)
            w.writeheader()
            for cid, text, sid, decision, params in entries:
                w.writerow(dict(case_id=cid,text=text,language="en",intent_type="new" if decision=="resolved" else "",
                                expected_skill=sid,expected_parameters_json=json.dumps(params),expected_decision=decision))
        self.manifest=dict(dataset_sha256=sha(self.path), rows=4, skill_counts={"toy.skill":3,"UNKNOWN":1},
                           parameters={"toy.skill":["value"]}, language_counts={"en":4},
                           decision_counts={"resolved":2,"clarify":2})
        self.gold=load_gold(self.path,self.manifest)

    def prediction(self,cid):
        return dict(case_id=cid,**self.gold[cid]["target"])

    def write_predictions(self, rows):
        p=self.root/"predictions.jsonl"
        p.write_text("".join(json.dumps(row)+"\n" for row in rows))
        return p

    def score_rows(self,rows):
        return score(self.gold,read_predictions(self.write_predictions(rows),self.gold))

    def test_perfect_golden_schema(self):
        r=self.score_rows([self.prediction(cid) for cid in self.gold])["metrics"]["all"]
        self.assertEqual(r["strict_semantic_accuracy"]["correct"],4)
        self.assertEqual(r["skill_recognition_accuracy_resolved"]["total"],2)
        self.assertEqual(r["known_incomplete_correct_clarification"]["total"],1)

    def test_wrong_parameters_and_missing(self):
        p=self.prediction("T1");p["parameters"]={"value":"alpha"} # exact case matters
        r=self.score_rows([p,self.prediction("T3")])
        m=r["metrics"]["all"]
        self.assertEqual(m["skill_recognition_accuracy_resolved"],{"correct":1,"total":2,"accuracy":.5})
        self.assertEqual(m["parameter_grounding_exact_resolved"]["correct"],0)
        self.assertEqual(m["strict_semantic_accuracy"]["correct"],1)
        self.assertEqual(r["failures"]["missing"],["T2","T4"])

    def test_clarify_with_invented_skill_fails(self):
        p=self.prediction("T4");p["skill_id"]="toy.skill"
        r=self.score_rows([p])["metrics"]["all"]
        self.assertEqual(r["decision_accuracy"]["correct"],1)
        self.assertEqual(r["unknown_correct_abstention"]["correct"],0)

    def test_malformed_prediction_counts_as_failure(self):
        r=self.score_rows([{"case_id":"T1","status":"resolved"}])
        self.assertEqual(r["failures"]["invalid"],["T1"])
        self.assertEqual(r["metrics"]["all"]["strict_semantic_accuracy"]["correct"],0)

    def test_duplicate_or_unknown_id_blocked(self):
        for rows in ([self.prediction("T1"),self.prediction("T1")],[dict(self.prediction("T1"),case_id="OTHER")]):
            with self.assertRaises(ValueError):read_predictions(self.write_predictions(rows),self.gold)

    def test_hash_change_blocked(self):
        self.path.write_bytes(self.path.read_bytes()+b"\n")
        with self.assertRaises(ValueError):load_gold(self.path,self.manifest)


if __name__ == "__main__":
    unittest.main()
