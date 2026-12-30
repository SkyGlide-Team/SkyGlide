"""Score predictions against a private, committed holdout. Never invoke a model.
Only aggregate metrics and failing case IDs are emitted; no prompts/answers.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import unicodedata
import re

GOLD_FIELDS = [
    "case_id", "text", "language", "intent_type", "expected_skill",
    "expected_parameters_json", "expected_decision",
]
PRED_FIELDS = {"case_id", "status", "update_type", "skill_id", "parameters"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unique_json(text):
    def pairs(items):
        result = {}
        for key, val in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = val
        return result
    return json.loads(text, object_pairs_hook=pairs)


def string_dict(obj):
    return isinstance(obj, dict) and all(
        isinstance(k, str) and isinstance(v, str) for k, v in obj.items()
    )


def norm(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = "".join(c for c in text if unicodedata.category(c) not in {"Mn", "Cf"} and c != "ـ")
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def load_gold(path, manifest):
    if sha(path) != manifest["dataset_sha256"]:
        raise ValueError("Gold SHA256 differs from the committed dataset; do not score")
    expected = manifest["skill_counts"]
    specs = manifest["parameters"]
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != GOLD_FIELDS:
            raise ValueError("Unexpected gold CSV header")
        rows = list(reader)
    if len(rows) != manifest["rows"]:
        raise ValueError("Unexpected number of gold rows")
    seen, seen_texts, gold = set(), set(), {}
    for row in rows:
        if set(row) != set(GOLD_FIELDS) or any(v is None for v in row.values()):
            raise ValueError("Malformed gold row")
        cid, text, lang = row["case_id"], row["text"], row["language"]
        key = norm(text)
        if not cid or cid in seen or not key or key in seen_texts:
            raise ValueError("Missing or repeated ID/text")
        seen.add(cid); seen_texts.add(key)
        sid = row["expected_skill"] or None
        decision = row["expected_decision"]
        params = unique_json(row["expected_parameters_json"])
        if not string_dict(params):
            raise ValueError("Invalid gold parameters")
        if sid is not None and sid not in specs:
            raise ValueError("Unrecognized gold skill")
        if decision == "resolved":
            if sid is None or row["intent_type"] != "new" or set(params) != set(specs[sid]) or not all(v and v in text for v in params.values()):
                raise ValueError("Invalid resolved gold contract")
            target = {"status": "resolved", "update_type": "new", "skill_id": sid, "parameters": params}
        elif decision == "clarify":
            if params or row["intent_type"]:
                raise ValueError("Invalid clarification gold contract")
            target = {"status": "clarify", "update_type": None, "skill_id": None, "parameters": {}}
        else:
            raise ValueError("Unknown gold decision")
        gold[cid] = {"text": text, "language": lang, "annotated_skill": sid, "target": target}
    if dict(Counter(r["language"] for r in gold.values())) != manifest["language_counts"]:
        raise ValueError("Gold language counts differ")
    if dict(Counter(r["annotated_skill"] or "UNKNOWN" for r in gold.values())) != expected:
        raise ValueError("Gold skill counts differ")
    if dict(Counter(r["target"]["status"] for r in gold.values())) != manifest["decision_counts"]:
        raise ValueError("Gold decision counts differ")
    return gold


def read_predictions(path, gold):
    rows = {}
    for lineno, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        # Unidentifiable invalid JSON is an invalid submission, not a silently dropped row.
        try:
            obj = unique_json(line)
        except ValueError as exc:
            raise ValueError(f"Invalid JSONL at line {lineno}") from exc
        if not isinstance(obj, dict) or not isinstance(obj.get("case_id"), str):
            raise ValueError(f"Missing case_id at line {lineno}")
        cid = obj["case_id"]
        if cid not in gold or cid in rows:
            raise ValueError(f"Unknown or duplicate case_id at line {lineno}")
        # Keep identifiable malformed predictions as failures.
        if set(obj) != PRED_FIELDS:
            rows[cid] = None
            continue
        out = {k: v for k, v in obj.items() if k != "case_id"}
        valid = (
            out["status"] in ("resolved", "clarify")
            and (out["update_type"] is None or out["update_type"] in ("new", "modify", "cancel"))
            and (out["skill_id"] is None or isinstance(out["skill_id"], str))
            and string_dict(out["parameters"])
        )
        rows[cid] = out if valid else None
    return rows


def ratio(n, d):
    return {"correct": n, "total": d, "accuracy": round(n / d, 6) if d else None}


def score(gold, predictions):
    groups = {"all": list(gold)}
    for cid, r in gold.items():
        groups.setdefault("language/" + r["language"], []).append(cid)
        groups.setdefault("skill/" + (r["annotated_skill"] or "UNKNOWN"), []).append(cid)
    failures = {"missing": [], "invalid": [], "decision": [], "strict": []}

    def facts(cid):
        g = gold[cid]; t = g["target"]; p = predictions.get(cid)
        valid = p is not None
        resolved = t["status"] == "resolved"
        decision = valid and p["status"] == t["status"]
        strict = valid and p == t
        # Resolved skill and parameter scores have the same fixed denominator;
        # wrong decision counts as wrong. Parameters count only with the correct skill.
        skill_ok = resolved and decision and p["skill_id"] == t["skill_id"]
        param_ok = skill_ok and p["parameters"] == t["parameters"]
        return resolved, bool(decision), bool(strict), bool(skill_ok), bool(param_ok)

    for cid in gold:
        _, decision, strict, _, _ = facts(cid)
        if cid not in predictions: failures["missing"].append(cid)
        elif predictions[cid] is None: failures["invalid"].append(cid)
        if not decision: failures["decision"].append(cid)
        if not strict: failures["strict"].append(cid)

    def group(ids):
        f = [facts(cid) for cid in ids]
        rc = sum(x[0] for x in f)
        unknown = [cid for cid in ids if gold[cid]["annotated_skill"] is None]
        incomplete = [cid for cid in ids if gold[cid]["annotated_skill"] is not None and gold[cid]["target"]["status"] == "clarify"]
        return {
            "n": len(ids), "format_valid_rate": ratio(sum(predictions.get(cid) is not None for cid in ids), len(ids)),
            "decision_accuracy": ratio(sum(x[1] for x in f), len(ids)),
            "strict_semantic_accuracy": ratio(sum(x[2] for x in f), len(ids)),
            "skill_recognition_accuracy_resolved": ratio(sum(x[3] for x in f), rc),
            "parameter_grounding_exact_resolved": ratio(sum(x[4] for x in f), rc),
            "unknown_correct_abstention": ratio(sum(facts(cid)[2] for cid in unknown), len(unknown)),
            "known_incomplete_correct_clarification": ratio(sum(facts(cid)[2] for cid in incomplete), len(incomplete)),
        }
    return {"metrics": {key: group(ids) for key, ids in groups.items()},
            "submission_rows": len(predictions), "failures": failures,
            "scope": "text-only semantic evaluation; no GUI execution, no speech accuracy"}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gold", type=Path, required=True, help="Private CSV, outside the repository")
    ap.add_argument("--manifest", type=Path, default=Path(__file__).with_name("manifest.json"))
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--predictions", type=Path, help="Frozen JSONL predictions")
    group.add_argument("--blind-output", type=Path, help="Create blind inputs only after team's freeze")
    ap.add_argument("--report", type=Path)
    args = ap.parse_args()
    try:
        manifest = unique_json(args.manifest.read_text(encoding="utf-8"))
        gold = load_gold(args.gold, manifest)
        if args.blind_output:
            # Exclusive creation prevents accidental overwrite. No gold, skills, params or labels leave this branch.
            with args.blind_output.open("x", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["case_id", "text", "language"])
                writer.writeheader()
                for cid, row in gold.items():
                    writer.writerow({"case_id": cid, "text": row["text"], "language": row["language"]})
            print(f"Created {len(gold)} blind inputs, no gold columns")
            return 0
        predictions = read_predictions(args.predictions, gold)
        result = score(gold, predictions)
        result.update(dataset_sha256=sha(args.gold), predictions_sha256=sha(args.predictions))
        content = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.report:
            with args.report.open("x", encoding="utf-8") as f:
                f.write(content)
        print(json.dumps(result["metrics"]["all"], indent=2))
        return 0
    except (ValueError, KeyError, OSError, TypeError, csv.Error) as exc:
        ap.exit(2, f"Blocked: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
