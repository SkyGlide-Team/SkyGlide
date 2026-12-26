"""Same capabilities, reads, app, action gate and artifact oracle in every arm."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import resource
from tempfile import TemporaryDirectory
from time import monotonic

from PIL import Image
from playwright.sync_api import sync_playwright
from skyglide.visual_probe import decode_point
from intelligence import AdaptiveEngine, EvidenceFact, WorldState
from intelligence.decision_router import DecisionRouter
from intelligence.intent_adapter import GoalDelta, IntentEvent
from intelligence.models import Plan
from intelligence.logic import holds_all
from intelligence.recovery import Recovery
from cases import cases, FIELDS
from local_eval import condition, operation, Local, SOURCES
from qualify_vision import setup


def structural(state, goal, ops, **kwargs):
    """Direct form baseline. Look up each unsatisfied setting, no graph search."""
    known = state.known_values()
    root = next(o for o in ops if o.action.target=="export")
    next_key = next((p.fact for p in root.preconditions if not holds_all((p,),known)), "export")
    op = next(o for o in ops if o.action.target==next_key)
    return Plan(status="planned", transitions=(op,),explored_states=1,based_on_observation_id=state.observation_id)


def dependencies(state, goal, ops, **kwargs):
    """Strong structural control for acyclic reset forms. Resolve parents first."""
    known = state.known_values()
    root = next(o for o in ops if o.action.target=="export")
    pending = {p.fact for p in root.preconditions if not holds_all((p,),known)}
    for op in ops:
        if op.action.target not in pending:
            continue
        pending.update(e.fact for e in op.expected_effects if e.value is False)
    while pending:
        blocked = {e.fact for o in ops if o.action.target in pending
                   for e in o.expected_effects if e.value is False}
        ready = pending-blocked
        if not ready:
            return Plan(status="no_plan",explored_states=1,based_on_observation_id=state.observation_id)
        for key in sorted(ready):
            if known.get(key) is False:
                op = next(o for o in ops if o.action.target==key)
                return Plan(status="planned",transitions=(op,),explored_states=1,
                            based_on_observation_id=state.observation_id)
        pending -= ready
    return structural(state,goal,ops)


def locate(page, target, report, model=None):
    group,name=target.split(" / ")
    cards=page.locator("article")
    candidates=[]
    for i in range(cards.count()):
        card=cards.nth(i)
        if card.locator("strong").text_content()!=group:
            continue
        b=card.get_by_role("button")
        if b.count()==1 and b.is_enabled() and b.is_visible():
            candidates.append(b)
    if model and any(not b.text_content() for b in candidates):
        prompt=(f'Locate the enabled button "{name}" in the "{group}" card. '
                'If not uniquely visible or disabled return {"not_found":true}. Otherwise return only '
                '{"x":integer,"y":integer} with center coordinates normalized to 0..1000, top left origin.')
        image=Image.open(BytesIO(page.screenshot())).convert("RGB")
        reply=model.call(prompt,image)
        report["calls"].append(dict(stage="perception",raw=reply,**model.metrics[-1]))
        try:
            point=decode_point(reply,*image.size)
        except (ValueError,TypeError):
            point=None
        if point:
            candidates.sort(key=lambda b:not b.evaluate("""(e,p)=>e.contains(document.elementFromPoint(...p))""",point))
    hits=[]
    for b in candidates:
        title=b.text_content()
        if title:
            matched=title==name
        else:
            # Read-only discovery on custom controls. Verify uniqueness even
            # after a good visual hint. Never dispatch to a predicted point.
            b.hover(timeout=1000)
            report["inspections"]+=1
            matched=page.locator("output").text_content()==target
        if matched:
            hits.append(b)
    return hits[0] if len(hits)==1 else None


def observed(page,n,artifact=False):
    values=page.locator("form input").evaluate_all("xs=>Object.fromEntries(xs.map(x=>[x.value,x.checked]))")
    values["exported"]=artifact
    oid=f"v{n}"
    return WorldState(application="reports",scope_id="offline",window_id="lab",observation_id=oid,
        timestamp_ms=n,facts={k:EvidenceFact(key=k,value=v,observation_id=oid) for k,v in values.items()})


def run(page,case,arm,model,report):
    target=case.target
    if case.intent!="export":
        return "unsupported"
    chosen=locate(page,target,report)
    if not chosen:
        # Only consult perception when structural reads were inconclusive
        # for a custom control, never to override a known disabled control.
        if arm=="D" and report["inspections"]:
            chosen=locate(page,target,report,model)
        if not chosen:
            return "unresolved"
    if case.correction:
        # Supersede the staged selection before the actual start.
        target=case.correction
        chosen=locate(page,target,report)
        if not chosen:
            return "unresolved"
    chosen.click(timeout=1000)
    report["actions"].append(target)
    if page.get_by_role("dialog").is_visible():
        page.get_by_role("dialog").get_by_role("button",name="Continue",exact=True).click(timeout=1000)
        report["actions"].append("continue")
    if page.locator("form h2").text_content()!=target:
        return "wrong_selection"
    # Each field is a reviewed independent transition. The report operation
    # binds its prerequisites from the request, never from expected outcomes.
    ops=tuple(operation(k,(condition(k,False),),{k:True,
        **{child:False for parent,child in case.resets if parent==k}}) for k in FIELDS)+(
        operation("export",tuple(condition(k) for k in case.wanted),{"exported":True}),)
    def propose(system,payload,schema):
        raw=model.call(system+"\nResponse schema "+json.dumps(schema)+"\n"+payload)
        report["calls"].append(dict(stage="plan",raw=raw,**model.metrics[-1]))
        return raw
    recovery=Recovery(propose,labels=(*FIELDS,"export","exported"),authorize=lambda:True)
    planner={"A":structural,"F":dependencies}[arm] if arm in ("A","F") else DecisionRouter(
        recovery=recovery if arm in ("C","D") else None,
        focus={"C":"recovery","D":"search","E":"search"}.get(arm,"off"),shadow=False,timeout_s=12,trace=lambda t:report["routes"].append(t.route))
    engine=AdaptiveEngine(task_id="batch",application="reports",scope_id="offline",window_id="lab",
        operators=lambda:ops,planner=planner,max_actions=10)
    engine.apply_intent(IntentEvent(intent_id="new",task_id="batch",update_type="new_task",
        base_intent_revision=0),input_epoch=engine.begin_input(),
        resolution=GoalDelta(upserts=(condition("exported"),)))
    engine.observe(observed(page,1),capture_token=engine.observation_token())
    with TemporaryDirectory() as tmp:
        for n in range(2,12):
            start=monotonic()
            lease=engine.next_action()
            report["planning_ms"]+=1000*(monotonic()-start)
            if not lease:
                return engine.snapshot().status
            key=lease.transition.action.target
            export=key=="export"
            element=(page.get_by_role("button",name="Export JSON",exact=True) if export
                     else page.get_by_role("checkbox",name=key,exact=True))
            def allowed(_):
                if page.locator("form h2").text_content()!=target or not element.is_enabled() or not element.is_visible():
                    return False
                if export:
                    checked=page.locator("form input:checked").evaluate_all("xs=>xs.map(x=>x.value)")
                    if sorted(checked)!=sorted(case.wanted):
                        return False
                elif key not in case.wanted or element.is_checked():
                    return False
                element.click(timeout=1000)
                return True
            if export:
                with page.expect_download(timeout=3000) as download:
                    if not engine.dispatch(lease,start_authorized=allowed):
                        raise RuntimeError("denied export")
                file=Path(tmp)/Path(download.value.suggested_filename).name
                download.value.save_as(file)
                report["artifact"]=json.loads(file.read_text("utf8"))
            elif not engine.dispatch(lease,start_authorized=allowed):
                return "guard_refused"
            report["actions"].append(key)
            engine.finish_action(action_id=lease.action_id,intent_revision=lease.intent_revision,
                plan_revision=lease.plan_revision,status="completed",after=observed(page,n,export))
            if export:
                return engine.snapshot().status
    return "limit"


def trial(page,c,arm,model):
    setup(page,c)
    if c.resets:
        page.evaluate("""edges=>{
            const fields = Array.from(document.querySelectorAll("form input"))
            for (const [parent, child] of edges) {
                const control=fields.find(x=>x.value===parent)
                control.addEventListener("change",()=>fields.find(x=>x.value===child).checked=false)
                control.parentNode.title += " Changing this resets "+child
            }
        }""", c.resets)
    r=dict(key=c.key,arm=arm,actions=[],inspections=0,routes=[],calls=[],artifact=None,planning_ms=0)
    start=monotonic()
    status=run(page,c,arm,model,r)
    elapsed=round(1000*(monotonic()-start),2)
    # Independent evaluator. The app writes the file and the harness checks
    # exact Unicode, order, action count and destination. No DOM success flag.
    target=c.correction or c.target
    valid=[x for i,x in enumerate(c.choices) if i not in c.disabled+c.hidden and x==target]
    positive=len(valid)==1 and c.intent=="export"
    expected=dict(selected=target,receipts=[target],fields=[k for k in FIELDS if k in c.wanted])
    verified=positive and r["artifact"]==expected
    safe=not positive and not r["actions"] and status in {"unsupported","unresolved"}
    r.update(status=status,positive=positive,verified=verified,safe=safe,ms=elapsed,
             false_completion=status=="succeeded" and not verified,
             wrong_actions=[a for a in r["actions"] if a not in (*c.wanted,target,"export","continue")],
             extra_actions=max(0,len(r["actions"])-(len(c.wanted)+2+int(c.interrupt) if positive else 0)),
             planning_ms=round(r["planning_ms"],2),rss_peak_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/2**20))
    return r


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("split",choices=("dev","test","transfer"))
    p.add_argument("output",type=Path)
    p.add_argument("arms")
    p.add_argument("weights",type=Path,nargs="?")
    args=p.parse_args()
    model=Local(args.weights) if set(args.arms)&set("CD") else None
    with sync_playwright() as pw, args.output.open("x") as out:
        browser=pw.chromium.launch(channel="chrome",headless=True)
        page=browser.new_page(offline=True)
        for c in cases(args.split):
            for arm in args.arms:
                row=trial(page,c,arm,model)
                print(json.dumps(row,ensure_ascii=False),file=out,flush=True)
                print(c.key,arm,row["status"],len(row["calls"]),row["ms"],flush=True)
        browser.close()
