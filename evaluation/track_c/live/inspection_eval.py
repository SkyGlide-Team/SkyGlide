"""Offline visual re-observation after a structural binding disappears in Chrome."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, monotonic_ns, sleep

from PIL import Image
from playwright.sync_api import sync_playwright
from intelligence.decision_router import DecisionRouter
from intelligence.recovery import Recovery
from intelligence.semantic_stream import SemanticStream, VisualHint
from skyglide.stream import WindowFrame
from skyglide.visual_probe import decode_point
from local_eval import Local, TARGET, HERE, SOURCES, task, world, plan, OPS, GOAL


def run(page, model, report):
    page.goto((HERE/"report.html").as_uri())
    page.locator("#prepare").click()
    # Simulate a lost semantic binding after a frontend refactor. The original
    # selector no longer exists. Unknown is distinct from confirmed closure.
    page.locator("dialog").evaluate("""d => {
        d.id='revised'; d.querySelector('#csv').removeAttribute('id');
        d.prepend(d.querySelector('button.primary'))
    }""")
    initial = world(page,1)
    if not page.locator("#csv").count():
        initial = initial.model_copy(update={"facts":{"expanded":initial.facts["expanded"]}})
    report["default_search"] = plan(initial,GOAL,OPS).status
    def infer(frame, previous, cancelled):
        image = Image.frombytes("RGB",(frame.width,frame.height),frame.rgb)
        raw = model.call('Locate the enabled button labeled "' + TARGET + '" in the active view. '
            'If absent return {"not_found":true}. Otherwise return only {"x":integer,"y":integer} '
            'with center coordinates normalized to 0..1000, top left origin.', image)
        point = decode_point(raw,frame.width,frame.height)
        if not point:
            return ()
        x,y = point
        return (VisualHint("csv", 3*(3*y//frame.height)+3*x//frame.width),)
    pipe = SemanticStream(infer, labels={"csv"}, authorize=lambda s,w:w==1,interval_s=.08,max_age_s=10)
    def generate(system,payload,schema):
        report["context_frames"] = len(json.loads(payload)["unverified_visual_history"])
        reply = model.call(system+"\nResponse schema "+json.dumps(schema)+"\n"+payload)
        print("Development graph",reply)
        return reply
    recovery = Recovery(generate, labels={"csv","text","dialog","csv_saved","text_saved","expanded","prepare","details"},
        inspectable={"csv","text"}, authorize=lambda:True, vision=pipe)
    engine = task(DecisionRouter(recovery=recovery, shadow=False,timeout_s=12))
    engine.observe(initial,capture_token=engine.observation_token())
    def offer(n):
        frame = Image.open(BytesIO(page.screenshot())).convert("RGB")
        pipe.offer(engine,WindowFrame(1,n,monotonic_ns(),*frame.size,frame.tobytes()),changed=True)
    def wait_for(count):
        end = monotonic()+20
        while not pipe.errors and pipe.accepted<count and monotonic()<end:
            sleep(.01)
        if pipe.accepted<count:
            raise RuntimeError("no current visual sample")
    def current_control():
        # The model never chooses an executable selector. A separate trusted
        # binding checks unique role/name, modal ownership and physical hit.
        control = page.get_by_role("dialog").get_by_role("button",name=TARGET,exact=True)
        if control.count()!=1 or not control.is_visible() or not control.is_enabled():
            return None
        if not control.evaluate("""e=>{const r=e.getBoundingClientRect();
            return e.closest('dialog').matches(':modal') &&
                   e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}"""):
            return None
        return control
    try:
        offer(1)
        wait_for(1)
        for n in range(2,10):
            page.locator("dialog").evaluate("(d, offset)=>d.style.margin=offset+'px'", 196-18*n)
            offer(n)
            if n==2:
                sleep(.05)
        wait_for(2)
        end = monotonic()+15
        while not pipe.context() and monotonic()<end and not pipe.errors:
            sleep(.01)
        report.update(samples=pipe.accepted,coalesced=pipe.coalesced,stale=pipe.stale,
                      regions=[[h.region for h in row] for row in pipe.context()])
        if engine.next_action() is not None:
            raise RuntimeError("unknown precondition authorized")
        snap = engine.snapshot()
        report.update(inspection=snap.inspection_target,verified=False)
        if snap.inspection_target!="csv" or not pipe.context() or not pipe.context()[-1]:
            return
        token = engine.observation_token()
        control = current_control()
        if not control:
            return
        box = control.bounding_box()
        col = int(3*(box["x"]+box["width"]/2)/page.viewport_size["width"])
        row = int(3*(box["y"]+box["height"]/2)/page.viewport_size["height"])
        if not pipe.context() or pipe.context()[-1][0].region != 3*row+col:
            return
        engine.observe(world(page,2),capture_token=token)
        lease = engine.next_action()
        if not lease or lease.transition.action.target!="csv":
            return
        with TemporaryDirectory() as tmp:
            def start(_):
                target = current_control()
                if target is None:
                    return False
                target.click(timeout=1000)
                return True
            with page.expect_download(timeout=3000) as download:
                if not engine.dispatch(lease,start_authorized=start):
                    raise RuntimeError("target changed")
            path = Path(tmp)/Path(download.value.suggested_filename).name
            download.value.save_as(path)
            engine.finish_action(action_id=lease.action_id,intent_revision=lease.intent_revision,
                plan_revision=lease.plan_revision,status="completed",after=world(page,3,path))
            report["verified"] = engine.snapshot().status=="succeeded"
    finally:
        pipe.close()
        report["calls"] = model.metrics


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--lane",choices=("qwen","owl"),required=True)
    args = parser.parse_args()
    if os.environ.get("HF_HUB_OFFLINE")!="1":
        parser.error("offline only")
    model = Local(args.weights)
    report = dict(source=SOURCES[args.lane])
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome",headless=True)
        try:
            run(browser.new_page(viewport={"width":800,"height":560},offline=True),model,report)
        finally:
            browser.close()
    args.output.write_text(json.dumps(report,indent=2)+"\n")
    print(report)
