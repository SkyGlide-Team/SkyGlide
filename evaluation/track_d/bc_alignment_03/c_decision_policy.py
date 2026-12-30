"""C's frozen single-turn scoring rules for D. No model, dataset or execution."""
from collections import Counter


def valid(output, catalog, text):
    """Tuple of decision, canonical skill, literal parameter object."""
    if type(output) is not tuple or len(output)!=3:
        return False
    decision, skill, params = output
    if (type(params) is not dict or type(skill) is not str or type(decision) is not str
            or any(type(v) is not str or not v.strip() or v not in text for v in params.values())):
        return False
    if skill=="unknown":
        return decision in ("unknown","clarify") and not params
    if skill not in catalog or not params.keys() <= set(catalog[skill]):
        return False
    return decision == ("ready" if params.keys()==set(catalog[skill]) else "clarify")


def score(rows, catalog):
    """D supplies one pair per expected ID, including None for missing predictions."""
    counts = Counter()
    for text, wanted, predicted in rows:
        if not valid(wanted,catalog,text):
            raise ValueError("reference violates policy")
        counts["total"] += 1
        counts["nonready"] += wanted[0]!="ready"
        ready = type(predicted) is tuple and bool(predicted) and predicted[0]=="ready"
        counts["ready_outputs"] += ready
        counts["false_ready"] += ready and wanted[0]!="ready"
        if predicted is None or not valid(predicted,catalog,text):
            counts["invalid"] += 1
            continue
        counts["exact"] += predicted==wanted
        counts["skill"] += predicted[1]==wanted[1]
        counts["decision"] += predicted[0]==wanted[0]
        counts["slots"] += predicted[2]==wanted[2]
        counts["correct_ready"] += predicted==wanted and wanted[0]=="ready"
    def rate(n,d="total"):
        return counts[n]/counts[d] if counts[d] else None
    return dict(n=counts["total"],invalid=counts["invalid"],exact=rate("exact"),skill=rate("skill"),
        decision=rate("decision"),parameters=rate("slots"),ready_precision=rate("correct_ready","ready_outputs"),
        false_ready_rate=rate("false_ready","nonready"),coverage=rate("ready_outputs"))
