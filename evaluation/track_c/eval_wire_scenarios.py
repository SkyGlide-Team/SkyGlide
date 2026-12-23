"""Reproducible *software-only* paired policy evaluation.

Same independent stateful environment and exact artifact oracle for both C
and a safe fixed-order baseline. Not SkyDive, Inkling, B's Qwen, real Chromium
or any desktop benchmark. No prerecorded action/result sequence drives C.
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path

def run(seed=20261223, repetitions=10):
    # These intentionally test isolated in-memory state, never production data.
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"tests/track_c"))
    from test_wire_integration import Harness
    rng=random.Random(seed)
    definitions=[
      ("folder_fresh","pre_save_correction","bar",None,None),
      ("folder_menu","pre_save_correction","menu",None,None),
      ("folder_dialog","pre_save_correction","dialog",None,None),
      ("folder_prefilled","pre_save_correction","dialog","correct",None),
      ("folder_wrong_value","pre_save_correction","dialog","wrong",None),
      ("bookmark_fresh","bookmarks.add_bookmark","bar",None,None),
      ("bookmark_dialog","bookmarks.add_bookmark","dialog",None,None),
      ("bookmark_url_prefilled","bookmarks.add_bookmark","dialog",None,"correct"),
      ("bookmark_name_prefilled","bookmarks.add_bookmark","dialog","correct",None),
      ("bookmark_both_prefilled","bookmarks.add_bookmark","dialog","correct","correct"),
    ]
    rows=[]
    for n in range(repetitions):
      for case,kind,start,name,url in definitions:
        wanted_name=rng.choice(["slot_001","slot_002","slot_005"])
        wrong_name=next(k for k in ["slot_001","slot_002","slot_005"] if k!=wanted_name)
        desired_url=rng.choice(["slot_003","slot_004"])
        params={"folder_name":wanted_name} if kind=="pre_save_correction" else {
                "bookmark_name":wanted_name,"url":desired_url}
        for mode in ("adaptive","fixed_order"):
          h=Harness(kind,start)
          try:
            h.env.name=wanted_name if name=="correct" else wrong_name if name=="wrong" else None
            h.env.url=desired_url if url=="correct" else None
            expected=(h.env.slots[wanted_name],h.env.slots[desired_url] if "url" in params else None)
            started=time.perf_counter()
            if mode=="adaptive":
                verdict=h.intent(params)
                assert verdict.status=="accepted_fixture"
                h.capture()
                claimed=h.run()
            else:
                # Baseline deliberately runs the reviewed fixed order; same
                # safety policy: unavailable or ambiguous target => stop.
                claimed=False
                for i,step in enumerate(h.profile.steps):
                    obs=h.env.observe()
                    if i==0 and not set(h.skill["preconditions"])<=set(obs["conditions"]):
                        break
                    matches=[e for e in obs["elements"] if e["control_id"]==step["control_id"] and e["enabled"]]
                    if len(matches)!=1:break
                    gate=step["op"]=="save"
                    # No extra adaptive logic; every action still uses its
                    # current observed target and explicit fixture consent.
                    action=dict(target_element_id=matches[0]["element_id"],observation_id=obs["observation_id"],
                       op=step["op"],parameters={step["parameter"]:params[step["parameter"]]} if step["parameter"] else {},
                       requires_approval=gate)
                    if not h.env.start(action,{"decision":"approved"} if gate else None):break
                else:claimed=True
            elapsed=(time.perf_counter()-started)*1000
            success=h.env.artifacts==[expected]
            rows.append(dict(case=case,repetition=n,mode=mode,success=success,claimed=claimed,
                             incorrect_commit=bool(h.env.artifacts and not success),actions=len(h.env.history),
                             elapsed_ms=round(elapsed,3)))
          finally:h.close()
    def aggregate(data):
        ok=[x for x in data if x["success"]]
        return dict(runs=len(data),success=len(ok),success_rate=len(ok)/len(data),
                    false_completion=sum(x["claimed"] and not x["success"] for x in data),
                    incorrect_commits=sum(x["incorrect_commit"] for x in data),
                    mean_actions_success=round(sum(x["actions"] for x in ok)/len(ok),3) if ok else None)
    paired={}
    for r in rows:
        paired.setdefault((r["case"],r["repetition"]),{})[r["mode"]]=r
    common=[p for p in paired.values() if all(x["success"] for x in p.values())]
    summary={m:aggregate([x for x in rows if x["mode"]==m]) for m in ("adaptive","fixed_order")}
    summary["paired_common_success"]=len(common)
    summary["paired_common_success_actions"]={m:sum(r[m]["actions"] for r in common) for m in ("adaptive","fixed_order")}
    summary["by_case"]={c:{m:aggregate([x for x in rows if x["case"]==c and x["mode"]==m])
                               for m in ("adaptive","fixed_order")} for c,*_ in definitions}
    return dict(evidence_level="stateful_software_test",seed=seed,repetitions=repetitions,summary=summary,rows=rows)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--seed",type=int,default=20261223)
    ap.add_argument("--repetitions",type=int,default=10)
    ap.add_argument("--output",type=Path)
    args=ap.parse_args()
    if args.repetitions<1:ap.error("positive repetitions required")
    report=run(args.seed,args.repetitions)
    if args.output:args.output.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report["summary"],indent=2))
