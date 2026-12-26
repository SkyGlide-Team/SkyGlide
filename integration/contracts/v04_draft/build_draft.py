"""Generate the gated v0.4 draft from the reviewed v0.3 contract (offline only)."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

BASE_SHA256 = "d0a8bebaa011394b46723b0aa2c1ef10feb678ea9afed8bc5416eb68077ce915"
FILE_SKILL = "files.create_folder"
BLOCKED_KINDS = ("Skill", "Action", "TaskState")

def build(base):
    s = copy.deepcopy(base)
    s["title"] = "SkyGlide contract v0.4-DRAFT (offline, pending Track A)"
    s["description"] = "Compatibility draft, not a production wire contract. File creation executable messages are deliberately rejected until A's actual capability and C's adapter are reviewed."
    s["x-draft-status"] = {
        "status": "blocked_pending_A_capability_and_C_adapter",
        "base_schema_sha256": BASE_SHA256,
        "blocked_skill": FILE_SKILL,
        "blocked_message_types": list(BLOCKED_KINDS),
        "confirmed": {"application": "files", "required_parameter": {"folder_name": "string"}, "wire_parameter": "slot_reference"},
        "activation_requires": ["A actual operations, controls, roles, preconditions, postconditions and fact arguments",
                                "A first filesystem mutation boundary and native evidence",
                                "C adapter and approval/STOP behavior; reviewed B skill and native cross-track tests"]
    }
    for d in s["definitions"].values():
        v = d.get("properties", {}).get("schema_version")
        if v == {"const": "0.3"}: v["const"] = "0.4"
    for msg in s["examples"]:
        if msg.get("schema_version") == "0.3": msg["schema_version"] = "0.4"
    condition = {"properties": {"skill_id": {"const": FILE_SKILL}}, "required": ["skill_id"]}
    for name in BLOCKED_KINDS:
        d = s["definitions"][name]
        d["properties"]["skill_id"]["enum"].append(FILE_SKILL)
        if name == "Skill":
            props = {"application": {"const": "files"}, "parameters": {"const": [
                {"name":"folder_name","type":"string","required":True}]}}
            d["allOf"].append({"if": condition, "then": {"properties": props}})
        elif name == "TaskState":
            # Existing folder_name slot shape from the shared bookmark state; no invented steps.
            param = copy.deepcopy(s["definitions"]["TaskState"]["allOf"][1]["then"]["properties"]["parameters"])
            d["allOf"].append({"if": condition, "then": {"properties": {
                "active_app": {"const": "files"}, "parameters": param}}})
        # Hard block in the schema itself, not merely a convention in the validator.
        d["allOf"].append({"not": condition})
    return s

def load_base(path):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASE_SHA256:
        raise ValueError("v0.3 digest mismatch; review updated contract before building")
    return json.loads(raw)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(build(load_base(a.base)), f, indent=2, ensure_ascii=False)
        f.write("\n")
