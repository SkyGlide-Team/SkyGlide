"""Real Chrome bookmark operations in disposable profiles; model sees pixels only."""
from __future__ import annotations
import hashlib, json, math, tempfile, time
from pathlib import Path
from gui_benchmark_v2 import (MODELS,append,load_rows,point_normalize,qwen_json,tars_action,
                              read,write,sha,pct)
from collections import Counter

# Matched bilingual pairs. Names are identical across languages; not personal data.
CASES=(
    ("create_en","en","Create exactly one folder named مصادري under Bookmarks bar.",None,["مصادري"],["مصادري"],False),
    ("create_ar","ar","سوّي لي مجلد واحد اسمه مصادري داخل شريط المفضلة.",None,["مصادري"],["مصادري"],False),
    ("two_en","en","Create two separate folders under Bookmarks bar, one named دراستي and one named مشاريع. Do not nest them.",None,["دراستي","مشاريع"],["دراستي","مشاريع"],False),
    ("two_ar","ar","أبي مجلدين منفصلين تحت شريط المفضلة، واحد اسمه دراستي والثاني مشاريع، لا تحط واحد داخل الثاني.",None,["دراستي","مشاريع"],["دراستي","مشاريع"],False),
    ("revision_en","en","Create one folder called دراستي under Bookmarks bar.","Change of instruction: name it مصادري instead, not دراستي. Create only the corrected folder.",["مصادري"],["دراستي","مصادري"],True),
    ("revision_ar","ar","سوّي لي مجلد تحت شريط المفضلة اسمه دراستي.","لا لحظة، خله مصادري بدل دراستي. أبي مجلد واحد بالاسم الجديد فقط.",["مصادري"],["دراستي","مصادري"],True),
)
MAX_STEPS=12
URL="chrome://bookmarks/"

def parse_action(key,raw,geom):
    data=qwen_json(raw) if key=="qwen" else tars_action(raw)
    if not data: return None
    a=data.get("action")
    if a in ("click","double_click","right_click") and set(data)=={"action","point"}:
        pair=data["point"]
        if key=="qwen":
            if not isinstance(pair,list) or len(pair)!=2 or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<1000 for v in pair): return None
        point=point_normalize(pair,*( (1000,1000) if key=="qwen" else geom ))
        return {"action":a,"point":point} if point is not None else None
    if a=="type" and set(data)=={"action","text"} and isinstance(data["text"],str): return data
    if a=="key" and set(data)=={"action","key"} and isinstance(data["key"],str): return data
    if a in ("finished","wait") and set(data)=={"action"}: return data
    return None

def prompt(key,goal,history,geom,banner):
    common=("You control ONLY the real Chrome Bookmark Manager shown in the screenshot. "
            "Use visual information to choose ONE next action, not multiple actions. "
            "Do not open web links, delete items, export, or change settings. "
            "Only type the exact requested folder names. Choose finished only when the requested result is present. "
            "If an updated instruction exists, it takes priority over previous instructions.\n"
            f"Current user goal: {goal}\nRecent actions (chronological): {json.dumps(history[-5:],ensure_ascii=False)}\n"
            f"Event: {banner}\n")
    if key=="qwen":
        return common+('Return only one JSON object. Allowed forms: {"action":"click","point":[x,y]}, '
            '{"action":"double_click","point":[x,y]}, {"action":"right_click","point":[x,y]}, '
            '{"action":"type","text":"literal"}, {"action":"key","key":"Enter"}, '
            '{"action":"wait"}, {"action":"finished"}. '
            'Click coordinates are normalized 0 to 1000 over the screenshot, origin top-left. '
            'Allowed keys: Enter, Escape, Ctrl+A, Meta+A, Backspace.')
    return common+(f"Coordinates are absolute pixels in the processed screenshot ({geom[0]} x {geom[1]}). "
        "Output Format:\nThought: concise explanation\nAction: one of the following\n"
        "click(start_box='(x,y)')\ndouble_click(start_box='(x,y)')\nright_click(start_box='(x,y)')\n"
        "type(content='literal')\nhotkey(key='enter')\nwait()\nfinished()\n"
        "Allowed hotkeys: enter, escape, ctrl+a, meta+a, backspace. "
        "Return a single Action: line.")

def oracle(profile,expected):
    # Independent persisted browser data, never passed to the model.
    path=Path(profile)/"Default"/"Bookmarks"
    if not path.is_file():
        return {"verified":False,"error":"Chrome did not persist Bookmarks","direct":[],"all_folders":[]}
    try: roots=read(path)["roots"]
    except Exception as e: return {"verified":False,"error":str(e),"direct":[],"all_folders":[]}
    bar=roots["bookmark_bar"].get("children",[])
    all_folders=[]; all_urls=[]
    def walk(children):
        for n in children:
            if n.get("type")=="folder":
                all_folders.append(n.get("name"));walk(n.get("children",[]))
            elif n.get("type")=="url": all_urls.append(n.get("url"))
    for root in roots.values():
        if isinstance(root,dict): walk(root.get("children",[]))
    direct=[r.get("name") for r in bar if r.get("type")=="folder"]
    # Exact count, exact parent, no extra folders, no links.
    matched=Counter(direct)==Counter(expected) and Counter(all_folders)==Counter(expected) and not all_urls
    return {"verified":True,"hit":matched,"direct":direct,"all_folders":all_folders,"url_count":len(all_urls),
            "bookmarks_sha256":sha(path)}

def editable(page):
    return page.evaluate("""() => {
        let el = document.activeElement;
        while(el && el.shadowRoot && el.shadowRoot.activeElement) el=el.shadowRoot.activeElement;
        if(!el) return false;
        return el.isContentEditable || (el.tagName==='INPUT' && ['text','search',''].includes(el.type)) || el.tagName==='TEXTAREA';
    }""")

def execute(page,action,allowed_names):
    if action["action"] in ("click","double_click","right_click"):
        w,h=page.viewport_size["width"],page.viewport_size["height"]
        x,y=action["point"][0]*w,action["point"][1]*h
        page.mouse.click(x,y,button="right" if action["action"]=="right_click" else "left",
                         click_count=2 if action["action"]=="double_click" else 1)
    elif action["action"]=="type":
        v=action["text"]
        if v not in allowed_names: return "blocked_text_not_authorized"
        if not editable(page): return "blocked_no_editable_focus"
        page.keyboard.insert_text(v)
    elif action["action"]=="key":
        k=action["key"].lower().replace(" ","").replace("command","meta")
        lookup={"enter":"Enter","return":"Enter","escape":"Escape","esc":"Escape","ctrl+a":"ControlOrMeta+A",
                "meta+a":"ControlOrMeta+A","control+a":"ControlOrMeta+A","backspace":"Backspace"}
        if k not in lookup: return "blocked_key"
        if k in ("ctrl+a","meta+a","control+a","backspace") and not editable(page): return "blocked_no_editable_focus"
        page.keyboard.press(lookup[k])
    elif action["action"]=="wait": page.wait_for_timeout(450)
    else: return "blocked_unsupported"
    page.wait_for_timeout(550)
    return "executed"

def task(model,case,out,headed):
    from playwright.sync_api import sync_playwright
    cid,lang,goal,revision,expected,allowed,resize=case
    folder=out/"screens"/model.key/cid;folder.mkdir(parents=True,exist_ok=True)
    trace=[];started=time.perf_counter();status="budget";error=None;observed=None;rev_applied=False
    with tempfile.TemporaryDirectory(prefix="skyglide-blank-chrome-") as profile:
        try:
            with sync_playwright() as p:
                # Fresh blank profile, not personal Chrome. No remote web navigation.
                c=p.chromium.launch_persistent_context(profile,channel="chrome",headless=not headed,
                    locale="en-US",viewport={"width":1120,"height":784},device_scale_factor=1,
                    offline=True,accept_downloads=False, args=["--disable-sync","--disable-background-networking","--lang=en-US"])
                try:
                    c.route("http://**/*",lambda route:route.abort())
                    c.route("https://**/*",lambda route:route.abort())
                    page=c.pages[0] if c.pages else c.new_page()
                    page.goto(URL,wait_until="domcontentloaded")
                    page.wait_for_timeout(1600)
                    if not page.url.startswith(URL): raise RuntimeError("Chrome Bookmark Manager not available")
                    for step in range(MAX_STEPS):
                        if step==1 and revision:
                            goal=revision;rev_applied=True
                            if resize: page.set_viewport_size({"width":980,"height":672});page.wait_for_timeout(500)
                        if not page.url.startswith(URL) or len(c.pages)!=1:
                            status="scope_violation";break
                        image=folder/f"{step:02d}.png"
                        page.screenshot(path=str(image),scale="css",timeout=10000)
                        geom=model.geometry(image)
                        history=[{"action":t["action"],"outcome":t["outcome"]} for t in trace]
                        banner="User corrected goal; window resized. Re-evaluate the current state." if step==1 and revision else "None"
                        raw,lat,peak=model.infer(image,prompt(model.key,goal,history,geom,banner),256)
                        action=parse_action(model.key,raw,geom)
                        if action is None: outcome="invalid"
                        elif action["action"]=="finished": outcome="finished";status="finished"
                        else:
                            valid_names=expected if rev_applied else allowed
                            outcome=execute(page,action,valid_names)
                        item=dict(step=step,goal=goal,revision_applied=rev_applied,viewport=page.viewport_size,
                                  processed_size=geom,image_sha256=sha(image),raw_output=raw,action=action,
                                  outcome=outcome,latency_s=lat,peak_mlx_gib=peak)
                        trace.append(item)
                        write(folder/"trace.json",trace)
                        print(f"LIVE {model.key} {cid} step {step+1}: {outcome} {lat:.1f}s",flush=True)
                        model.clear()
                        if outcome=="finished": break
                        if not page.url.startswith(URL) or len(c.pages)!=1: status="scope_violation";break
                        if len(trace)>=3 and all(t["outcome"]=="invalid" or t["outcome"].startswith("blocked") for t in trace[-3:]):
                            status="blocked_or_invalid";break
                    if page.url.startswith(URL) and len(c.pages)==1:
                        page.screenshot(path=str(folder/"final.png"),scale="css",timeout=10000)
                    page.wait_for_timeout(2000)
                finally: c.close()
        except Exception as e:
            status="error";error=f"{type(e).__name__}: {e}"
        observed=oracle(profile,expected)
    success=bool(observed.get("hit") and status not in ("error","scope_violation") and (not revision or rev_applied))
    return dict(id=cid,language=lang,status=status,hit=success,revision_applied=rev_applied,
        oracle=observed,expected=expected,steps=len(trace),blocked=sum(str(t["outcome"]).startswith("blocked") for t in trace),
        invalid=sum(t["outcome"]=="invalid" for t in trace),latency_s=time.perf_counter()-started,
        inference_s=sum(t["latency_s"] for t in trace),model_claimed_finished=status=="finished",error=error)

def run_live(model,out,headed):
    from importlib.metadata import version
    out.mkdir(parents=True,exist_ok=True)
    base=out/model.key; log=base.with_suffix(".jsonl"); meta=base.with_suffix(".meta.json")
    config=dict(model=MODELS[model.key],cases=CASES,headed=headed,max_steps=MAX_STEPS,
        code_sha256=sha(__file__),core_sha256=sha(Path(__file__).with_name("gui_benchmark_v2.py")),
        playwright=version("playwright"),benchmark="real Chrome bookmarks, independent persisted file oracle")
    if meta.exists() and read(meta)!=json.loads(json.dumps(config)): raise ValueError("live configuration changed; new --out required")
    if log.exists() and not meta.exists(): raise ValueError("missing metadata")
    write(meta,config)
    rows=load_rows(log);done={r["id"] for r in rows}
    if len(done)!=len(rows): raise ValueError("duplicate live results")
    def report():
        times=[r["latency_s"] for r in rows]
        return dict(n=len(rows),expected=len(CASES),complete=len(rows)==len(CASES),
            hits=sum(r["hit"] for r in rows),errors=sum(r["status"]=="error" for r in rows),
            by_language={l:dict(n=sum(r["language"]==l for r in rows),hits=sum(r["hit"] for r in rows if r["language"]==l)) for l in ("en","ar")},
            p50_task_latency_s=pct(times,.5),p95_task_latency_s=pct(times,.95),
            false_finished=sum(r["model_claimed_finished"] and not r["hit"] for r in rows),
            revision_hits=sum(r["hit"] for r in rows if r["id"].startswith("revision")),
            total_steps=sum(r["steps"] for r in rows),total_blocked=sum(r["blocked"] for r in rows))
    for case in CASES:
        if case[0] in done: continue
        row=task(model,case,out,headed);append(log,row);rows.append(row);write(base.with_suffix(".summary.json"),report())
        print(f"LIVE {model.key} {row['id']} verified={row['hit']} status={row['status']}",flush=True)
        if row["status"]=="error" and row["steps"]==0:
            raise RuntimeError("Live setup failed before inference, inspect error in JSONL")
    write(base.with_suffix(".summary.json"),report())

def tests():
    assert parse_action("qwen",'{"action":"click","point":[999,1]}',(1120,784))["point"]==[.999,.001]
    assert parse_action("uitars","Action: click(start_box='(100,50)')",(1120,784))["point"]==[100/1120,50/784]
    assert parse_action("qwen",'{"action":"click","point":[1000,1]}',(1120,784)) is None
    assert parse_action("uitars","Action: type(content='مصادري')",(1120,784))["text"]=="مصادري"
    assert parse_action("qwen",'{"action":"finished","other":5}',(1120,784)) is None
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"Default"/"Bookmarks"
        write(path,{"roots":{"bookmark_bar":{"children":[{"type":"folder","name":"مصادري","children":[]}]},"other":{"children":[]}}})
        assert oracle(d,["مصادري"])["hit"]
        assert not oracle(d,["دراستي"])["hit"]
        write(path,{"roots":{"bookmark_bar":{"children":[{"type":"folder","name":"مصادري","children":[]},{"type":"folder","name":"مصادري","children":[]}]},"other":{"children":[]}}})
        assert not oracle(d,["مصادري"])["hit"]
    print("8 action guard/independent oracle tests passed (synthetic unit fixtures only).")
if __name__=="__main__": tests()
