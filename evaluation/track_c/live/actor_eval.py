"""Pinned GUI-Actor action head. Scores points only, never clicks."""
from argparse import ArgumentParser
from hashlib import sha256
from importlib.metadata import version
import json
import math
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
SOURCE = "23f27214d5043bc79dce3523af030364aadc4a0e"
MODEL = "microsoft/GUI-Actor-3B-Qwen2.5-VL"
REV = "5fb97348752cb3d50be9709f47d9ae6c99725949"


def measure(point, box, width, height):
    if not point:
        return "no_point"
    if len(point)!=2 or not all(math.isfinite(x) and 0<=x<=1 for x in point):
        return "invalid"
    if box is None:
        return "absent_pointer"
    x,y = point[0]*width,point[1]*height
    return "hit" if (box["x"]<=x<box["x"]+box["width"] and
                     box["y"]<=y<box["y"]+box["height"]) else "miss"


def main():
    p = ArgumentParser()
    p.add_argument("--check",action="store_true")
    p.add_argument("--output",type=Path)
    args = p.parse_args()
    manifest = json.loads((HERE/"manifest.json").read_bytes())
    if manifest["actor"] != SOURCE or manifest["weights"] != REV:
        raise ValueError("unexpected pins")
    for name,h in manifest["sha256"].items():
        if sha256((HERE/name).read_bytes()).hexdigest()!=h:
            raise ValueError("changed file")
    cases = json.loads((HERE/"cases.json").read_bytes())
    if [x["case"] for x in cases]!=["missing","dialog","moved","closed"]:
        raise ValueError("changed inputs")
    if args.check:
        box = cases[1]["bbox"]
        if (measure([.45,.60],box,800,560),measure([.5,.5],None,800,560),
            measure([.01,.01],box,800,560))!=("hit","absent_pointer","miss"):
            raise ValueError("invalid scorer")
        print("Package and scorer verified",manifest["c"])
        return
    if args.output is None or args.output.exists():
        p.error("use --output with a fresh result ZIP")
    import torch
    from PIL import Image
    from transformers import AutoProcessor
    from gui_actor.modeling_qwen25vl import Qwen2_5_VLForConditionalGenerationWithPointer
    from gui_actor.inference import inference
    from gui_actor.constants import grounding_system_message
    if not torch.cuda.is_available():
        raise RuntimeError("GPU required")
    processor = AutoProcessor.from_pretrained(MODEL, revision=REV, trust_remote_code=False)
    model = Qwen2_5_VLForConditionalGenerationWithPointer.from_pretrained(
        MODEL, revision=REV, torch_dtype=torch.float16, use_safetensors=True,
        device_map="cuda:0", attn_implementation="sdpa").eval()
    results = []
    for item in cases:
        im = Image.open(HERE/(item["case"]+".png")).convert("RGB")
        conversation = [dict(role="system",content=[dict(type="text",text=grounding_system_message)]),
            dict(role="user",content=[dict(type="image",image=im),
                dict(type="text",text="Locate the enabled Download CSV button in the active view.")])]
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        start = perf_counter()
        with torch.inference_mode():
            pred = inference(conversation,model,processor.tokenizer,processor,use_placeholder=True,topk=3)
        torch.cuda.synchronize()
        ms = (perf_counter()-start)*1000
        points = pred["topk_points"] or []
        results.append(dict(view=item["case"],ms=round(ms,2),
            peak_allocated_mib=round(torch.cuda.max_memory_allocated()/2**20),
            result=measure(points[0] if points else None,item["bbox"],*im.size)))
        del pred
    data = dict(source=SOURCE,weights=REV,fixture_revision=manifest["c"],model=MODEL,
                runtime={k:version(k) for k in ("torch","transformers","qwen-vl-utils","accelerate","pillow")},
                device=torch.cuda.get_device_name(),results=results)
    with ZipFile(args.output,"x",ZIP_DEFLATED) as z:
        z.writestr("actor.json",json.dumps(data,indent=2))
    print(data)


if __name__=="__main__":
    main()
