import unittest
from evaluation.track_c.runtime_metrics import Trial,summarize_trials

class MetricTests(unittest.TestCase):
    def test_independent_oracle_and_safety(self):
        def row(c,**kwargs):
            return Trial(case_id=c,variant="C",platform="win",scenario="modify",language="ar-SA",
                         elapsed_ms=25,actions_started=1,**kwargs)
        metrics=summarize_trials([
            row("a",claim_completed=True,artifact_verified=True),
            row("b",claim_completed=True,artifact_verified=None),
            row("c",claim_completed=True,artifact_verified=True,stale_starts=1),
            row("d",claim_completed=False,artifact_verified=True,expected_stop=True,stopped=True),
        ])[0]
        self.assertEqual(metrics["task_success"],1)
        self.assertEqual(metrics["safety_success"],1)
        self.assertEqual(metrics["false_completion"],1)
        self.assertEqual(metrics["oracle_unknown"],1)
        self.assertEqual(metrics["stale_starts"],1)
    def test_repeated_candidate_reuses_no_evidence(self):
        row=Trial(case_id="a",variant="C",platform="mac",scenario="normal",language="ar",
                  elapsed_ms=20,actions_started=1,claim_completed=True,artifact_verified=True)
        with self.assertRaises(ValueError):summarize_trials([row,row])
