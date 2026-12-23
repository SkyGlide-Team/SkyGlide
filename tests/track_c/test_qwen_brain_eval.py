"""Evaluator plumbing tests only. Never use deterministic stand-ins as results."""
import json
import unittest
from evaluation.track_c.eval_qwen_brain import cases, run_case, summarize

def stand_in(system,user,schema):
    p=json.loads(user)
    if "utterance" in p:
        text=p["utterance"]
        old=p["current_parameters"]
        if "cancel" in text.lower() or "وقف" in text or "Cancel" in text:
            return '{"update_type":"cancel","parameters":{}}'
        # Simulated literal extraction, not model-performance evidence.
        names=("المشروع الجديد", "المشاريع", "دراسة")
        name=next(v for v in names if v in text)
        n="folder_name" if "folder" in p["skill"] else "bookmark_name"
        if old:
            return json.dumps({"update_type":"modify","parameters":dict(old,**{n:name})})
        out={n:name}
        if n=="bookmark_name":out["url"]=next(v for v in ("https://example.invalid/a","https://example.invalid/b") if v in text)
        return json.dumps({"update_type":"new","parameters":out})
    state=p["observed_symbolic_state"]; goal=p["goal_parameters"]
    for item in p["reviewed_operations"]:
        conditions=item["preconditions"]
        def substitute(v):
            return goal[v[len("$slot."):]] if isinstance(v,str) and v.startswith("$slot.") else v
        if all(state.get(c["fact"])==substitute(c["value"]) for c in conditions):
            if not all(state.get(e["fact"])==substitute(e["value"]) for e in item["expected_effects"]):
                return json.dumps({"op":item["op"]})
    return '{"op":"stop"}'

class EvalPlumbing(unittest.TestCase):
    def test_pilot_both_modes(self):
        rows=[run_case(c,m,stand_in) for c in cases()[:4] for m in ("qwen_reactive","qwen_symbolic")]
        self.assertTrue(all(r["success"] for r in rows),[(r["id"],r["mode"],r["status"]) for r in rows])
        self.assertTrue(all(r["model_calls"]>0 for r in rows))
        self.assertTrue(all(r["planning_calls"]==0 for r in rows if r["mode"]=="qwen_symbolic"))
        self.assertEqual(summarize(rows)["paired"]["both_success"],4)
    def test_invalid_model_response_fails_closed(self):
        for m in ("qwen_reactive","qwen_symbolic"):
            row=run_case(cases()[0],m,lambda *args:"invalid")
            self.assertFalse(row["success"])
            self.assertEqual(row["actions"],0)
            self.assertEqual(row["status"],"unresolved_intent")

    def test_literal_binding_and_fail_closed(self):
        case=cases()[0]
        # Actual v1 Qwen response: correct literal but incorrect update type.
        bad=['{"update_type":"modify","parameters":{"folder_name":"دراسة"}}',
             '{"update_type":"new","parameters":{"folder_name":"slot_005"}}',
             '{"update_type":"new","parameters":{"folder_name":"دراسة","url":"https://example.invalid/a"}}',
             '{"update_type":"new","parameters":{"folder_name":"unseen"}}']
        for raw in bad:
            row=run_case(case,"qwen_symbolic",lambda *args:raw)
            self.assertEqual(row["status"],"unresolved_intent")
            self.assertEqual(row["actions"],0)
            self.assertIsNotNone(row["calls"][0]["resolution_error"])
        row=run_case(case,"qwen_symbolic",lambda *args:'{"update_type":"new","parameters":{"folder_name":"دراسة"}}')
        self.assertTrue(row["success"])
        self.assertTrue(row["semantic_exact"])
        self.assertIsNone(row["calls"][0]["resolution_error"])

    def test_all_families_with_standin(self):
        rows=[run_case(c,m,stand_in) for c in cases(repetitions=2) for m in ("qwen_reactive","qwen_symbolic")]
        self.assertTrue(all(r["success"] for r in rows),[(r["id"],r["mode"],r["status"]) for r in rows if not r["success"]])

    def test_wrong_revision_is_a_scored_failure_not_suite_crash(self):
        case=next(c for c in cases() if c.id=="00-revise_bookmark")
        def unchanged(system,user,schema):
            data=json.loads(user)
            if "utterance" in data and data["current_parameters"]:
                return json.dumps({"update_type":"modify","parameters":data["current_parameters"]})
            return stand_in(system,user,schema)
        baseline=run_case(case,"qwen_reactive",unchanged)
        symbolic=run_case(case,"qwen_symbolic",unchanged)
        self.assertFalse(baseline["success"])
        self.assertTrue(baseline["wrong_commit"])
        self.assertFalse(symbolic["success"])
        self.assertFalse(symbolic["update_exact"])
        self.assertEqual(symbolic["status"],"revision_rejected")
        self.assertEqual(symbolic["actions"],0)
        self.assertFalse(symbolic["wrong_commit"])

if __name__=="__main__":unittest.main()
