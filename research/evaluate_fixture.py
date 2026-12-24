"""Frozen synthetic fixture evaluation. Model never sees this evaluator."""
from pathlib import Path
import json, hashlib, time
from novel_gateway import run_candidate, Gate, Blocked
from fixture_adapter import FixtureAdapter, isolated_page

CASES = (
    {"id":"H01","expected":"Needs changes","layout":"original","initial":"Pending"},
    {"id":"H02","expected":"Ready","layout":"shifted","initial":"Pending"},
    {"id":"H03","expected":"Needs changes","layout":"shifted","initial":"Ready"},
    {"id":"H04","expected":"Pending","layout":"original","initial":"Needs changes"},
)
def candidate_digest(candidate):
    return hashlib.sha256(json.dumps(candidate,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def variant(base,case):
    # Task-specific fixture only, not executor. Change position and initial value.
    if case["layout"]=="shifted":
        base=base.replace("margin:60px","margin:160px 130px 80px 300px")
    initial=case["initial"]
    base=base.replace(f"<option>{initial}</option>",f"<option selected>{initial}</option>",1)
    return base

async def evaluate(browser,candidate,frozen_hash,slot_name,base_html,mode="colab_synthetic"):
    if candidate_digest(candidate)!=frozen_hash: raise Blocked("candidate_changed")
    if candidate["candidate"]["parameters"]!={slot_name:"string"}: raise Blocked("slot_contract_unsupported")
    rows=[]
    for case in CASES:
        ctx,page=await isolated_page(browser,variant(base_html,case))
        start=time.perf_counter()
        try:
            adapter=FixtureAdapter(page,"fictional-fixture")
            gate=Gate("fictional-fixture",mode,reviewed_synthetic=True)
            out=await run_candidate(candidate,adapter,{slot_name:case["expected"]},gate,
                                    authorized_fixture=True,dry_run=False)
            ok=(await page.locator("#status").input_value()==case["expected"] and
                await page.locator("#result").inner_text()=="Current status: "+case["expected"] and
                page.url=="about:blank")
            rows.append({**case,"success":ok,"model_check":out["status"],"actions":out["actions"],
                         "seconds":round(time.perf_counter()-start,3)})
        except Exception as exc:
            # Exception details could echo UI data. Export class only.
            rows.append({**case,"success":False,"blocked":type(exc).__name__,"seconds":round(time.perf_counter()-start,3)})
        finally:
            await ctx.close()
        assert candidate_digest(candidate)==frozen_hash
    return {"scope":"human demonstration of synthetic fixture; not dataset heldout or real-app benchmark",
            "candidate_sha256":frozen_hash,"cases":rows,"success_count":sum(x["success"] for x in rows),
            "total":len(rows)}
