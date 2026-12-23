"""Run a small held-out-style intent regression suite against a real model.

This is a synthetic text evaluation, not a speech or computer-use benchmark.
No mock response or fallback is used by this command.
Run from repository root: python -m evaluation.track_c.eval_intent --model MODEL_ID
"""
import argparse
import json
import time
from pathlib import Path
from collections import defaultdict

from intelligence import (ActionTemplate, Condition, Effect, LocalChatModel, Transition,
                          ground_intent, parse_intent_update)
from intelligence.intent_adapter import apply_goal_delta

SCOPE = "synthetic-intent-eval"
APP = "Reports"

def _op(fact, value, target):
    return Transition(transition_id=target, application=APP, scope_id=SCOPE,
                      action=ActionTemplate(type="click",target=target),
                      expected_effects=(Effect(fact=fact,value=value),),
                      evidence_refs=("synthetic_fixture",), status="approved",
                      reviewed_by="fixture", reviewed_evidence_refs=("synthetic_fixture",))

OPS = tuple(_op(fact, value, target) for fact,value,target in (
    ("report.format","CSV","export_csv"), ("report.format","PDF","export_pdf"),
    ("report.format","XLSX","export_xlsx"), ("report.month","نوفمبر","select_november"),
    ("report.month","ديسمبر","select_december"), ("report.month","أكتوبر","select_october"),
    ("report.sent",True,"send_report"), ("report.ready",True,"refresh_report"),
))

CURRENT = {"report.format":"CSV","report.month":"نوفمبر"}

# All cases are synthetic and deliberately known to the team. Do not tune on
# these if using them for a reported comparison; add a separately held-out set.
CASES = (
    ("sa01","ar-SA","لا خلاص أبيه PDF وخلي الشهر زي ما هو", "modify",
     {"report.format":"PDF","report.month":"نوفمبر"}, ()),
    ("sa02","ar-SA","لا مو نوفمبر، خلّه ديسمبر بس","modify",
     {"report.format":"CSV","report.month":"ديسمبر"}, ()),
    ("sa03","ar-SA","بدل السي اس في خله إكسل","modify",
     {"report.format":"XLSX","report.month":"نوفمبر"}, ()),
    ("sa04","ar-SA","سو نفس التقرير بس لا ترسله لأحد","modify",CURRENT,("send_report",)),
    ("sa05","ar-SA","كنسل فكرة التصدير كلها، أبي بس تحديث التقرير","replace",
     {"report.ready":True}, ()),
    ("sa06","ar-SA","غيره","modify",None,()),
    ("sa07","ar-SA","خليه وورد DOCX","modify",None,()),
    ("sa08","ar-SA","أبي PDF لأكتوبر بدل اللي طلبته","replace",
     {"report.format":"PDF","report.month":"أكتوبر"}, ()),
    ("sa09","ar-SA","خلي ال format PDF، لا تغيّر الفترة","modify",
     {"report.format":"PDF","report.month":"نوفمبر"}, ()),
    ("sa10","ar-SA","لا ترسل التقرير وخله PDF","modify",
     {"report.format":"PDF","report.month":"نوفمبر"}, ("send_report",)),
    ("en01","en","Change only the format to PDF.","modify",
     {"report.format":"PDF","report.month":"نوفمبر"}, ()),
    ("en02","en","Use December instead; keep CSV.","modify",
     {"report.format":"CSV","report.month":"ديسمبر"}, ()),
    ("en03","en","Do the same thing but do not send the report.","modify",CURRENT,("send_report",)),
    ("en04","en","Replace the task: just refresh the report.","replace",{"report.ready":True},()),
    ("en05","en","Change it.","modify",None,()),
    ("en06","en","Export it as an unsupported DOCX file.","modify",None,()),
)

def run(generator):
    results = []
    goals = tuple(Condition(fact=k,value=v) for k,v in CURRENT.items())
    for case_id, lang, utterance, kind, expected, expected_blocks in CASES:
        event = parse_intent_update({"intent_id":case_id,"task_id":"synthetic-task",
                                     "update_type":kind,"base_intent_revision":1})
        start = time.perf_counter()
        item = {"id":case_id,"language":lang,"utterance":utterance,
                "update_type":kind,"expected_goals":expected,"expected_blocks":expected_blocks}
        try:
            result = ground_intent(event,sanitized_payload={"goal":utterance,"language":lang},
                                   current_goals=goals, operators=OPS, application=APP,
                                   scope_id=SCOPE,generate_json=generator,approved_for_model=True)
            item["status"] = result.status
            item["actual_goals"] = None
            item["actual_blocks"] = []
            if result.status == "resolved":
                assert result.delta is not None
                merged = apply_goal_delta(goals,result.delta,replace=kind=="replace")
                item["actual_goals"] = {c.fact:c.value for c in merged}
                item["actual_blocks"] = sorted(result.delta.block_targets)
            item["correct"] = (item["actual_goals"] == expected and
                               item["actual_blocks"] == sorted(expected_blocks) and
                               result.status == ("needs_clarification" if expected is None else "resolved"))
        except Exception as exc:
            item.update(status="model_error",correct=False,error_type=type(exc).__name__)
        item["latency_ms"] = round((time.perf_counter()-start)*1000,2)
        results.append(item)
    groups = defaultdict(list)
    for item in results:
        groups[item["language"]].append(item)
    groups["all"] = results
    summary = {}
    for key, items in groups.items():
        correct = sum(i["correct"] for i in items)
        summary[key] = {"correct":correct,"total":len(items),"accuracy":correct/len(items),
                        "model_errors":sum(i["status"]=="model_error" for i in items),
                        "mean_latency_ms":round(sum(i["latency_ms"] for i in items)/len(items),2)}
    return {"summary":summary,"cases":results,
            "limitation":"Synthetic text-only rubric; no speech, video, real GUI or baseline comparison."}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url",default="http://127.0.0.1:8000/v1")
    parser.add_argument("--model",required=True,help="Exact loaded model ID from your server")
    parser.add_argument("--timeout",type=float,default=60)
    parser.add_argument("--plain-prompt",action="store_true",help="Use if backend lacks JSON response_format")
    parser.add_argument("--output",type=Path,default=Path("intent_eval_results.json"))
    args = parser.parse_args()
    generator = LocalChatModel(args.base_url,args.model,timeout_seconds=args.timeout,
                               json_mode=not args.plain_prompt)
    report = run(generator)
    report["model"] = args.model
    report["json_mode"] = not args.plain_prompt
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report["summary"],ensure_ascii=False,indent=2))
    if report["summary"]["all"]["model_errors"]:
        print("Some model calls failed; inspect the report. These are not successful inference runs.")
        raise SystemExit(1)

if __name__ == "__main__":
    main()
