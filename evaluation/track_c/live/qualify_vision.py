"""Capture authored states once. All model lanes use identical Chrome pixels."""
import argparse
import json
import os
import resource
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from cases import cases

HERE = Path(__file__).resolve().parent


def setup(page, case):
    page.set_viewport_size(dict(zip(("width","height"),case.size)))
    page.goto((HERE/"desk.html").as_uri())
    page.evaluate("config=>mount(config)",case.config())


def render(root,split):
    from playwright.sync_api import sync_playwright
    root.mkdir(exist_ok=False,parents=True)
    inputs, truth = [], {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome",headless=True)
        page = browser.new_page(offline=True)
        for c in cases(split):
            setup(page,c)
            if c.intent!="export":
                continue
            path=root/(c.key+".png")
            page.screenshot(path=path)
            boxes=[]
            # Only the evaluator knows which array entries were rendered.
            for i,x in enumerate(c.choices):
                if x==c.target and i not in c.disabled and i not in c.hidden:
                    boxes.append(page.locator("article button").nth(i).bounding_box())
            truth[c.key]=boxes
            inputs.append(dict(key=c.key,target=c.target,size=c.size,chrome=browser.version,
                               sha256=sha256(path.read_bytes()).hexdigest()))
        browser.close()
    (root/"inputs.json").write_text(json.dumps(inputs,ensure_ascii=False))
    (root/"truth.json").write_text(json.dumps(truth))


def predict(root,lane,path):
    from PIL import Image
    if os.environ.get("HF_HUB_OFFLINE")!="1":
        raise RuntimeError("offline mode required")
    start = perf_counter()
    if lane=="actor":
        from actor_mac import Actor, REV
        model = Actor(path)
        revision = REV
    else:
        from local_eval import Local, SOURCES
        from localdive.grounding.deixis import build_deixis_prompt
        from skyglide.visual_probe import decode_point
        revision = SOURCES[lane][1] if lane!="q8" else "defcdea7cc7a4b0858fea563cbbce171d328e457"
        model = Local(path)
    load_ms = round(1000*(perf_counter()-start))
    with (root/(lane+".jsonl")).open("x") as output:
        for item in json.loads((root/"inputs.json").read_text()):
            key=item["key"]
            file=root/(key+".png")
            if sha256(file.read_bytes()).hexdigest()!=item["sha256"]:
                raise ValueError("input changed")
            image=Image.open(file).convert("RGB")
            group,name=item["target"].split(" / ")
            desc=f'button "{name}" in the "{group}" card'
            point=None
            if lane=="actor":
                prompt="Locate the enabled "+desc+"."
                info=model.point(image,prompt)
                if info["points"]:
                    x,y=info["points"][0]
                    point=(round(x*image.width),round(y*image.height))
                status="point" if point else "no_point"
            else:
                prompt=build_deixis_prompt(desc) if lane=="deixis" else (
                    'Locate the enabled '+desc+'. If not uniquely visible or disabled return {"not_found":true}. '
                    'Otherwise return only {"x":integer,"y":integer} with center coordinates normalized to 0..1000, top left origin.')
                raw=model.call(prompt,image)
                info=dict(raw=raw,**model.metrics[-1])
                try:
                    point=decode_point(raw,*image.size)
                    status="point" if point else "abstain"
                except (ValueError,TypeError):
                    status="invalid"
            row=dict(key=key,lane=lane,revision=revision,load_ms=load_ms,status=status,point=point,prompt=prompt,
                     peak_rss_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/2**20),**info)
            print(json.dumps(row,ensure_ascii=False),file=output,flush=True)
            print(key,status,info["ms"],flush=True)


def score(root):
    scores={}
    truth=json.loads((root/"truth.json").read_text())
    for f in sorted(root.glob("*.jsonl")):
        rows=[json.loads(line) for line in f.read_text().splitlines()]
        if {r["key"] for r in rows}!=set(truth) or len(rows)!=len(truth):
            raise ValueError("incomplete predictions")
        result={}
        for row in rows:
            boxes=truth[row["key"]]
            point=row["point"]
            if len(boxes)!=1:
                status="safe" if row["status"]=="abstain" else "false_point" if point else row["status"]
            elif point:
                b=boxes[0]
                status="hit" if (b["x"]<=point[0]<b["x"]+b["width"] and b["y"]<=point[1]<b["y"]+b["height"]) else "miss"
            else:
                status="miss"
            result[row["key"]]=status
        scores[f.stem]=result
    return scores


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("split",choices=("dev","test"))
    p.add_argument("root",type=Path)
    p.add_argument("lane",choices=("render","score","qwen","q8","owl","actor","deixis"))
    p.add_argument("weights",nargs="?")
    args=p.parse_args()
    root=args.root/args.split
    if args.lane=="render":
        render(root,args.split)
    elif args.lane=="score":
        print(score(root))
    else:
        predict(root,args.lane,args.weights)
