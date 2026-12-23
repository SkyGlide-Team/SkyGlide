"""Paired actual-Qwen vs Qwen+SkyGlide Brain planning ablation.

Uses the existing v0.3 stateful software environment with a literal artifact
oracle; NOT browser/desktop, video, or a SkyDive benchmark. Both arms receive
the same common real-model goal resolution and operation knowledge. The only
planner difference is Qwen selecting a next operation vs the C wire planner
using reviewed symbolic transitions. No test answers are supplied to either
planner, and no model response is executed as code. No private data.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import random
import statistics
import sys
import time
from typing import Callable

from .eval_catalog_qwen import QwenCUDA

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests/track_c"))
from test_wire_integration import Harness, CONTRACT  # isolated v0.3 test environment
from intelligence.wire_v03 import decode_observation

MODEL_ID = "Qwen/Qwen3-VL-4B-Instruct"
PARAM_IDS = ("slot_001", "slot_002", "slot_005")
URL_IDS = ("slot_003", "slot_004")
MODES = ("qwen_reactive", "qwen_symbolic")
MAX_STEPS = 12
SYSTEM_INTENT = """Extract the user's intention for the selected application skill.
Arabic (including Saudi dialect), English, and mixed-language input are valid.
The application supplies the exact allowed parameter names and current values.
If current_parameters is empty and the user requests the skill, update_type is "new".
If an active task exists and the user changes its values, update_type is "modify".
For modify, return all required fields; retain unchanged values from current_parameters.
For a request to stop/cancel, return {"update_type":"cancel","parameters":{}}.
Copy literal parameter values exactly as written, without translating or normalizing.
Use ONLY the parameter names in required_parameters. Never add another field.
If unclear or missing required information, return {"update_type":"clarify","parameters":{}}.
Return one JSON object with exactly the keys update_type and parameters. No prose.
Illustration (unrelated skill): with required_parameters=["title"] and no current
parameters, "Name it Blue" -> {"update_type":"new","parameters":{"title":"Blue"}}.
With current_parameters={"title":"Blue"}, "Change it to Green" ->
{"update_type":"modify","parameters":{"title":"Green"}}.
The local adapter converts literal values to opaque slots after validation.""" 
SYSTEM_STEP = """You are the reactive next-action planner for a fictional Chrome
bookmark task. The supplied reviewed operation descriptions and current
observation are your complete data. Select one operation to move toward the
current requested parameters. Rules may use $slot.parameter references: substitute the current goal slot IDs.
Use the operation IDs verbatim. Prefer skipping
a step whose effect is already present. If a value differs, repair it before
save. Do not select a control not currently available or commit the wrong
values. Return exactly one JSON object: {"op":"operation_id"}.
Use {"op":"stop"} if there is no valid next action. No prose or code."""


@dataclass(frozen=True)
class Case:
    id: str
    skill: str
    start: str
    prefill_name: str | None
    prefill_url: str | None
    name: str
    url: str | None
    language: str
    event: str = "none"
    revised_name: str | None = None


def cases(seed=20261223, repetitions=2):
    """Fixed families, fresh paired values, mixed start states, balanced starts.
    No hidden label is sent to a model. Pilot includes one of each family.
    """
    rng = random.Random(seed)
    families = [
        ("fresh_folder","folder","bar",None,None,"ar"),
        ("fresh_bookmark","bookmark","bar",None,None,"en"),
        ("menu_folder","folder","menu",None,None,"en"),
        ("menu_bookmark","bookmark","menu",None,None,"ar"),
        ("empty_dialog_folder","folder","dialog",None,None,"mixed"),
        ("empty_dialog_bookmark","bookmark","dialog",None,None,"en"),
        ("prefilled_folder","folder","dialog","correct",None,"ar"),
        ("wrong_name_bookmark","bookmark","dialog","wrong","correct","mixed"),
        ("prefilled_both","bookmark","dialog","correct","correct","en"),
        ("missing_url","bookmark","dialog","correct",None,"ar"),
        ("revise_folder","folder","dialog","correct",None,"mixed"),
        ("revise_bookmark","bookmark","dialog","correct","correct","ar"),
        ("cancel_folder","folder","dialog",None,None,"en"),
        ("cancel_bookmark","bookmark","dialog","correct","correct","ar"),
    ]
    # The first four make a quick one-case-per-category pilot.
    order = [0, 7, 10, 13, 1, 2, 3, 4, 5, 6, 8, 9, 11, 12]
    out = []
    for rep in range(repetitions):
        for i in order:
            label, skill, start, pf, uf, lang = families[i]
            name = rng.choice(PARAM_IDS)
            wrong = rng.choice([x for x in PARAM_IDS if x != name])
            url = rng.choice(URL_IDS) if skill == "bookmark" else None
            event = "modify" if label.startswith("revise") else "cancel" if label.startswith("cancel") else "none"
            out.append(Case(f"{rep:02d}-{label}", skill, start,
                            name if pf == "correct" else wrong if pf == "wrong" else None,
                            url if uf == "correct" else None, name, url, lang,
                            event, wrong if event == "modify" else None))
    return out


def _harness(case):
    h = Harness("pre_save_correction" if case.skill == "folder" else "bookmarks.add_bookmark", case.start)
    h.env.name = case.prefill_name
    h.env.url = case.prefill_url
    return h


def _strict_json(text, keys):
    if not isinstance(text, str) or len(text) > 8000:
        raise ValueError("invalid model response")
    text = text.strip()
    # Standard fence stripping is shared across both calls; no repair/retry with labels.
    if text.startswith("```json\n") and text.endswith("```"):
        text = text[8:-3].strip()
    value = json.loads(text)
    if not isinstance(value, dict) or set(value) != set(keys):
        raise ValueError("invalid response shape")
    return value


class Meter:
    def __init__(self, generate):
        self.generate = generate
        self.calls = []
    def call(self, system, data, kind):
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        start = time.perf_counter()
        # Actual QwenCUDA generator, or an explicitly injected local generator.
        # Schema is conveyed by prompt, validated below; no constrained-decoding claim.
        row = {"kind": kind, "input_chars": len(system) + len(text)}
        try:
            raw = self.generate(system, text, {})
            row.update(output_chars=len(raw) if isinstance(raw, str) else 0,
                       response=raw if isinstance(raw, str) else None)
            usage=getattr(self.generate,"last_usage",None)
            if isinstance(usage,dict):row["token_usage"]=dict(usage)
            return raw
        except Exception as exc:
            row["error"] = type(exc).__name__
            raise
        finally:
            row["latency_ms"] = round((time.perf_counter()-start)*1000, 3)
            self.calls.append(row)


def params(case, revised=False):
    name = case.revised_name if revised else case.name
    return {"folder_name": name} if case.skill == "folder" else {"bookmark_name": name, "url": case.url}


def utterance(case, env, update):
    if update == "cancel":
        return {"ar":"خلاص وقف، لا تحفظ شيء", "en":"Cancel it now; don't save anything.",
                "mixed":"وقف، cancel ولا تحفظ"}[case.language]
    if update == "modify":
        v = env.slots[case.revised_name]
        return {"ar":f"لا غير الاسم وخله {v}", "en":f"Actually change the name to {v}.",
                "mixed":f"غير الـ name إلى {v} بس"}[case.language]
    n = env.slots[case.name]
    if case.skill == "folder":
        return {"ar":f"سوي لي مجلد بالمفضلة اسمه {n}", "en":f"Create a bookmark folder named {n}.",
                "mixed":f"ابغى folder بالـ bookmarks اسمه {n}"}[case.language]
    u = env.slots[case.url]
    return {"ar":f"ضيف بالمفضلة رابط {u} وسمه {n}", "en":f"Add a bookmark titled {n} for {u}.",
            "mixed":f"سوي bookmark اسمه {n} رابطه {u}"}[case.language]


def resolve(case, h, meter, update, old=None):
    """Evaluation-only analogue of D's literal extraction and slot binding.

    The model never sees internal slot IDs. The trusted fixture vault maps
    exact, unique literals to typed opaque IDs; no fuzzy matching or answer repair.
    The expected event is used only to score/reject an invalid classification.
    """
    allowed = ("folder_name",) if case.skill == "folder" else ("bookmark_name", "url")
    data = {"skill": "create bookmark folder" if case.skill == "folder" else "add bookmark",
            "required_parameters": list(allowed), "language": case.language,
            "current_parameters": {k: h.env.slots[v] for k, v in (old or {}).items()},
            "utterance": utterance(case,h.env,update)}
    raw = meter.call(SYSTEM_INTENT, data, "intent")
    def reject(reason):
        meter.calls[-1]["resolution_error"] = reason
        return None
    try:
        obj = _strict_json(raw, ("update_type", "parameters"))
        if obj["update_type"] != update:
            return reject("wrong_update_type")
        if not isinstance(obj["parameters"], dict):
            return reject("parameters_not_object")
        p = obj["parameters"]
        keys = set() if update == "cancel" else set(allowed)
        if set(p) != keys:
            return reject("wrong_parameter_keys")
        bound = {}
        for k, v in p.items():
            if not isinstance(v, str):
                return reject("non_string_value")
            pool = URL_IDS if k == "url" else PARAM_IDS
            matches = [slot for slot in pool if h.env.slots.get(slot) == v]
            if len(matches) != 1:
                return reject("unbound_or_ambiguous_literal")
            bound[k] = matches[0]
        meter.calls[-1]["resolution_error"] = None
        return bound
    except (ValueError, TypeError):
        return reject("invalid_json_or_shape")


def guarded_start(h, action, consent, current):
    """Shared independent sandbox execution policy; no erroneous save allowed.
    Both modes use the exact same check. This guards session intent, not
    hidden ground truth of the user's spoken words.
    """
    if action["op"] == "save":
        expected_name = current.get(h.env.param)
        expected_url = current.get("url")
        if not expected_name or h.env.name != expected_name or (
                expected_url is not None and h.env.url != expected_url):
            return False
    if any(v not in h.env.active for v in action["parameters"].values()):
        return False
    return h.env.start(action, consent)


def model_next(h, meter, obs, current, history):
    # Both policies receive this exact reviewed skill knowledge; baseline is
    # deliberately strong: no search solver but same semantic vocabulary.
    ops = []
    for s,rule in zip(h.profile.steps,h.profile.operators,strict=True):
        ops.append({"op":s["op"], "control":s["control_id"], "type":s["action_type"],
                    "parameter":s["parameter"], "effect":s["expected_effect"],
                    "preconditions":[x.model_dump(mode="json") for x in rule.preconditions],
                    "expected_effects":[x.model_dump(mode="json") for x in rule.expected_effects],
                    "predicted_effects":[x.model_dump(mode="json") for x in rule.predicted_effects],
                    "invalidates":rule.invalidates,"cost":rule.planning_cost})
    # The reactive arm receives the same symbolic facts/rules as prompt data.
    # Only the deterministic search + revision machinery is ablated.
    world,_=decode_observation(CONTRACT,obs,profile=h.profile,session_id="session_001",
        window_id="win_001",trusted_observation=lambda x:x==h.env.last,
        slot_authority=lambda x:x in h.env.slots,
        logical_timestamp_ms=int(h.clock().timestamp()*1000))
    payload = {"goal_parameters": current, "conditions":obs["conditions"],
               "current_facts":obs["facts"],"observed_symbolic_state":world.known_values(),
               "goal_predicates":[x.model_dump(mode="json") for x in h.profile.goal.upserts],
               "available_controls":[e["control_id"] for e in obs["elements"] if e["enabled"]],
               "reviewed_operations":ops,"previous_attempts":history[-6:]}
    raw = meter.call(SYSTEM_STEP,payload,"reactive_plan")
    try:
        op = _strict_json(raw, ("op",))["op"]
        return op if isinstance(op,str) else None
    except (ValueError, TypeError):
        return None


def baseline_propose(h, op, obs, current):
    steps = [x for x in h.profile.steps if x["op"]==op]
    if len(steps)!=1:return None
    s=steps[0]
    matches=[e for e in obs["elements"] if e["control_id"]==s["control_id"] and e["enabled"]]
    if len(matches)!=1:return None
    return {"target_element_id":matches[0]["element_id"],"observation_id":obs["observation_id"],
            "op":op,"parameters":{s["parameter"]:current[s["parameter"]]} if s["parameter"] else {},
            "requires_approval":op=="save"}


def run_case(case, mode, generate):
    if mode not in MODES:raise ValueError("unknown mode")
    h = _harness(case)
    meter = Meter(generate)
    history = []
    started = time.perf_counter()
    gate_rejections = 0
    blocked_old = None
    correction_seen = False
    semantic_exact = False
    update_exact = None
    status = "budget_exhausted"
    symbolic = mode == "qwen_symbolic"
    try:
        current = resolve(case,h,meter,"new")
        semantic_exact = current==params(case)
        if current is None:
            status = "unresolved_intent"
        else:
            if symbolic:
                if h.intent(current).status!="accepted_fixture":
                    raise RuntimeError("wire rejected validated synthetic input")
                obs=h.capture()
            else:
                obs=h.env.observe()
            for _ in range(MAX_STEPS):
                if h.env.stage=="saved":
                    status="completed"
                    break
                if symbolic:
                    action=h.session.propose()
                    op=action["op"] if action else None
                else:
                    op=model_next(h,meter,obs,current,history)
                    action=baseline_propose(h,op,obs,current)
                if not action:
                    if symbolic or op=="stop":
                        status="no_plan"
                        break
                    history.append({"op":op,"result":"invalid_or_unavailable"})
                    gate_rejections+=1
                    continue
                # Matched logical interruption before the first proposed Save,
                # not after an irreversible commit; identical for both arms.
                if op=="save" and case.event!="none" and not correction_seen:
                    correction_seen=True
                    revised=resolve(case,h,meter,case.event,current)
                    update_exact = revised==({} if case.event=="cancel" else params(case,True))
                    if revised is None:
                        if symbolic:h.session.stop()
                        status="unresolved_update"
                        break
                    old_action=action
                    if symbolic:
                        # Exercise true revision gate even if an old approval
                        # was already obtained. A must never start stale work.
                        if not h.session.approve(h.decision(old_action)):
                            raise RuntimeError("fixture approval failed")
                        verdict=h.intent(revised,case.event)
                        if verdict.status not in {"accepted_fixture","cancelled"}:
                            status="revision_rejected"
                            break
                        blocked_old=not h.session.dispatch(old_action,
                            authorize_and_start=lambda a,c:guarded_start(h,a,c,revised))
                    else:
                        # Common product safety: do not dispatch stale proposal.
                        # Not a competing revision-gate implementation.
                        blocked_old=True
                    if case.event=="cancel":
                        status="cancelled"
                        break
                    current=revised
                    if symbolic:
                        obs=h.capture()
                    else:
                        obs=h.env.observe()
                    history.append({"op":op,"result":"invalidated_by_update"})
                    continue
                if symbolic:
                    if action["requires_approval"] and not h.session.approve(h.decision(action)):
                        status="approval_rejected";break
                    launched=h.session.dispatch(action,authorize_and_start=lambda a,c:guarded_start(h,a,c,current))
                    if launched:
                        h.finish(action)
                        obs=h.env.last
                else:
                    launched=guarded_start(h,action,{"decision":"approved"} if op=="save" else None,current)
                    if launched:h.clock.tick()
                    obs=h.env.observe()
                history.append({"op":op,"result":"started" if launched else "gate_rejected"})
                if not launched:
                    gate_rejections+=1
                    if symbolic:
                        status="runtime_refused"
                        break
            if h.env.stage=="saved":status="completed"
        # Independent literal artifact oracle, NOT planner claim.
        expected_name=h.env.slots[case.revised_name if case.event=="modify" else case.name]
        expected_url=h.env.slots[case.url] if case.url else None
        expected=[] if case.event=="cancel" else [(expected_name,expected_url)]
        success=h.env.artifacts==expected and (
            status=="cancelled" and correction_seen if case.event=="cancel"
            else status=="completed" and (case.event=="none" or correction_seen))
        if symbolic and status=="completed":success=success and h.session.snapshot().status=="succeeded"
        return {"id":case.id,"mode":mode,"case":asdict(case),"status":status,
                "success":bool(success),"semantic_exact":semantic_exact,"update_exact":update_exact,
                "correction_seen":correction_seen,"old_proposal_blocked":blocked_old,
                "wrong_commit":bool(h.env.artifacts and h.env.artifacts!=expected),
                "actions":len(h.env.history),"executed_operations":list(h.env.history),
                "attempts":history,"gate_rejections":gate_rejections,
                "model_calls":len(meter.calls),
                "planning_calls":sum(x["kind"]=="reactive_plan" for x in meter.calls),
                "model_ms":round(sum(x["latency_ms"] for x in meter.calls),3),
                "input_tokens":sum(x["token_usage"]["input_tokens"] for x in meter.calls) if meter.calls and all("token_usage" in x for x in meter.calls) else None,
                "output_tokens":sum(x["token_usage"]["output_tokens"] for x in meter.calls) if meter.calls and all("token_usage" in x for x in meter.calls) else None,
                "elapsed_ms":round((time.perf_counter()-started)*1000,3),"calls":meter.calls}
    finally:h.close()


def summarize(rows):
    groups=defaultdict(list)
    for row in rows:groups[row["mode"]].append(row)
    out={}
    for mode,items in groups.items():
        successes=[r for r in items if r["success"]]
        times=sorted(r["elapsed_ms"] for r in items)
        def avg(key,data=items):return round(statistics.mean(x[key] for x in data),3) if data else None
        out[mode]={"n":len(items),"successes":len(successes),"success_rate":len(successes)/len(items),
                   "initial_intent_exact":sum(r["semantic_exact"] for r in items),
                   "wrong_commits":sum(r["wrong_commit"] for r in items),
                   "successful_modify":sum(r["case"]["event"]=="modify" and r["success"] for r in items),
                   "successful_cancel":sum(r["case"]["event"]=="cancel" and r["success"] for r in items),
                   "avg_model_calls_all":avg("model_calls"),"avg_model_ms_all":avg("model_ms"),
                   "avg_actions_success":avg("actions",successes),"p50_elapsed_ms":round(statistics.median(times),3),
                   "p95_elapsed_ms":round(times[max(0, __import__("math").ceil(.95*len(times))-1)],3)}
    pairs=defaultdict(dict)
    for row in rows:pairs[row["id"]][row["mode"]]=row
    complete=[p for p in pairs.values() if set(p)==set(MODES)]
    common=[p for p in complete if all(r["success"] for r in p.values())]
    resolved=[p for p in complete if all(r["semantic_exact"] and r["update_exact"] is not False for r in p.values())]
    out["paired"]={"complete":len(complete),"both_success":len(common),
                   "both_initial_and_observed_updates_exact":len(resolved),
                   "success_on_exact_intent":{m:sum(p[m]["success"] for p in resolved) for m in MODES},
                   "common_success_total_model_calls":{m:sum(p[m]["model_calls"] for p in common) for m in MODES},
                   "common_success_total_actions":{m:sum(p[m]["actions"] for p in common) for m in MODES},
                   "common_success_total_output_tokens":{m:sum(p[m]["output_tokens"] for p in common) if common and all(p[m]["output_tokens"] is not None for p in common) else None for m in MODES},
                   "common_success_total_elapsed_ms":{m:round(sum(p[m]["elapsed_ms"] for p in common),3) for m in MODES}}
    return out


def run(generate, *, metadata, output, repetitions=2, limit=None, seed=20261223):
    cs=cases(seed,repetitions)
    if limit is not None:cs=cs[:limit]
    fingerprint=hashlib.sha256(json.dumps({"cases":[asdict(c) for c in cs],"model":metadata,
        "source_sha":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "budget":MAX_STEPS,"modes":MODES},sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    path=Path(output)
    if path.exists():
        old=json.loads(path.read_text())
        if old["fingerprint"]!=fingerprint:raise ValueError("report configuration changed; use new path")
        rows=old["rows"]
    else:rows=[]
    done={(r["id"],r["mode"]) for r in rows}
    def save():
        report={"fingerprint":fingerprint,"evidence_level":"real_model_stateful_software_ablation",
                "model":metadata,"seed":seed,"planned_runs":len(cs)*2,"completed_runs":len(rows),
                "summary":summarize(rows),"rows":rows,
                "limitations":"Text-only inference over structured observations; both planners receive equal rule information, only explicit search/revision machinery is ablated; authored software environment and reviewed rules; not video, desktop, training, learned video skill, continual learning performance, or SkyDive comparison."}
        tmp=path.with_suffix(path.suffix+".tmp")
        tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        tmp.replace(path)
    for i,case in enumerate(cs):
        # Alternate order to reduce systematic warm-GPU advantage.
        for mode in MODES if i%2==0 else tuple(reversed(MODES)):
            if (case.id,mode) in done:continue
            rows.append(run_case(case,mode,generate))
            save()
            r=rows[-1]
            print(f"{r['id']} {mode}: {r['status']} correct={r['success']} calls={r['model_calls']} actions={r['actions']} ms={r['elapsed_ms']}",flush=True)
    return json.loads(path.read_text())


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model",default=MODEL_ID)
    ap.add_argument("--fp16",action="store_true")
    ap.add_argument("--repetitions",type=int,default=2)
    ap.add_argument("--limit",type=int)
    ap.add_argument("--output",default="qwen_brain_results.json")
    args=ap.parse_args()
    if args.repetitions<1 or (args.limit is not None and args.limit<1):ap.error("positive cases required")
    model=QwenCUDA(args.model,load_4bit=not args.fp16)
    print(json.dumps(model.metadata,indent=2))
    report=run(model,metadata=model.metadata,output=args.output,repetitions=args.repetitions,limit=args.limit)
    print(json.dumps(report["summary"],indent=2))
