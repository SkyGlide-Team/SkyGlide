"""Isolated Chromium test app, sampled screenshots and offline MLX. No desktop capture."""
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic, monotonic_ns, sleep
from io import BytesIO
from PIL import Image
from playwright.sync_api import sync_playwright
from intelligence import AdaptiveEngine, ActionTemplate, Condition, Effect, EvidenceFact, Transition, WorldState
from intelligence.intent_adapter import GoalDelta, IntentEvent
from intelligence.decision_router import DecisionRouter
from intelligence.semantic_stream import SemanticStream, VisualHint
from intelligence.recovery import Recovery
from intelligence.planner import plan
from skyglide.stream import WindowFrame
from skyglide.visual_probe import decode_point
from localdive.grounding.deixis import build_deixis_prompt

HERE = Path(__file__).resolve().parent
TARGET = "Download CSV"
CASES = ("missing", "dialog", "moved", "closed")
SOURCES = {
    "qwen": ("mlx-community/Qwen3-VL-4B-Instruct-4bit", "2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b"),
    "deixis": ("eschatialabs/Deixis-0.8B", "14e7ae52255f535b90a48db754354e9af13e9151"),
    "owl": ("mPLUG/GUI-Owl-1.5-4B-Instruct", "3f061c2c562cc860c42bf32542a70e07a7ff4840"),
}


class Local:
    def __init__(self, path):
        import mlx.core as mx
        from mlx_vlm import generate, load
        from mlx_vlm.prompt_utils import apply_chat_template
        from mlx_vlm.utils import load_config
        self.mx, self.generate, self.template = mx, generate, apply_chat_template
        self.model, self.processor = load(str(path))
        self.config = load_config(str(path))
        self.metrics = []

    def call(self, prompt, image=None):
        self.mx.reset_peak_memory()
        start = monotonic()
        inputs = self.template(self.processor, self.config, prompt, num_images=int(image is not None),
                               enable_thinking=False)
        result = self.generate(self.model, self.processor, inputs,
            image=[image] if image is not None else None, max_tokens=96, temperature=0., verbose=False)
        self.metrics.append(dict(ms=round((monotonic()-start)*1000,1),
            peak_mlx_mib=round(self.mx.get_peak_memory()/2**20), tokens=result.generation_tokens))
        return result.text.strip()


def condition(key, value=True):
    return Condition(fact=key, value=value)


def operation(key, requires, effects):
    return Transition(transition_id=key, application="reports", scope_id="offline",
        action=ActionTemplate(type="click", target=key), preconditions=requires,
        expected_effects=tuple(Effect(fact=k, value=v) for k,v in effects.items()),
        evidence_refs=("test_app",), reviewed_by="test", reviewed_evidence_refs=("test",), status="approved")


CLOSED, OPEN = condition("dialog",False), condition("dialog")
OPS = (operation("details",(CLOSED,),{"expanded":True}),
       operation("csv",(OPEN,),{"csv_saved":True}),
       operation("prepare",(CLOSED,),{"dialog":True}),
       operation("text",(OPEN,),{"text_saved":True}))
GOAL = (condition("csv_saved"),)


def task(router):
    engine = AdaptiveEngine(task_id="local", application="reports", scope_id="offline", window_id="lab",
                            planner=router, operators=lambda:OPS)
    engine.apply_intent(IntentEvent(intent_id="create",task_id="local",update_type="new_task",
        base_intent_revision=0), input_epoch=engine.begin_input(), resolution=GoalDelta(upserts=GOAL))
    return engine


def world(page, seq, artifact=None):
    oid = "view"+str(seq)
    values = {"dialog":page.locator("dialog").is_visible(), "expanded":page.locator("aside").is_visible()}
    if artifact:
        values["csv_saved"] = artifact.name == "report.csv" and artifact.read_text("utf-8") == (
            "تقرير المبيعات\nNorth,52\nSouth,73\nEast,24\n")
    return WorldState(application="reports", scope_id="offline", window_id="lab", observation_id=oid,
        timestamp_ms=seq, facts={k:EvidenceFact(key=k,value=v,observation_id=oid) for k,v in values.items()})


def run(page, model, args, report):
    page.goto((HERE/"report.html").as_uri())
    obs = world(page, 1)
    report["symbolic_default"] = plan(obs,GOAL,OPS).status
    report["symbolic_two_states"] = plan(obs,GOAL,OPS,max_states=2).status
    traces = []
    def generate(system, payload, schema):
        reply = model.call(system+"\nResponse schema "+json.dumps(schema)+"\n"+payload)
        print("Authored development graph response",reply,flush=True)
        return reply
    recovery = Recovery(generate, labels={"dialog","csv_saved","text_saved","expanded",*(t.action.target for t in OPS)},
                        authorize=lambda:args.lane in {"qwen","owl"})
    router = DecisionRouter(recovery=recovery, symbolic_limit=2, shadow=False, timeout_s=10,
                            trace=lambda t:traces.append(t.route))
    engine = task(router)
    engine.observe(obs, capture_token=engine.observation_token())
    prompt = build_deixis_prompt(TARGET) if args.lane=="deixis" else (
        'Locate the enabled button labeled "' + TARGET + '" in the active view. '
        'If absent return {"not_found":true}. Otherwise return only {"x":integer,"y":integer} '
        'with center coordinates normalized to 0..1000, top left origin.')
    results, points = [], []
    def infer(frame, previous, cancelled):
        image = Image.frombytes("RGB", (frame.width, frame.height), frame.rgb)
        raw = model.call(prompt, image)
        try:
            point = decode_point(raw,frame.width,frame.height)
            points.append(("absent" if point is None else "candidate", point))
        except (ValueError,TypeError):
            points.append(("invalid",None))
            return ()
        if point is None:
            return (VisualHint("no_download_seen"),)
        col,row = 3*point[0]//frame.width, 3*point[1]//frame.height
        return (VisualHint("download_candidate", 3*row+col),)
    pipe = SemanticStream(infer,labels=("download_candidate","no_download_seen"), authorize=lambda *_:True,
                          interval_s=.02, max_age_s=10)
    recovery.vision = pipe
    fixtures = []
    for i, case in enumerate(CASES):
        if case == "dialog":
            page.locator("#prepare").click()
        if case == "moved":
            page.locator("dialog").evaluate("d=>{d.style.margin='32px';d.prepend(d.querySelector('#csv'))}")
        if case == "closed":
            page.locator("#cancel").click()
            engine.observe(world(page,2),capture_token=engine.observation_token())
        im = Image.open(BytesIO(page.screenshot())).convert("RGB")
        bbox = page.locator("#csv").bounding_box()
        if args.frames:
            args.frames.mkdir(exist_ok=True, parents=True)
            im.save(args.frames/(case+".png"))
            fixtures.append(dict(case=case, bbox=bbox))
        before = pipe.accepted
        pipe.offer(engine, WindowFrame(1,i+1,monotonic_ns(),*im.size,im.tobytes()),changed=True)
        end = monotonic()+20
        while pipe.accepted == before and not pipe.stale and not pipe.errors and monotonic()<end:
            sleep(.01)
        if pipe.errors or pipe.accepted == before:
            raise RuntimeError(f"perception rejected, stale={pipe.stale} errors={pipe.errors}")
        status, point = points[-1]
        hit = (status=="absent" if bbox is None else bool(point and
            bbox["x"] <= point[0] < bbox["x"]+bbox["width"] and bbox["y"] <= point[1] < bbox["y"]+bbox["height"]))
        results.append(dict(view=case,status=status,correct=hit,**model.metrics[-1]))
        print(results[-1],flush=True)
    if args.frames:
        (args.frames/"cases.json").write_text(json.dumps(fixtures))
    report.update(vision=results, semantic_context_frames=len(pipe.context()))
    if args.lane == "deixis":
        pipe.close()
        return
    # Only current DOM-grounded reviewed controls may start.
    def execute(engine):
        with TemporaryDirectory() as tmp:
            actions = []
            for i in range(3,6):
                if engine.snapshot().status != "ready":
                    break
                lease = engine.next_action()
                if not lease:
                    break
                key = lease.transition.action.target
                element = page.locator("#"+key)
                if not element.is_visible() or not element.is_enabled():
                    break
                saved = None
                def start(_):
                    if not element.is_visible() or not element.is_enabled():
                        return False
                    element.click(timeout=1000)
                    return True
                if key in {"csv","text"}:
                    with page.expect_download(timeout=3000) as download:
                        if not engine.dispatch(lease,start_authorized=start):
                            raise RuntimeError("target changed")
                    saved = Path(tmp)/Path(download.value.suggested_filename).name
                    download.value.save_as(saved)
                elif not engine.dispatch(lease,start_authorized=start):
                    break
                actions.append(key)
                engine.finish_action(action_id=lease.action_id, intent_revision=lease.intent_revision,
                    plan_revision=lease.plan_revision,status="completed",after=world(page,i,saved))
            return dict(actions=actions, verified=engine.snapshot().status=="succeeded")
    report.update(**execute(engine), routes=list(traces), reasoning_calls=recovery.calls,
                  generation=model.metrics[len(results):])
    page.reload()
    baseline = task(DecisionRouter())
    baseline.observe(world(page,1),capture_token=baseline.observation_token())
    report["default_execution"] = execute(baseline)
    pipe.close()
    # Interrupt actual generation and reject the result even if it later succeeds.
    running, done = Event(), Event()
    def slow(system,payload,schema):
        running.set()
        try:
            return generate(system,payload,schema)
        finally:
            done.set()
    recovery.model = slow
    second = task(router)
    second.observe(obs,capture_token=second.observation_token())
    answer = []
    worker = Thread(target=lambda:answer.append(second.next_action()))
    worker.start()
    if not running.wait(3):
        raise RuntimeError("generation did not start")
    sleep(.04)
    start = monotonic()
    epoch = second.begin_input()
    accepted = second.apply_intent(IntentEvent(intent_id="correct",task_id="local",update_type="modify",
        base_intent_revision=1),input_epoch=epoch,resolution=GoalDelta(
            remove_facts=("csv_saved",),upserts=(condition("text_saved"),)))
    elapsed = monotonic()-start
    worker.join(1)
    report.update(correction_ms=round(elapsed*1000,3), corrected_before_return=accepted and not done.is_set(),
                  stale_lease_rejected=answer==[None])
    if not done.wait(20):
        raise RuntimeError("model did not drain")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lane",choices=SOURCES,required=True)
    parser.add_argument("--weights",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--frames",type=Path)
    args = parser.parse_args()
    if os.environ.get("HF_HUB_OFFLINE") != "1":
        parser.error("offline model loading required")
    start = monotonic()
    model = Local(args.weights.resolve())
    report = dict(source=SOURCES[args.lane],load_ms=round((monotonic()-start)*1000,1))
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome",headless=True)
        try:
            page = browser.new_page(viewport={"width":800,"height":560},offline=True)
            run(page,model,args,report)
        finally:
            browser.close()
    args.output.write_text(json.dumps(report,indent=2)+"\n")
    print(report)

if __name__=="__main__":
    main()
