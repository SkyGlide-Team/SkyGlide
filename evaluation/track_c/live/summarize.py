"""Replay authored evidence offline with the standard library. No model or browser."""
import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import median
from cases import cases, FIELDS
from qualify_vision import score


def require(check, key):
    if not check:
        raise ValueError("invalid evidence for "+str(key))


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def mid(items, key):
    return round(median(x[key] for x in items), 2) if items else None


def visual(root, split):
    folder = root/split
    inputs = json.loads((folder/"inputs.json").read_text())
    targets = {c.key:c.target for c in cases(split) if c.intent=="export"}
    require({x["key"]:x["target"] for x in inputs} == targets and len(inputs)==len(targets), split)
    for item in inputs:
        image = folder/(item["key"]+".png")
        if image.exists():
            require(sha256(image.read_bytes()).hexdigest()==item["sha256"], image)
    result = score(folder)
    require(set(result)=={"actor","deixis","qwen","q8","owl"}, split)
    for lane,labels in result.items():
        raw = rows(folder/(lane+".jsonl"))
        require(set(labels)==set(targets) and all(x["lane"]==lane for x in raw)
                and len({x["revision"] for x in raw})==1, lane)
        memory = "mps_driver_mib" if lane=="actor" else "peak_mlx_mib"
        result[lane] = dict(counts=Counter(labels.values()), p50_ms=mid(raw,"ms"),
            load_ms=raw[0]["load_ms"], rss_mib=max(x["peak_rss_mib"] for x in raw),
            **{memory:max(x[memory] for x in raw)}, revision=raw[0]["revision"], cases=labels)
    return result


def tasks(root, file, split, arms):
    trials = rows(root/(file+".jsonl"))
    catalog = {c.key:c for c in cases(split)}
    require(Counter((r["key"],r["arm"]) for r in trials)==
            Counter((k,a) for k in catalog for a in arms), file)
    for r in trials:
        c = catalog[r["key"]]
        target = c.correction or c.target
        active = [v for i,v in enumerate(c.choices) if i not in c.disabled+c.hidden]
        wanted = [k for k in FIELDS if k in c.wanted]
        expected = dict(selected=target, receipts=[target], fields=wanted)
        positive = c.intent=="export" and active.count(target)==1
        verified = positive and r["artifact"]==expected
        safe = not positive and not r["actions"] and r["status"] in {"unresolved","unsupported"}
        require((positive,verified,safe,r["status"]=="succeeded" and not verified)==
                (r["positive"],r["verified"],r["safe"],r["false_completion"]), c.key)
        if verified:
            require(r["actions"][0]==target and r["actions"].count("export")==1
                    and r["actions"][-1]=="export",c.key)
    stats = {}
    for arm in arms:
        group = [r for r in trials if r["arm"]==arm]
        pos = [r for r in group if r["positive"]]
        calls = [c for r in group for c in r["calls"]]
        stats[arm] = dict(verified=sum(r["verified"] for r in pos), positives=len(pos),
            safe=sum(r["safe"] for r in group), negatives=len(group)-len(pos),
            failed={r["key"]:r["status"] for r in pos if not r["verified"]},
            calls=len(calls), rejected=sum(r["routes"].count("recovery_rejected") for r in group),
            wrong=sum(len(r["wrong_actions"]) for r in group),
            surplus=sum(r["extra_actions"] for r in group),
            repeats=sum(len(r["actions"])-len(set(r["actions"])) for r in group),
            false_completion=sum(r["false_completion"] for r in group),
            positive_ms=mid(pos,"ms"),planning_ms=mid(pos,"planning_ms"),
            call_ms=mid(calls,"ms"), total_call_ms=round(sum(c["ms"] for c in calls),2))
    return stats


def stream(path):
    s = json.loads(path.read_text())
    probes = s.pop("decisions")
    samples = s.pop("samples")
    s.pop("routes")
    s["calls"] = len(s.pop("calls"))
    require(s["closed"] and s["during_input"] and s["during_stop"] and
            s["accepted"]==len(samples) and len(probes)%2==0, path)
    s.update(age_ms=mid(samples,"age_ms"), decision_ms=mid(probes,"decision_ms"),
             publication_to_read_ms=mid(samples,"lag_ms") if "lag_ms" in samples[0] else None,
             rss_high_water_mib=[samples[i]["rss_peak"] for i in (0,-1)],
             noisy=sum(p["noise"] for p in probes),
             noisy_published=sum(p["noise"] and p["accepted"]>0 for p in probes),
             recall_trials=len(probes)//2)
    for kind in ("last","rolling"):
        s[kind] = sum(a["accepted"]>0 and b["accepted"]>0 and b["current"]=="gone"
                      and b[kind]==a["view"] for a,b in zip(probes[::2],probes[1::2]))
    return s


def summary(root):
    runs = {"ordinary":("dev","ABC"),"focused":("dev","CD"),"refined":("dev","CDE"),
            "heldout":("test","ABCDE"),"ordering":("transfer","ABCDEF")}
    transfer = json.loads((root/"chrome-transfer.json").read_text())
    require(transfer["verified"] and transfer["save_starts"]==1 and transfer["stale_rejected"],"rename")
    return dict(vision={k:visual(root,k) for k in ("dev","test")},
        tasks={k:tasks(root,k,*v) for k,v in runs.items() if (root/(k+".jsonl")).exists()},
        stream={k:stream(root/(k+".json")) for k in ("stream-before","stream-after")},
        rename=transfer)


if __name__=="__main__":
    base=Path(sys.argv[1])
    report=summary(base)
    require({"heldout","ordering","refined"}<=report["tasks"].keys(),"missing final run")
    print(json.dumps(report,indent=2,ensure_ascii=False))
