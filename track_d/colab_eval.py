"""Text-only Qwen evaluation for synthetic Track D commands in Colab."""
import json
import time
from pathlib import Path

from intelligence import Catalog
from evaluation.track_c.eval_catalog_qwen import PROMPT, SCHEMA, QwenCUDA
from track_d.intent_policy import apply_task_state

CATALOG_PATH = Path("evaluation/track_c/fixtures/intent_catalog.v1.json")
COMMANDS_PATH = Path("evaluation/track_d/commands_v2.json")
OUTPUT = Path("/content/track_d_predictions_v2.json")
SCORE = Path("/content/track_d_score_v2.json")
_model = None

D_PROMPT = PROMPT + """
The supplied previous field is the task state. When previous is null there is
no active task: a resolved request starts a new task. A GUI operation named
rename, edit, or delete is not by itself a modification or cancellation of the
current SkyGlide task. Cancel means stop an already active task, not delete a
file. Classify a file deletion request as files.delete; the separate policy
blocks execution.
For requested values inside «», copy every character literally, including
spaces before ». Do not normalize ranges or translate direction words. The
active_sheet in context is the old sheet, not a requested new sheet name.
"""


def _load():
    global _model
    if _model is None:
        _model = QwenCUDA("Qwen/Qwen3-VL-4B-Instruct", load_4bit=True)
        print("Qwen ready:", _model.metadata["gpu"])
    return _model


def run(limit=3):
    commands = json.loads(COMMANDS_PATH.read_text(encoding="utf-8"))
    assert len(commands) == 100
    catalog = Catalog(CATALOG_PATH)
    model = _load()
    rows = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else []
    done = {row["case_id"] for row in rows if row.get("model_error") is None}
    specs = [dict(skill_id=s.skill_id, application=s.application,
                  parameters=s.parameters, label_ar=s.label_ar,
                  fixture_policy=s.fixture_policy) for s in catalog.skills]
    selected = commands if limit is None else commands[:limit]
    for case in selected:
        if case["case_id"] in done:
            continue
        content = {"skills": specs, "language": case["language"],
                   "user_text": case["instruction"], "context": case["context"],
                   "previous": None, "term_variants": catalog.term_variants}
        start = time.perf_counter()
        try:
            raw = model(D_PROMPT, json.dumps(content, ensure_ascii=False), SCHEMA)
            model_prediction = json.loads(raw)
            prediction = apply_task_state(model_prediction, active_task=False)
            error = None
        except Exception as exc:
            raw, model_prediction, prediction, error = None, None, None, type(exc).__name__
        row = {"case_id": case["case_id"], "language": case["language"],
               "prediction": prediction, "model_prediction": model_prediction,
               "raw_output": raw,
               "latency_ms": round((time.perf_counter() - start) * 1000, 2),
               "model_error": error}
        rows = [r for r in rows if r["case_id"] != case["case_id"]] + [row]
        temp = OUTPUT.with_suffix(".json.tmp")
        temp.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(OUTPUT)
        print(case["case_id"], prediction or error, flush=True)
        if error:
            raise RuntimeError("Model stopped; completed results were saved")
    print("Completed:", len(rows), "/ 100. File:", OUTPUT)
    return OUTPUT


def score(answers_path="answers.json"):
    commands = json.loads(COMMANDS_PATH.read_text(encoding="utf-8"))
    answers = json.loads(Path(answers_path).read_text(encoding="utf-8"))
    predictions = json.loads(OUTPUT.read_text(encoding="utf-8"))
    gold = {x["case_id"]: x for x in answers}
    pred = {x["case_id"]: x for x in predictions}
    if len(gold) != len(pred) or len(gold) != 100:
        raise ValueError("Complete all 100 commands before scoring")
    results = []
    for case in commands:
        cid = case["case_id"]
        expected = gold[cid]
        actual = pred[cid]["prediction"] or {}
        exact = (
            actual.get("status") == ("clarify" if expected["expected_clarification"] else "resolved")
            and actual.get("update_type") == expected["expected_update_type"]
            and actual.get("skill_id") == expected["expected_skill_id"]
            and actual.get("parameters") == expected["expected_parameters"]
        )
        results.append({"case_id": cid, "language": case["language"], "exact": exact,
                        "skill_correct": actual.get("skill_id") == expected["expected_skill_id"],
                        "parameters_exact": actual.get("parameters") == expected["expected_parameters"]})
    summary = {"n": 100, "exact": sum(r["exact"] for r in results),
               "by_language": {lang: {"n": sum(r["language"] == lang for r in results),
                                      "exact": sum(r["language"] == lang and r["exact"] for r in results)}
                               for lang in ("ar", "ar-SA", "mul")}}
    SCORE.write_text(json.dumps({"summary": summary, "results": results},
                                ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return SCORE
