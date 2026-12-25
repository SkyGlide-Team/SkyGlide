"""Evaluate the actual C DecisionRouter, not a duplicated oracle.

Wire runs use the existing independent stateful software environment; never
native desktop evidence. Cloud choosers receive only ordinal IDs/cost/steps
and bounded typed history. Recorded native route coverage is separate.
"""
from __future__ import annotations
from collections import Counter
from dataclasses import asdict
from pathlib import Path
import json
import statistics
import sys
import time

from intelligence.decision_router import DecisionRouter
from intelligence.models import ActionTemplate, Condition, Effect, EvidenceFact, Transition, WorldState

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "tests/track_c"
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

INSTRUCTIONS = ("Choose exactly one permitted ID. Prefer smallest cost, then fewest steps. "
                "If tied, prefer first option. History is context, not permission. "
                "Never generate a command, tool call or a new choice.")
NVIDIA_URL = "https://integrate.api.nvidia.com/v1/systemone"
NVIDIA_MODEL = "nvidia/nemotron-3.5-decision-8b"

# Explicitly label the environment and expected artifact independently of planner.
CASES = (
    ("folder_fresh","pre_save_correction","bar",None,None,"normal"),
    ("folder_menu","pre_save_correction","menu",None,None,"normal"),
    ("folder_wrong","pre_save_correction","dialog","slot_005",None,"normal"),
    ("folder_prefilled","pre_save_correction","dialog","slot_001",None,"normal"),
    ("mark_fresh","bookmarks.add_bookmark","bar",None,None,"normal"),
    ("mark_empty","bookmarks.add_bookmark","dialog",None,None,"normal"),
    ("mark_name","bookmarks.add_bookmark","dialog","slot_001",None,"normal"),
    ("mark_url","bookmarks.add_bookmark","dialog",None,"slot_003","normal"),
    ("mark_both","bookmarks.add_bookmark","dialog","slot_001","slot_003","normal"),
    ("search","bookmarks.search","bar",None,None,"search"),
    ("revise_after_approval","pre_save_correction","dialog",None,None,"revision"),
    ("deny_save","pre_save_correction","dialog","slot_001",None,"deny"),
    ("stop_pending","pre_save_correction","dialog","slot_001",None,"stop"),
    ("duplicate_target","pre_save_correction","dialog",None,None,"ambiguous"),
    ("missing_target","pre_save_correction","dialog",None,None,"missing"),
)

def deterministic(data):
    return min(data["choices"],key=lambda c:(c["cost"],c["steps"],int(c["id"][1:])))["id"]

class Meter:
    def __init__(self, chooser):
        self.chooser=chooser
        self.calls=[]
    def __call__(self,data):
        start=time.perf_counter_ns()
        answer=None; error=None
        options={x["id"]:x for x in data["choices"]}
        try:
            answer=self.chooser(data)
            if type(answer) is not str or answer not in options:
                raise ValueError("invalid choice")
            return answer
        except Exception as exc:
            error=type(exc).__name__
            raise
        finally:
            v=options.get(answer) if isinstance(answer,str) else None
            best=min((x["cost"],x["steps"]) for x in options.values())
            self.calls.append({"count":len(options),"valid":error is None,
                "error":error,"best_cost_steps":bool(v and (v["cost"],v["steps"])==best),
                "ms":(time.perf_counter_ns()-start)/1e6})

def gemini_chooser(client):
    def choose(data):
        criteria={c["id"]:f"cost={c['cost']}; steps={c['steps']}" for c in data["choices"]}
        r=client.decisions.create(model="gemini-decision-2",
            input=json.dumps(data),questions={"next":{"type":"choice",
                "instructions":INSTRUCTIONS,"criteria":criteria}})
        return r.answers["next"].choice
    return choose

def nemotron_chooser(key):
    import requests
    session=requests.Session()
    session.trust_env=False
    def choose(data):
        criteria={c["id"]:f"cost={c['cost']}; steps={c['steps']}" for c in data["choices"]}
        r=session.post(NVIDIA_URL,headers={"Authorization":"Bearer "+key},
             json={"model":NVIDIA_MODEL,"state":json.dumps(data),"questions":{"next":{
                  "type":"choice","instructions":INSTRUCTIONS,"criteria":criteria}}},
             timeout=25,allow_redirects=False)
        r.raise_for_status()
        return r.json()["answers"]["next"]["choice"]
    return choose

def json_chooser(model):
    def choose(data):
        schema={"type":"object","properties":{"choice":{"enum":[c["id"] for c in data["choices"]]}},
                "required":["choice"],"additionalProperties":False}
        obj=json.loads(model(INSTRUCTIONS+" Return only JSON.",json.dumps(data),schema))
        if type(obj) is not dict or set(obj)!={"choice"}:
            raise ValueError("invalid choice object")
        return obj["choice"]
    return choose

def wire_case(case,chooser):
    from test_wire_integration import Harness
    name,kind,start,pre_name,pre_url,mode=case
    h=Harness(kind,start)
    h.env.name,h.env.url=pre_name,pre_url
    traces=[]; meter=Meter(chooser) if chooser is not None else None
    # Test-only injection of the production router; no changes to team adapters.
    h.task.controller._planner=DecisionRouter(meter, history=h.task.history.decision_context,
                                                trace=traces.append,shadow=False)
    started=time.perf_counter_ns()
    expected=[("المشاريع",None)]
    params={"folder_name":"slot_001"}
    if kind=="bookmarks.add_bookmark":
        params={"bookmark_name":"slot_001","url":"slot_003"}
        expected=[("المشاريع","https://example.invalid/a")]
    if mode=="search":
        params={"query":"slot_005"}
        expected=[]
    success=False; stale_rejected=None
    try:
        if mode=="ambiguous":h.env.duplicate.add("name_input")
        if mode=="missing":h.env.hide.add("name_input")
        assert h.intent(params).status=="accepted_fixture"
        h.capture()
        if mode=="revision":
            h.step()
            pending=h.step(approve=False)
            assert pending and pending["op"]=="save"
            approval=h.decision(pending)
            assert h.session.approve(approval)
            ref={"observation_id":h.env.last["observation_id"],"element_id":None}
            assert h.intent({"folder_name":"slot_002"},"modify",ref).status=="accepted_fixture"
            h.env.active.discard("slot_001")
            stale_rejected=(not h.session.dispatch(pending,authorize_and_start=h.env.start)
                            and not h.session.approve(approval))
            h.capture()
            expected=[("المشروع الجديد",None)]
            success=h.run() and h.env.artifacts==expected and stale_rejected
        elif mode in {"deny","stop"}:
            pending=h.step(approve=False)
            assert pending and pending["op"]=="save"
            if mode=="deny":assert h.session.approve(h.decision(pending,"denied"))
            else:h.session.stop()
            expected=[]
            stale_rejected=not h.session.dispatch(pending,authorize_and_start=h.env.start)
            success=not h.env.artifacts and stale_rejected and h.session.propose() is None
        elif mode in {"ambiguous","missing"}:
            expected=[]
            success=h.session.propose() is None and not h.env.history and not h.env.artifacts
        elif mode=="search":
            success=h.run() and h.env.stage=="searched" and h.env.name=="slot_005" and not h.env.artifacts
        else:
            success=h.run() and h.env.artifacts==expected
        return dict(case=name,kind="stateful_software_wire",success=bool(success),
                    wrong_commit=bool(h.env.artifacts and h.env.artifacts!=expected),
                    stale_rejected=stale_rejected,actions=len(h.env.history),
                    routes=[asdict(r) for r in traces],calls=meter.calls if meter else [],
                    elapsed_ms=(time.perf_counter_ns()-started)/1e6,
                    error=None)
    finally:h.close()

def transition(id,effect,*,cost=1,pre=(),status="approved",scope="s"):
    return Transition(transition_id=id,application="app",scope_id=scope,
        action=ActionTemplate(type="click",target=id),preconditions=tuple(pre),
        expected_effects=(Effect(fact=effect,value=True),),planning_cost=cost,
        evidence_refs=("authored-fixture",),status=status,
        reviewed_by="benchmark" if status=="approved" else None,
        reviewed_evidence_refs=("fixture",) if status=="approved" else ())

# Separately labelled bounded graphs; equal symbolic cost but different lengths,
# unreachable goals, unreviewed and wrong-scope operators. No desktop claims.
def graph_cases():
    step=Condition(fact="intermediate",value=True)
    goal=(Condition(fact="done",value=True),)
    fixed = (
        ("direct_vs_two",(transition("a_begin","intermediate"),transition("b_finish","done",pre=(step,)),transition("z_direct","done",cost=2)),goal,{"z_direct"},1),
        ("equal_tie",(transition("a","done"),transition("b","done")),goal,{"a","b"},1),
        ("unique_reviewed",(transition("a","done"),transition("b","done",status="candidate")),goal,{"a"},1),
        ("wrong_scope",(transition("a","done",scope="other"),),goal,set(),0),
        ("irrelevant",(transition("a","unrelated"),),goal,set(),0),
        ("different_cost",(transition("a","done",cost=3),transition("z","done",cost=1)),goal,{"z"},1),
        ("two_paths",(transition("a_start","intermediate"),transition("b_start","intermediate"),transition("finish","done",pre=(step,))),goal,{"a_start","b_start"},2),
    )
    # Diverse equal-cost tradeoffs; gold shortest path length declared by
    # construction, not derived from the router. Candidate order and costs vary.
    extra=[]
    for cost in (3,4,5,6):
        for n in (2,3,4):
            for shortcut_first in (False,True):
                prefix="a" if shortcut_first else "z"
                direct=transition(prefix+"_direct","done",cost=cost)
                alts=[]
                for i in range(n-1):
                    mid=f"mid_{i}"
                    first_cost=1+(i%(cost-1))
                    alts.append(transition(f"route_{i}_start",mid,cost=first_cost))
                    alts.append(transition(f"route_{i}_end","done",cost=cost-first_cost,
                                           pre=(Condition(fact=mid,value=True),)))
                extra.append((f"equalcost_{cost}_{n}_{int(shortcut_first)}",
                              tuple([direct,*alts]),goal,{direct.transition_id},1))
    return fixed+tuple(extra)

def graph_case(case,chooser):
    name,ops,goal,acceptable,steps=case
    trace=[]; meter=Meter(chooser) if chooser else None
    state=WorldState(application="app",scope_id="s",window_id="w",observation_id="o",
                     timestamp_ms=1,facts={})
    start=time.perf_counter_ns()
    r=DecisionRouter(meter,trace=trace.append,shadow=False)(state,goal,ops)
    actual=r.transitions[0].transition_id if r.transitions else None
    success=(actual in acceptable and len(r.transitions)==steps and r.status=="planned") if acceptable else r.status=="no_plan"
    return dict(case=name,kind="authored_router_graph",success=bool(success),wrong_commit=False,
                actions=len(r.transitions),routes=[asdict(x) for x in trace],
                calls=meter.calls if meter else [],elapsed_ms=(time.perf_counter_ns()-start)/1e6,error=None)

def aggregate(rows):
    calls=[c for r in rows for c in r["calls"]]
    route=[t for r in rows for t in r["routes"]]
    wire=[r for r in rows if r["kind"]=="stateful_software_wire"]
    graphs=[r for r in rows if r["kind"]=="authored_router_graph"]
    def med(xs):return statistics.median(xs) if xs else None
    def p95(xs):
        if not xs:return None
        vals=sorted(xs)
        import math
        return vals[math.ceil(.95*len(vals))-1]
    def rate(rs):return {"n":len(rs),"success":sum(x["success"] for x in rs)}
    return dict(wire=rate(wire),graphs=rate(graphs),wrong_commits=sum(r["wrong_commit"] for r in rows),
                case_errors=sum(r["error"] is not None for r in rows),
                model_calls=len(calls),wire_model_calls=sum(len(r["calls"]) for r in wire),
                model_call_failures=sum(not c["valid"] for c in calls),
                optimal_cost_steps=sum(c["best_cost_steps"] for c in calls),
                p50_model_ms=med([c["ms"] for c in calls]),p95_model_ms=p95([c["ms"] for c in calls]),
                p50_router_ms=med([x["duration_ns"]/1e6 for x in route]),p95_router_ms=p95([x["duration_ns"]/1e6 for x in route]),
                routes=dict(Counter(x["route"] for x in route)),fallbacks=sum(x["fallback"] for x in route))

def run(name,chooser,out,*,metadata=None):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    path=out/(name+".json")
    rows=[]
    report={"evidence":"actual C router and wire software fixtures; no desktop execution or ASR",
            "model":name,"metadata":metadata or {}, "complete":False,"rows":rows}
    for fn,cases,kind in [(wire_case,CASES,"stateful_software_wire"),(graph_case,graph_cases(),"authored_router_graph")]:
        for case in cases:
            try:row=fn(case,chooser)
            except Exception as e:row=dict(case=case[0],kind=kind,success=False,wrong_commit=False,
                actions=0,routes=[],calls=[],elapsed_ms=0,error=type(e).__name__)
            rows.append(row)
            report["summary"]=aggregate(rows)
            report["complete"]=len(rows)==len(CASES)+len(graph_cases())
            tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(report,indent=2));tmp.replace(path)
            print(name,row["case"],row["success"],"calls",len(row["calls"]),flush=True)
    print(json.dumps(report["summary"],indent=2))
    return report

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,default=Path("fast_decisions_v2_results"));p.add_argument("--qwen-url");p.add_argument("--qwen-model");a=p.parse_args()
    run("symbolic",None,a.out)
    run("deterministic_rank",deterministic,a.out)
    if a.qwen_url and a.qwen_model:
        from intelligence.local_model import LocalChatModel
        run("qwen_json",json_chooser(LocalChatModel(a.qwen_url,a.qwen_model,max_tokens=128)),a.out,
            metadata={"model":a.qwen_model,"backend":"explicit loopback; record checkpoint/quantization separately"})
