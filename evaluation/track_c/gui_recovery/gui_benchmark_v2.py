#!/usr/bin/env python3
"""SkyGlide local model selection: frozen ScreenSpot-Pro subset + real Chrome sandbox."""
from __future__ import annotations
import argparse, ast, csv, hashlib, importlib.metadata as md, json, math, os
import platform, random, re, subprocess, sys, time
from collections import defaultdict
from pathlib import Path

MODELS = {
    "qwen": ("mlx-community/Qwen3-VL-4B-Instruct-4bit", "2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b"),
    "uitars": ("mlx-community/UI-TARS-1.5-7B-4bit", "cca0e360e25322cdf480cf841e301b6d55bce9e0"),
}
PRO = "likaixin/ScreenSpot-Pro"
PRO_REV = "210e78d3844251110bff86c95835ebd37a6930fa"
SEED = 20261225
GROUPS = ("CAD", "Creative", "Dev", "Office", "OS", "Scientific")
TYPES = ("icon", "text")
NUM = r"-?\d+(?:\.\d+)?"

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path): return json.loads(Path(path).read_text(encoding="utf-8"))
def write(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)
def pct(values, p):
    if not values: return None
    s = sorted(values); i = (len(s)-1)*p; lo = int(i)
    return s[lo] + (s[min(lo+1,len(s)-1)]-s[lo])*(i-lo)
def hit(point, bbox):
    return bool(point is not None and bbox[0] <= point[0] <= bbox[2] and bbox[1] <= point[1] <= bbox[3])

def aligned_size(w, h, max_side=2240, max_pixels=2_200_000):
    # Same image for both models; 28-aligned to avoid additional UI-TARS smart rounding.
    if min(w,h)<=0: raise ValueError("invalid image size")
    s=min(1, max_side/max(w,h), math.sqrt(max_pixels/(w*h)))
    return max(28, int(w*s/28)*28), max(28, int(h*s/28)*28)

def bbox_norm(b, w, h):
    if len(b)!=4: raise ValueError("bbox must be XYXY")
    x,y,X,Y=map(float,b)
    if not (0<=x<X<=w and 0<=y<Y<=h): raise ValueError(f"invalid XYXY: {b} on {w}x{h}")
    return [x/w,y/h,X/w,Y/h]

def qwen_json(raw):
    raw=re.sub(r"<think>.*?</think>", "",raw,flags=re.S).strip()
    raw=re.sub(r"^\x60\x60\x60(?:json)?\s*|\s*\x60\x60\x60$", "", raw, flags=re.I).strip()
    try: obj=json.loads(raw)
    except (ValueError,TypeError): return None
    return obj if isinstance(obj,dict) else None

def point_normalize(pair, w, h):
    if not isinstance(pair,(list,tuple)) or len(pair)!=2: return None
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in pair): return None
    x,y=pair
    if not (0<=x<w and 0<=y<h): return None
    return [x/w,y/h]

def tars_action(raw):
    """Parse exactly one native action with literals only; never eval/exec model output."""
    lines=re.findall(r"^\s*Action\s*:\s*(.+)$",raw,flags=re.M)
    if len(lines)!=1: return None
    try: call=ast.parse(lines[0].strip(),mode="eval").body
    except (SyntaxError,ValueError): return None
    if not isinstance(call,ast.Call) or not isinstance(call.func,ast.Name) or call.args: return None
    kw={}
    for k in call.keywords:
        if k.arg is None or k.arg in kw or not isinstance(k.value,ast.Constant) or not isinstance(k.value.value,str): return None
        kw[k.arg]=k.value.value
    name=call.func.id
    if name in ("click","double_click","right_click"):
        if set(kw) not in ({"start_box"},{"point"}): return None
        v=next(iter(kw.values()))
        v=v.replace("<|box_start|>","").replace("<|box_end|>","").replace("<point>","").replace("</point>","").strip()
        m=re.fullmatch(rf"\(\s*({NUM})\s*,\s*({NUM})\s*\)",v) or re.fullmatch(rf"({NUM})\s+({NUM})",v)
        if not m: return None
        return {"action":name,"point":[float(x) for x in m.groups()]}
    if name=="type" and set(kw)=={"content"}: return {"action":"type","text":kw["content"]}
    if name=="hotkey" and set(kw)=={"key"}: return {"action":"key","key":kw["key"]}
    if name in ("finished","wait") and not kw: return {"action":name}
    return None

def grounding(model, raw, geometry):
    if model=="qwen":
        data=qwen_json(raw)
        return [v/1000 for v in data["point_2d"]] if data and set(data)=={"point_2d"} and isinstance(data["point_2d"],list) and len(data["point_2d"])==2 and all(type(v) in (int,float) and math.isfinite(v) and 0<=v<=1000 for v in data["point_2d"]) else None
    data=tars_action(raw)
    return point_normalize(data["point"],*geometry) if data and data["action"]=="click" else None

def grounding_prompt(model,instruction,geometry):
    if model=="qwen":
        return 'Locate the center of the target element. Return only a JSON object {"point_2d":[x,y]} with coordinates normalized from 0 to 1000 on the entire image, origin top left. User instruction: '+instruction
    return ("You are a GUI agent. Identify the target from the screenshot. Return one click at its center. Use ABSOLUTE pixel coordinates of the model's processed image "
            f"({geometry[0]} pixels wide, {geometry[1]} pixels high), origin top-left, never normalized.\n"
            "Output Format:\nThought: concise explanation\nAction: click(start_box='(x,y)')\nUser Instruction: "+instruction)

def prepare_pro(root, n, max_side):
    from huggingface_hub import HfApi,hf_hub_download
    from PIL import Image
    root.mkdir(parents=True,exist_ok=True); path=root/"manifest.json"
    if path.exists():
        manifest=read(path)
        if (manifest["count"],manifest["max_side"],manifest["revision"],manifest["seed"])!=(n,max_side,PRO_REV,SEED):
            raise ValueError("Frozen manifest differs: use a new output directory")
        for case in manifest["cases"]:
            if sha(root/case["image"])!=case["image_sha256"]: raise ValueError("image integrity mismatch")
        return manifest
    paths=HfApi().list_repo_files(PRO,repo_type="dataset",revision=PRO_REV)
    anns=sorted(p for p in paths if p.startswith("annotations/") and p.endswith(".json"))
    if len(anns)!=26: raise RuntimeError(f"Expected 26 annotation files, found {len(anns)}")
    pool=defaultdict(list)
    seen=set()
    for p in anns:
        rows=read(hf_hub_download(PRO,p,repo_type="dataset",revision=PRO_REV))
        for row in rows:
            if row["id"] in seen: raise ValueError("duplicate dataset id")
            seen.add(row["id"])
            pool[(row["group"],row["ui_type"])].append(row)
    keys=sorted((g,t) for g in GROUPS for t in TYPES)
    if set(pool)!=set(keys): raise RuntimeError(f"Unexpected strata: {sorted(pool)}")
    rng=random.Random(SEED)
    for k in keys:
        pool[k].sort(key=lambda x:x["id"]); rng.shuffle(pool[k])
        if len(pool[k])<n//len(keys): raise ValueError("insufficient cases in stratum")
    selected=[]
    for _ in range(n//len(keys)):
        for k in keys: selected.append(pool[k].pop())
    rng.shuffle(selected); cases=[]
    (root/"images").mkdir(exist_ok=True)
    for i,row in enumerate(selected):
        rel="images/"+row["img_filename"]
        if rel not in paths: raise ValueError("Unknown screenshot path")
        src=hf_hub_download(PRO,rel,repo_type="dataset",revision=PRO_REV)
        im=Image.open(src).convert("RGB"); w,h=im.size
        if list(row["img_size"])!=[w,h]: raise ValueError("dataset image dimension mismatch")
        size=aligned_size(w,h,max_side)
        dest=root/"images"/f"{i:03d}.png"
        im.resize(size,Image.Resampling.LANCZOS).save(dest)
        cases.append(dict(id=row["id"],instruction=row["instruction"],group=row["group"],ui_type=row["ui_type"],
             application=row["application"],platform=row["platform"],source_file=rel,
             original_size=[w,h],inference_size=list(size),image=str(dest.relative_to(root)),
             image_sha256=sha(dest),bbox=bbox_norm(row["bbox"],w,h)))
        print(f"Prepared {len(cases)}/{n}: {row['application']}",flush=True)
    manifest=dict(dataset=PRO,revision=PRO_REV,seed=SEED,count=n,max_side=max_side,
                  sampling="balanced six groups x text/icon; deterministic",cases=cases)
    write(path,manifest)
    with (root/"arabic_template.csv").open("w",encoding="utf-8-sig",newline="") as f:
        wr=csv.writer(f);wr.writerow(["id","english","arabic"]);wr.writerows((r["id"],r["instruction"],"") for r in cases)
    return manifest

class LocalModel:
    def __init__(self,key):
        import mlx.core as mx
        from mlx_vlm import load,generate
        from mlx_vlm.prompt_utils import apply_chat_template
        from mlx_vlm.utils import load_config
        from huggingface_hub import snapshot_download
        self.mx=mx;self.generate=generate;self.template=apply_chat_template;self.key=key
        model_id,rev=MODELS[key]
        print("Loading pinned model",model_id,rev,flush=True)
        patterns=["*.json","*.safetensors","*.txt","*.model","*.tiktoken","*.jinja"]
        from huggingface_hub.errors import LocalEntryNotFoundError
        try: local=snapshot_download(model_id,revision=rev,allow_patterns=patterns,local_files_only=True)
        except LocalEntryNotFoundError: local=snapshot_download(model_id,revision=rev,allow_patterns=patterns)
        self.model,self.processor=load(local);self.config=load_config(local);self.geometry_cache={}
    def geometry(self,path):
        from PIL import Image
        with Image.open(path) as im:
            size=im.size
            if self.key=="qwen": return size
            if size in self.geometry_cache: return self.geometry_cache[size]
            # Inspect the actual processor's patch grid, not the reference target.
            ip=getattr(self.processor,"image_processor",None)
            if ip is None: raise RuntimeError("UI-TARS image_processor missing")
            result=ip.preprocess(images=im.convert("RGB"),return_tensors="np")
            grid=result.get("image_grid_thw")
            if grid is None or len(grid)!=1: raise RuntimeError("UI-TARS processor grid unavailable: cannot score coordinates safely")
            patch=int(getattr(ip,"patch_size",14))
            _,h,w=map(int,grid[0])
            geom=(w*patch,h*patch)
            if min(geom)<=0: raise RuntimeError("invalid processed geometry")
            self.geometry_cache[size]=geom
            print(f"UI-TARS input {size}; processor coordinate space {geom}",flush=True)
            return geom
    def infer(self,path,prompt,tokens=192):
        if hasattr(self.mx,"reset_peak_memory"): self.mx.reset_peak_memory()
        start=time.perf_counter()
        p=self.template(self.processor,self.config,prompt,num_images=1)
        result=self.generate(self.model,self.processor,p,[str(path)],max_tokens=tokens,temperature=0.0,verbose=False)
        self.mx.synchronize()
        text=getattr(result,"text",result)
        if not isinstance(text,str): raise TypeError("Unexpected model response")
        peak=self.mx.get_peak_memory()/1024**3 if hasattr(self.mx,"get_peak_memory") else None
        return text,time.perf_counter()-start,peak
    def clear(self):
        if hasattr(self.mx,"clear_cache"): self.mx.clear_cache()

def append(path,row):
    with path.open("a",encoding="utf-8") as f: f.write(json.dumps(row,ensure_ascii=False)+"\n");f.flush();os.fsync(f.fileno())

def load_rows(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()] if path.exists() else []

def summary(rows,total):
    groups=defaultdict(list)
    for r in rows: groups[r.get("language","en")].append(r)
    times=[r["latency_s"] for r in rows if r.get("latency_s") is not None]
    return dict(n=len(rows),expected=total,complete=len(rows)==total,hits=sum(r["hit"] for r in rows),
      accuracy=sum(r["hit"] for r in rows)/len(rows) if rows else None,
      invalid=sum(r["status"]=="invalid" for r in rows),errors=sum(r["status"]=="error" for r in rows),
      p50_latency_s=pct(times,.5),p95_latency_s=pct(times,.95),
      peak_mlx_gib=max((r["peak_mlx_gib"] for r in rows if r.get("peak_mlx_gib") is not None),default=None),
      by_language={k:dict(n=len(rs),hits=sum(r["hit"] for r in rs),accuracy=sum(r["hit"] for r in rs)/len(rs)) for k,rs in sorted(groups.items())},
      by_group={g:dict(n=sum(r["group"]==g for r in rows),hits=sum(r["hit"] for r in rows if r["group"]==g)) for g in sorted({r["group"] for r in rows})},
      by_ui_type={t:dict(n=sum(r["ui_type"]==t for r in rows),hits=sum(r["hit"] for r in rows if r["ui_type"]==t)) for t in sorted({r["ui_type"] for r in rows})})

def run_pro(model,root,manifest,arabic_path=None):
    translations={}
    if arabic_path:
        with Path(arabic_path).open(encoding="utf-8-sig",newline="") as f:
            for r in csv.DictReader(f):
                if r["arabic"].strip():
                    if r["id"] in translations: raise ValueError("duplicate translation")
                    translations[r["id"]]=r["arabic"].strip()
        if not translations or not set(translations)<=set(c["id"] for c in manifest["cases"]): raise ValueError("invalid translation IDs")
    jobs=[(c,"en",c["instruction"]) for c in manifest["cases"]]
    jobs.extend((c,"ar",translations[c["id"]]) for c in manifest["cases"] if c["id"] in translations)
    base=root/(model.key+("_bilingual" if arabic_path else ""))
    log=base.with_suffix(".jsonl")
    meta=dict(model=MODELS[model.key],manifest_sha256=sha(root/"manifest.json"), max_tokens=192,
              script_sha256=sha(__file__),translation_sha256=sha(arabic_path) if arabic_path else None,
              versions={p:md.version(p) for p in ("mlx","mlx-vlm","huggingface-hub","pillow","transformers")})
    meta_path=base.with_suffix(".meta.json")
    if meta_path.exists() and read(meta_path)!=json.loads(json.dumps(meta)): raise ValueError("run config changed; new directory required")
    if log.exists() and not meta_path.exists(): raise ValueError("missing metadata")
    write(meta_path,meta)
    rows=load_rows(log);done={(r["id"],r["language"]) for r in rows}
    if len(done)!=len(rows): raise ValueError("duplicate results")
    if len(done)<len(jobs):
        c,_,ins=jobs[0];path=root/c["image"];g=model.geometry(path)
        model.infer(path,grounding_prompt(model.key,ins,g));model.clear()
    for c,lang,ins in jobs:
        if (c["id"],lang) in done: continue
        path=root/c["image"]; start=time.perf_counter();raw="";point=None;peak=None;g=None;err=None
        try:
            g=model.geometry(path);raw,lat,peak=model.infer(path,grounding_prompt(model.key,ins,g))
            point=grounding(model.key,raw,g)
            status="ok" if point is not None else "invalid"
        except Exception as e: status="error";err=f"{type(e).__name__}: {e}";lat=time.perf_counter()-start
        row=dict(id=c["id"],language=lang,group=c["group"],ui_type=c["ui_type"],application=c["application"],
                 status=status,hit=hit(point,c["bbox"]),point=point,bbox=c["bbox"],raw_output=raw,
                 processed_size=g,latency_s=lat,peak_mlx_gib=peak,error=err)
        append(log,row);rows.append(row);write(base.with_suffix(".summary.json"),summary(rows,len(jobs)))
        print(f"PRO {model.key} {len(rows)}/{len(jobs)} {status} hit={row['hit']} {lat:.1f}s",flush=True);model.clear()
        if len(rows)>=3 and all(r["status"]=="error" for r in rows[-3:]): raise RuntimeError("Three inference failures, inspect report")
    write(base.with_suffix(".summary.json"),summary(rows,len(jobs)))

def self_test():
    assert aligned_size(3840,2160)==(1960,1092)
    assert bbox_norm([100,200,300,400],1000,1000)==[.1,.2,.3,.4]
    assert grounding("qwen",'{"point_2d":[500,250]}',(1600,900))
    assert grounding("uitars","Thought: target\nAction: click(start_box='<|box_start|>(1334,113)<|box_end|>')",(1596,896))==[1334/1596,113/896]
    assert grounding("uitars","Action: click(point='<point>1334 113</point>')",(1596,896))
    assert grounding("uitars","Action: click(start_box='(1600,10)')",(1596,896)) is None
    assert tars_action("Action: click(start_box='(1,2)')\nAction: finished()") is None
    assert tars_action("Action: __import__('os')") is None
    assert tars_action("Action: type(content='مصادري')")=={"action":"type","text":"مصادري"}
    assert grounding("qwen",'{"point_2d":[true,250]}',(1600,900)) is None
    print("10 coordinate, scoring and parser checks passed. No inference.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",choices=["all",*MODELS],default="all")
    p.add_argument("--suite",choices=["all","pro","live"],default="all")
    p.add_argument("--out",type=Path,default=Path("results_v2"))
    p.add_argument("--count",type=int,default=36,help="multiple of 12")
    p.add_argument("--max-side",type=int,default=2240)
    p.add_argument("--arabic",type=Path)
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--prepare-only",action="store_true")
    p.add_argument("--headed",action="store_true")
    args=p.parse_args()
    if args.self_test: self_test();return
    if args.count<12 or args.count%12 or args.max_side<672: p.error("count must be a positive multiple of 12; max-side >=672")
    args.out=args.out.resolve()
    if args.suite in ("all","pro"): manifest=prepare_pro(args.out/"pro",args.count,args.max_side)
    if args.prepare_only: return
    if platform.system()!="Darwin" or platform.machine()!="arm64": raise SystemExit("Use native Apple Silicon Python")
    if args.model=="all":
        failures=[]
        for key in MODELS:
            cmd=[sys.executable,str(Path(__file__).resolve()),"--model",key,"--suite",args.suite,"--out",str(args.out),
                 "--count",str(args.count),"--max-side",str(args.max_side)]
            if args.arabic: cmd+=["--arabic",str(args.arabic.resolve())]
            if args.headed: cmd+=["--headed"]
            if subprocess.run(cmd).returncode: failures.append(key)
        reports={}
        for sub in ("pro","live"):
            for key in MODELS:
                suffix="_bilingual" if sub=="pro" and args.arabic else ""
                f=args.out/sub/(key+suffix+".summary.json")
                if f.exists(): reports.setdefault(sub,{})[key]=read(f)
        paired={}
        for sub in ("pro","live"):
            if args.suite not in ("all",sub): continue
            suffix="_bilingual" if sub=="pro" and args.arabic else ""
            maps=[{(r["id"],r["language"]):r for r in load_rows(args.out/sub/(key+suffix+".jsonl"))} for key in MODELS]
            keys=set(maps[0]) & set(maps[1])
            paired[sub]={lang:{"n":len(v),"both_hit":sum(maps[0][k]["hit"] and maps[1][k]["hit"] for k in v),
                  "qwen_only":sum(maps[0][k]["hit"] and not maps[1][k]["hit"] for k in v),
                  "uitars_only":sum(maps[1][k]["hit"] and not maps[0][k]["hit"] for k in v),
                  "both_miss":sum(not maps[0][k]["hit"] and not maps[1][k]["hit"] for k in v)}
                  for lang in sorted({k[1] for k in keys}) for v in [[k for k in keys if k[1]==lang]]}
        write(args.out/"comparison.json",{"reports":reports,"paired":paired,"failed_processes":failures,
            "comparable_complete":not failures and all(len(reports.get(sub,{}))==2 and all(r["complete"] and not r["errors"] for r in reports[sub].values()) for sub in ("pro","live") if args.suite in ("all",sub))})
        print(json.dumps(reports,ensure_ascii=False,indent=2))
        if failures: raise SystemExit("Failed processes: "+str(failures))
        return
    model=LocalModel(args.model)
    if args.suite in ("all","pro"): run_pro(model,args.out/"pro",manifest,args.arabic)
    if args.suite in ("all","live"):
        from chrome_tasks import run_live
        run_live(model,args.out/"live",args.headed)

if __name__=="__main__": main()
