"""Validate Team Request 01 once B/C have agreed a real catalog and labels.

Does not generate commands or guess Skill IDs. Agreement JSON is an input,
not a wire contract. A structural pass does not certify semantic correctness
or independence from corpora that were not supplied.
"""
import argparse
from collections import Counter
import csv
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import unicodedata

COLUMNS = ["query", "language", "expected_skill", "intent_type"]
LANG_COUNTS = {"saudi": 40, "msa": 20, "english": 20, "mixed": 20}


def normalized(text):
    # Audit only: never rewrite the literal or expected_skill in the deliverable.
    text = unicodedata.normalize("NFKC", text).casefold()
    text = "".join(c for c in text if unicodedata.category(c) not in {"Mn", "Cf"} and c != "ـ")
    return " ".join("".join(" " if unicodedata.category(c).startswith("P") else c
                            for c in text).split())


def queries(obj):
    if isinstance(obj, list):
        for item in obj:
            yield from queries(item)
    elif isinstance(obj, dict):
        for key, value in obj.items():
            if key in {"query", "instruction"} and isinstance(value, str) and value.strip():
                yield value
            elif isinstance(value, (dict, list)):
                yield from queries(value)


def load_prior(path):
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        return list(queries(rows))
    if path.suffix.lower() == ".json":
        return list(queries(json.loads(path.read_text(encoding="utf-8-sig"))))
    if path.suffix.lower() == ".jsonl":
        return list(queries([json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]))
    raise ValueError(f"Unsupported prior corpus format: {path.name}")


def checked_config(config):
    required = {"catalog_skill_ids", "evaluation_skill_ids", "unknown_expected_skill",
                "language_labels", "known_intent_types", "unknown_intent_types",
                "catalog_revision", "agreement_reference"}
    if not isinstance(config, dict) or set(config) != required:
        raise ValueError("Agreement must contain exactly: " + ", ".join(sorted(required)))
    def strings(values):
        return (isinstance(values, list) and bool(values) and
                all(isinstance(x, str) and x.strip() and x == x.strip() for x in values)
                and len(set(values)) == len(values))
    for key in ("catalog_skill_ids", "evaluation_skill_ids", "known_intent_types", "unknown_intent_types"):
        if not strings(config[key]):
            raise ValueError("Invalid agreed list: " + key)
    ids, catalog = config["evaluation_skill_ids"], config["catalog_skill_ids"]
    if len(ids) != 5 or not set(ids) <= set(catalog):
        raise ValueError("Five distinct evaluated IDs must exist in the agreed full catalog")
    unknown = config["unknown_expected_skill"]
    if not isinstance(unknown, str) or unknown in catalog or unknown != unknown.strip():
        raise ValueError("Unknown label must be the agreed string outside the catalog")
    labels = config["language_labels"]
    if not isinstance(labels, dict) or set(labels) != set(LANG_COUNTS) or not strings(list(labels.values())):
        raise ValueError("Map the four language categories to distinct agreed values")
    for key in ("catalog_revision", "agreement_reference"):
        if not isinstance(config[key], str) or not config[key].strip():
            raise ValueError("Missing team source: " + key)
    return config


def audit(csv_path, agreement_path, prior_paths):
    config = checked_config(json.loads(agreement_path.read_text(encoding="utf-8-sig")))
    if not prior_paths:
        raise ValueError("Prior development/evaluation sources required")
    if csv_path.resolve() in {p.resolve() for p in prior_paths}:
        raise ValueError("Candidate cannot also be a prior corpus")
    prior = {}
    sources = []
    for path in prior_paths:
        texts = load_prior(path)
        if not texts:
            raise ValueError(f"No query/instruction found: {path.name}")
        sources.append({"file": path.name, "queries": len(texts),
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        for i, value in enumerate(texts, 1):
            key = normalized(value)
            if key:
                prior.setdefault(key, f"{path.name}:{i}")
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ValueError("CSV header must be exactly: " + ",".join(COLUMNS))
        rows = list(reader)
    issues, near = [], []
    skills, languages, seen = Counter(), Counter(), {}
    ids = set(config["evaluation_skill_ids"])
    unknown = config["unknown_expected_skill"]
    labels = config["language_labels"]
    if len(rows) != 100:
        issues.append(f"Expected 100 rows; found {len(rows)}")
    for index, row in enumerate(rows, 2):
        if set(row) != set(COLUMNS) or any(value is None for value in row.values()):
            issues.append(f"Row {index}: malformed CSV row")
            continue
        query, language, skill, kind = (row[key] for key in COLUMNS)
        key = normalized(query)
        if not key:
            issues.append(f"Row {index}: empty query")
        elif key in seen:
            issues.append(f"Row {index}: normalized duplicate of row {seen[key]}")
        elif key in prior:
            issues.append(f"Row {index}: normalized overlap with {prior[key]}")
        else:
            for other, reference in prior.items():
                if SequenceMatcher(None, key, other, autojunk=False).ratio() >= .88:
                    near.append({"row": index, "compare": reference, "scope": "prior"})
            for other, reference in seen.items():
                if SequenceMatcher(None, key, other, autojunk=False).ratio() >= .88:
                    near.append({"row": index, "compare": reference, "scope": "candidate"})
        if key:
            seen.setdefault(key, index)
        if language not in labels.values():
            issues.append(f"Row {index}: language not in agreement")
        languages[language] += 1
        skills[skill] += 1
        if skill not in ids and skill != unknown:
            issues.append(f"Row {index}: unexpected expected_skill")
        elif kind not in config["unknown_intent_types" if skill == unknown else "known_intent_types"]:
            issues.append(f"Row {index}: intent_type not agreed for skill category")
    expected_skills = {skill: 16 for skill in config["evaluation_skill_ids"]}
    expected_skills[unknown] = 20
    expected_languages = {labels[k]: n for k, n in LANG_COUNTS.items()}
    if dict(skills) != expected_skills:
        issues.append("Skill counts must match five groups of 16 plus 20 unknown")
    if dict(languages) != expected_languages:
        issues.append("Language counts do not match the agreed 40/20/20/20 distribution")
    return {"status": "failed" if issues else "human_review_required" if near else "structural_checks_passed",
            "rows": len(rows), "skill_counts": dict(skills), "language_counts": dict(languages),
            "catalog_revision": config["catalog_revision"], "agreement_reference": config["agreement_reference"],
            "candidate_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
            "agreement_sha256": hashlib.sha256(agreement_path.read_bytes()).hexdigest(),
            "prior_sources": sources, "issues": issues, "near_duplicate_review": near,
            "limitations": "Review intent semantics, dialect, near overlaps and corpus completeness manually; passing is not proof of independence from unavailable data."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--agreement", required=True, type=Path)
    parser.add_argument("--prior", required=True, type=Path, nargs="+")
    args = parser.parse_args()
    try:
        result = audit(args.candidate, args.agreement, args.prior)
    except (ValueError, OSError, csv.Error) as exc:
        parser.exit(2, f"Validation blocked: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
