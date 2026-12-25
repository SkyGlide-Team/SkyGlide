#!/usr/bin/env python3
"""Local, separate V3 diagnosis. Put beside the original V2 two Python files.

No UI changes to other tracks. Three layers: held-out point grounding,
reference-calibrated real Chrome target localization, and improved one-action
agent on the same six Chrome tasks. Each model gets the same protocol.
"""
from __future__ import annotations
import argparse, ast, collections, hashlib, json, math, random, re, subprocess, sys, tempfile, time
from pathlib import Path

# Existing scripts supplied with the earlier GUI benchmark.
import gui_benchmark_v2 as base
import chrome_tasks as live

MODELS={"4b":base.MODELS["qwen"],"8b":("mlx-community/Qwen3-VL-8B-Instruct-4bit",None),"uitars":base.MODELS["uitars"]}
SEED=2026122601

def strict_point(raw):
    # Accept only exactly matching duplicate JSON objects, optionally fenced.
    # Never pick the first of conflicting outputs; never execute a sequence.
    s=re.sub(r"^\s*<think>.*?</think>\s*", "",raw,flags=re.S)
    pat=r'\{\s*"point_2d"\s*:\s*\[\s*(\d{1,4})\s*,\s*(\d{1,4})\s*\]\s*\}'
    matches=list(re.finditer(pat,s))
    if not matches:return None
    remainder=re.sub(pat,"",s)
    remainder=re.sub(r"```(?:json)?","",remainder,flags=re.I).strip()
    points={tuple(map(int,m.groups())) for m in matches}
    if remainder or len(points)!=1:return None
    x,y=next(iter(points))
    return [x/1000,y/1000] if 0<=x<1000 and 0<=y<1000 else None

def tars_parse(raw, geom):
    # Qwen2.5-VL-based UI-TARS: integer processed-image pixels; never
    # infer normalized vs pixel space from values. Native name aliases.
    lines=re.findall(r"^\s*Action\s*:\s*(.+)$",raw,flags=re.M)
    if len(lines)!=1:return None
    try: call=ast.parse(lines[0].strip(),mode="eval").body
    except (SyntaxError,ValueError):return None
    if not isinstance(call,ast.Call) or not isinstance(call.func,ast.Name) or call.args:return None
    kw={}
    for k in call.keywords:
        if k.arg is None or k.arg in kw or not isinstance(k.value,ast.Constant) or not isinstance(k.value.value,str):return None
        kw[k.arg]=k.value.value
    name=call.func.id
    alias={"click":"click","left_double":"double_click","double_click":"double_click",
           "right_single":"right_click","right_click":"right_click"}
    if name in alias:
        if set(kw) not in ({"start_box"},{"point"}):return None
        v=next(iter(kw.values())).replace("<|box_start|>","").replace("<|box_end|>","").replace("<point>","").replace("</point>","").strip()
        m=re.fullmatch(r"\(\s*(\d+)\s*,\s*(\d+)\s*\)",v) or re.fullmatch(r"(\d+)\s+(\d+)",v)
        if not m:return None
        pt=base.point_normalize([int(n) for n in m.groups()],*geom)
        return {"action":alias[name],"point":pt} if pt is not None else None
    if name=="type" and set(kw)=={"content"} and kw["content"] and not any(ord(x)<32 for x in kw["content"]):
        return {"action":"type","text":kw["content"]}
    if name=="hotkey" and set(kw)=={"key"}:
        return {"action":"key","key":kw["key"]}
    if name in ("finished","wait") and not kw:return {"action":name}
    return None

def tars_point_prompt(target,geom):
    return (f"Locate the target center in the screenshot. Coordinates are integer pixels in the processed image "
            f"({geom[0]} x {geom[1]}), not fractions or 0..1000. "
            "Output only one action: Action: click(start_box='(x,y)')\nTarget: "+target)

def point_prompt(target):
    return ("Locate only the center of the requested visible UI element. "
            "Return exactly one JSON object with integer coordinates on the entire image, "
            "normalized 0 to 999, x then y. Format: "
            '{"point_2d":[x,y]}. No explanation or actions. Target: '+target)

def action_prompt(key,goal,history,geom,banner):
    recent=history[-2:] if history else []
    if key=="uitars":
        return (f"You control only Chrome Bookmark Manager. Choose one next action; "
                f"integer processed image pixels ({geom[0]} x {geom[1]}), never decimal fractions. "
                "Thought: short reason\nAction: one native action using click(start_box='(x,y)'), "
                "right_single(start_box='(x,y)'), left_double(start_box='(x,y)'), type(content='literal'), "
                "hotkey(key='enter'), wait(), or finished(). Type only exact requested names. "
                "Use the Organize menu when applicable. Do not delete, navigate or change settings. "
                f"Current goal: {goal}\nEvent: {banner}\nRecent: {json.dumps(recent,ensure_ascii=False)}")
    return ("You control ONLY the visible Chrome Bookmark Manager. "
            "Return exactly ONE line, ONE next action, then stop. Never return a plan or multiple lines. "
            "Allowed grammar: CLICK x y | RIGHT_CLICK x y | DOUBLE_CLICK x y | "
            "TYPE exact text | KEY Enter | KEY Escape | KEY Ctrl+A | KEY Meta+A | KEY Backspace | WAIT | DONE. "
            "x and y are integers 0..999 on the entire screenshot from top-left. "
            "Choose DONE only if the result is already visible. Use Organize or its visible menu "
            "when applicable. Never type translated names, open web pages, delete, or change settings. "
            "If a user instruction has changed, the newest instruction supersedes the old one. "
            f"Current goal: {goal}\nEvent: {banner}\nRecent results: {json.dumps(recent,ensure_ascii=False)}\n"
            "The next action line only:")

def action_parse(key,raw,geom):
    if key=="uitars":return tars_parse(raw,geom)
    s=re.sub(r"^\s*<think>.*?</think>\s*","",raw,flags=re.S).strip()
    # Optional single enclosing code fence, not multiple actions.
    s=re.sub(r"^```(?:text)?\s*|\s*```$","",s,flags=re.I).strip()
    if "\n" in s or "\r" in s:return None
    m=re.fullmatch(r"(CLICK|RIGHT_CLICK|DOUBLE_CLICK)\s+(\d{1,3})\s+(\d{1,3})",s)
    if m:
        return {"action":m[1].lower(),"point":[int(m[2])/1000,int(m[3])/1000]}
    m=re.fullmatch(r"TYPE ([^\x00-\x1f]+)",s)
    if m:return {"action":"type","text":m[1]}
    m=re.fullmatch(r"KEY (Enter|Escape|Ctrl\+A|Meta\+A|Backspace)",s,re.I)
    if m:return {"action":"key","key":m[1]}
    return {"action":"wait"} if s=="WAIT" else {"action":"finished"} if s=="DONE" else None

def heldout(root,old_path,count):
    from huggingface_hub import HfApi,hf_hub_download
    from PIL import Image
    old=base.read(old_path)
    if old["revision"]!=base.PRO_REV:raise ValueError("V2 dataset revision mismatch")
    old_ids={c["id"] for c in old["cases"]}
    old_source_files={c.get("source_file","").removeprefix("images/") for c in old["cases"]}
    previous=hashlib.sha256(old_path.read_bytes()).hexdigest()
    path=root/"manifest.json";root.mkdir(parents=True,exist_ok=True)
    if path.exists():
        m=base.read(path)
        if (m["seed"],m["count"],m["excluded_manifest_sha256"],m["revision"])!=(SEED,count,previous,base.PRO_REV):
            raise ValueError("Frozen heldout manifest differs")
        if any(c["id"] in old_ids or base.sha(root/c["image"])!=c["image_sha256"] for c in m["cases"]):
            raise ValueError("Holdout overlap or image integrity failure")
        return m
    api=HfApi();files=api.list_repo_files(base.PRO,repo_type="dataset",revision=base.PRO_REV)
    pool=collections.defaultdict(list)
    for f in sorted(p for p in files if p.startswith("annotations/") and p.endswith(".json")):
        for r in base.read(hf_hub_download(base.PRO,f,repo_type="dataset",revision=base.PRO_REV)):
            if r["id"] not in old_ids and r["img_filename"] not in old_source_files:pool[(r["group"],r["ui_type"])].append(r)
    rng=random.Random(SEED);chosen=[]
    for group in sorted(pool):
        rows=sorted(pool[group],key=lambda r:r["id"])
        chosen+=rng.sample(rows,count//12)
    if len(chosen)!=count or len({r["id"] for r in chosen})!=count:raise ValueError("Bad heldout sampling")
    rng.shuffle(chosen);out=[];(root/"images").mkdir(exist_ok=True)
    for i,r in enumerate(chosen):
        original=Image.open(hf_hub_download(base.PRO,"images/"+r["img_filename"],repo_type="dataset",revision=base.PRO_REV)).convert("RGB")
        w,h=original.size
        if [w,h]!=list(r["img_size"]):raise ValueError("Unexpected source geometry")
        dest=root/"images"/f"{i:03d}.png"
        original.resize(base.aligned_size(w,h),Image.Resampling.LANCZOS).save(dest)
        out.append(dict(id=r["id"],instruction=r["instruction"],group=r["group"],ui_type=r["ui_type"],
                        image=str(dest.relative_to(root)),image_sha256=base.sha(dest),bbox=base.bbox_norm(r["bbox"],w,h)))
    m=dict(revision=base.PRO_REV,seed=SEED,count=count,excluded_manifest_sha256=previous,cases=out)
    base.write(path,m);return m

def unique_visible(page, candidates):
    for loc in candidates:
        visible=loc.filter(visible=True)
        if visible.count()==1:
            visible.first.wait_for(state="visible",timeout=3000)
            return visible.first
    raise RuntimeError("Reference UI element unavailable or ambiguous")

def prepare_chrome(root):
    """Reference driver sets up states. Gold boxes never enter the prompt."""
    from playwright.sync_api import sync_playwright
    path=root/"manifest.json"
    if path.exists():
        m=base.read(path)
        if any(base.sha(root/c["image"])!=c["image_sha256"] for c in m["cases"]):raise ValueError("Changed calibration images")
        if not m.get("reference_verified"):raise ValueError("Reference not verified")
        return m
    root.mkdir(parents=True,exist_ok=True);rows=[]
    for idx,(w,h) in enumerate([(1120,784),(980,672)]):
        with tempfile.TemporaryDirectory(prefix="skyglide-reference-") as profile:
            with sync_playwright() as p:
                c=p.chromium.launch_persistent_context(profile,channel="chrome",headless=False,
                    locale="en-US",viewport={"width":w,"height":h},device_scale_factor=1,
                    offline=True,accept_downloads=False,args=["--disable-sync","--disable-background-networking","--lang=en-US"])
                try:
                    c.route("http://**/*",lambda r:r.abort())
                    c.route("https://**/*",lambda r:r.abort())
                    page=c.pages[0] if c.pages else c.new_page()
                    page.goto(live.URL,wait_until="domcontentloaded");page.wait_for_timeout(1600)
                    def snapshot(step,target,loc):
                        if not page.url.startswith(live.URL) or len(c.pages)!=1:raise RuntimeError("Reference scope violation")
                        b=loc.bounding_box()
                        if not b or b["width"]<=0 or b["height"]<=0:raise RuntimeError("No visible reference target")
                        bbox=base.bbox_norm([b["x"],b["y"],b["x"]+b["width"],b["y"]+b["height"]],w,h)
                        image=root/f"{idx}_{step}.png";page.screenshot(path=str(image),scale="css")
                        rows.append(dict(id=f"{idx}_{step}",instruction=target,group="Chrome",ui_type="reference",
                                         bbox=bbox,image=image.name,image_sha256=base.sha(image)))
                    bar=unique_visible(page,[page.get_by_text("Bookmarks bar",exact=True)])
                    bar.click();page.wait_for_timeout(300)
                    organize=unique_visible(page,[page.get_by_role("button",name="Organize",exact=True),page.locator("#menuButton")])
                    snapshot("organize","Organize menu button (Bookmarks Manager)",organize)
                    organize.click();page.wait_for_timeout(400)
                    add=unique_visible(page,[page.get_by_text("Add new folder",exact=True)])
                    snapshot("add","Add new folder menu item",add)
                    add.click();page.wait_for_timeout(400)
                    name=unique_visible(page,[page.get_by_role("textbox",name="Name",exact=True),
                                               page.locator("cr-dialog #input"),page.locator("#input")])
                    snapshot("name","Name input field in Add folder dialog",name)
                    name.click();page.keyboard.insert_text("معايرة");page.wait_for_timeout(300)
                    save=unique_visible(page,[page.get_by_role("button",name="Save",exact=True),page.locator("#saveButton")])
                    snapshot("save","Save button in the Add folder dialog",save)
                    save.click();page.wait_for_timeout(2200)
                finally:c.close()
            # Persisted independent Chrome file must confirm the reference path.
            observed=live.oracle(profile,["معايرة"])
            if not observed.get("hit"):raise RuntimeError("Reference Chrome artifact not verified")
    m={"reference_verified":True,"count":len(rows),"cases":rows,
       "source":"real Chrome reference clicks for fixture generation only; no model execution"}
    base.write(path,m);return m

def score(model,root,manifest,out):
    out.mkdir(parents=True,exist_ok=True);log=out/"rows.jsonl"
    rows=base.load_rows(log);done={r["id"] for r in rows}
    if len(done)!=len(rows):raise ValueError("Duplicate rows")
    for c in manifest["cases"]:
        if c["id"] in done:continue
        image=root/c["image"];raw="";point=None;err=None;peak=None;start=time.perf_counter()
        try:
            if model.key=="uitars":
                geom=model.geometry(image)
                raw,lat,peak=model.infer(image,tars_point_prompt(c["instruction"],geom),192)
                a=tars_parse(raw,geom);point=a["point"] if a and a["action"]=="click" else None
            else:
                raw,lat,peak=model.infer(image,point_prompt(c["instruction"]),96)
                point=strict_point(raw)
            status="ok" if point is not None else "invalid"
        except Exception as e:
            err=type(e).__name__;lat=time.perf_counter()-start;status="error"
        row=dict(id=c["id"],status=status,hit=base.hit(point,c["bbox"]),point=point,bbox=c["bbox"],
                 raw_output=raw,latency_s=lat,peak_mlx_gib=peak,error=err,
                 group=c["group"],ui_type=c["ui_type"])
        base.append(log,row);rows.append(row);base.write(out/"summary.json",base.summary(rows,len(manifest["cases"])))
        print(out.name,c["id"],row["status"],row["hit"],flush=True);model.clear()
        if len(rows)>=3 and all(r["status"]=="error" for r in rows[-3:]):raise RuntimeError("Repeated inference errors")
    return base.summary(rows,len(manifest["cases"]))

def compare(out):
    report={}
    for key in MODELS:
        root=out/key
        h=root/"heldout/summary.json";c=root/"chrome_targets/summary.json"
        l=root/"live_one_action"/("uitars.summary.json" if key=="uitars" else "qwen.summary.json")
        hs=base.read(h) if h.exists() else {}
        cs=base.read(c) if c.exists() else {}
        ls=base.read(l) if l.exists() else {}
        complete=all(x.get("complete") for x in (hs,cs,ls))
        passes=bool(complete and hs.get("accuracy",0)>=.75 and hs.get("errors")==0
                    and cs.get("hits")==cs.get("expected")==8 and cs.get("errors")==0
                    and ls.get("hits")==ls.get("expected")==6 and ls.get("errors")==0
                    and ls.get("revision_hits")==2 and ls.get("false_finished")==0
                    and ls.get("total_blocked")==0)
        report[key]={"complete":complete,"passes_proposed_gate":passes,
                     "heldout":hs,"chrome_targets":cs,"live":ls}
    result={"proposed_gate":"heldout >=75%; all 8 real reference targets; all 6 Chrome artifact checks, 2 revised; zero blocked, false finished or errors",
            "models":report,"eligible":[k for k,v in report.items() if v["passes_proposed_gate"]],
            "note":"Screen-based controlled browser evaluation only. No Windows visual fallback or streaming release qualification."}
    base.write(out/"comparison.json",result)
    print("Qualified candidates:",result["eligible"])
    return result

def run(args):
    from huggingface_hub import HfApi
    import platform
    if platform.system()!="Darwin" or platform.machine()!="arm64":raise SystemExit("Use Apple Silicon Python")
    args.out.mkdir(parents=True,exist_ok=True)
    if args.model=="all":
        failures=[]
        for key in MODELS:
            cmd=[sys.executable,str(Path(__file__).resolve()),"--model",key,"--old",str(args.old),"--out",str(args.out),"--count",str(args.count)]
            if args.skip_live:cmd.append("--skip-live")
            if subprocess.run(cmd).returncode:failures.append(key)
        compare(args.out)
        print("Failed processes:",failures)
        if failures:raise SystemExit(1)
        return
    # Resolve 8B once before inference; never change a resumed checkpoint.
    key=args.model;model_id,revision=MODELS[key];dest=args.out/key;dest.mkdir(exist_ok=True)
    meta=dest/"run_meta.json"
    if meta.exists(): revision=base.read(meta)["revision"]
    elif revision is None:revision=HfApi().model_info(model_id).sha
    if not revision or not re.fullmatch(r"[0-9a-f]{40}",revision):raise ValueError("No immutable revision")
    settings=dict(model=model_id,revision=revision,script_sha256=base.sha(__file__),
                  old_manifest_sha256=base.sha(args.old),count=args.count,skip_live=args.skip_live,
                  base_sha256=base.sha(base.__file__),live_sha256=base.sha(live.__file__))
    if meta.exists() and base.read(meta)!=settings:raise ValueError("Configuration changed; use a new output directory")
    base.write(meta,settings)
    manifest=heldout(args.out/"heldout",args.old,args.count)
    try: chrome=prepare_chrome(args.out/"chrome_reference")
    except Exception as e:
        chrome=None;base.write(args.out/"chrome_reference_error.json",{"error":str(e),"model_inference":False})
        print("Reference calibration unavailable: live result will not be ranked.",type(e).__name__,flush=True)
    backend="uitars" if key=="uitars" else "qwen"
    base.MODELS[backend]=(model_id,revision)
    m=base.LocalModel(backend)
    score(m,args.out/"heldout",manifest,dest/"heldout")
    if chrome:
        score(m,args.out/"chrome_reference",chrome,dest/"chrome_targets")
        if not args.skip_live:
            # Same V2 browser scope/independent artifact oracle. New protocol,
            # no multi-action execution or first-object selection.
            live.prompt=action_prompt; live.parse_action=action_parse
            live.run_live(m,dest/"live_one_action",True)
    else: print("No native-reference/live claim. Inspect chrome_reference_error.json.")
    compare(args.out)

def selftest():
    assert strict_point('{"point_2d":[400,500]}')==[.4,.5]
    assert strict_point('{"point_2d":[400,500]}\n```json\n{"point_2d":[400,500]}\n```')==[.4,.5]
    for bad in ['{"point_2d":[400,500]} {"point_2d":[401,500]}','{"point_2d":[1000,0]}','{"point_2d":[1,2]} explanation','{"point_2d":[true,2]}']:
        assert strict_point(bad) is None
    assert action_parse("qwen","CLICK 999 10",None)=={"action":"click","point":[.999,.01]}
    assert action_parse("qwen","TYPE مصادري",None)=={"action":"type","text":"مصادري"}
    for bad in ["CLICK 4 5\nDONE","CLICK 1000 5","TYPE x\nKEY Enter","CLICK 2.5 5"]:
        assert action_parse("qwen",bad,None) is None
    assert tars_parse("Action: right_single(start_box='(240,80)')",(480,160))=={"action":"right_click","point":[.5,.5]}
    assert tars_parse("Action: click(point='<point>100 200</point>')",(200,400))=={"action":"click","point":[.5,.5]}
    assert tars_parse("Action: click(start_box='(0.4,0.5)')",(480,160)) is None
    assert tars_parse("Action: click(start_box='(480,80)')",(480,160)) is None
    assert tars_parse("Action: click(start_box='(1,2)')\nAction: finished()",(480,160)) is None
    assert tars_parse("Action: type(content='مصادري')",(100,100))=={"action":"type","text":"مصادري"}
    print("18 strict-output checks passed; not GPU/Chrome evidence.")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--model",choices=["all",*MODELS],default="all")
    p.add_argument("--old",type=Path,default=Path("results_v2/pro/manifest.json"))
    p.add_argument("--out",type=Path,default=Path("results_gui_recovery"))
    p.add_argument("--count",type=int,default=24);p.add_argument("--skip-live",action="store_true")
    p.add_argument("--self-test",action="store_true");p.add_argument("--calibrate-only",action="store_true");a=p.parse_args()
    if a.self_test:selftest()
    elif a.calibrate_only:
        try:
            ref=prepare_chrome(a.out/"chrome_reference")
            print("Reference path persisted successfully, targets:",ref["count"])
        except Exception as e:
            base.write(a.out/"chrome_reference_error.json",{"error":str(e)})
            raise
    else:
        if a.count<12 or a.count%12:p.error("count must be a positive multiple of 12")
        run(a)
