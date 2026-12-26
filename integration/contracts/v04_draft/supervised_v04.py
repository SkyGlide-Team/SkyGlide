"""Opt-in, single-task Explorer v0.4 contract for supervised acceptance ONLY.

No desktop access, slot resolution, permission grant, or C session implementation.
The trusted local host must bind the scope and use A's real approval channel.
The ordinary v0.4 draft and the v0.3 route remain unchanged.
"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import jsonschema

from build_draft import build_review, load_base
from explorer_contract_review import CREATE, FIND, CREATED, PARTIAL, condition, const, exact, then
from validator_v04_draft import DraftValidator

A_COMMIT = "423e6b9"
C_COMMIT = "2df9cb5"
A_SHA256 = {
    "skyglide/explorer_runtime_port.py": "c7029ce0ff8f68e64558a8b4191fe20a8deb8f01cc5c51c34279248e1a7098a4",
    "skyglide/explorer.py": "a1b71f3adf8077066cb096bb0f5df309f5424c03c9dc0b5814b3168ad176f23f",
    "skyglide/windows_explorer.py": "4329fdc3f1618954bbdd0f0589441412c8e7e021edab4e0158aa313b4eda5cae",
    "docs/explorer_capabilities.json": "8a3d77e88c60d7f7356b9275dfca18966ef0b88567d4563e38610c8f4eb4ca10",
    "skyglide/skyglide_contracts.py": "dc5b63f16c9e893a776e98f8f0a91e9026461a23012fbc9c8abc0e87fca7fd54",
    "skyglide/SkyGlide_Contracts_v0.3.json": "bb49c569bfea3e759d9a0b66c430258998a5f2d9016441a24d05ab6a72d57570",
}
SCHEMA_NAME = "SkyGlide_Contracts_v0.4_SUPERVISED.json"
SKILLS = (CREATE, FIND)
FACT_ARGS = {"menu_visible": (), CREATED: (), "name_entered": ("folder_name",),
             "folder_exact_name": ("folder_name",), "element_is_focused": (),
             "query_entered": ("filename",), "document_found": ("filename",)}
PROOF = {"created_pending_name": CREATED, "folder_final": "folder_exact_name",
         "search_verified": "document_found"}
FILE_FACTS = {CREATE: {"menu_visible", CREATED, "name_entered", "folder_exact_name"},
              FIND: {"element_is_focused", "query_entered", "document_found"}}
FILE_CONTROLS = {CREATE: {"files_new_menu", "files_new_folder", "files_folder_name", "search_input"},
                 FIND: {"files_new_menu", "search_input"}}

def require(ok, code):
    if not ok:
        raise ValueError(code)

def verify_a(root):
    root = Path(root)
    for path, expected in A_SHA256.items():
        raw = (root / path).read_bytes().replace(b"\r\n", b"\n")
        require(hashlib.sha256(raw).hexdigest() == expected, "unexpected_A_source:" + path)
    return json.loads((root / "docs/explorer_capabilities.json").read_text(encoding="utf-8"))

def build_supervised(base, capabilities):
    s = build_review(base)
    plans = s["x-operation-plans"]
    for skill in SKILLS:
        ops = capabilities["skills"][skill]["operations"]
        require(len(ops) == len(plans[skill]["steps"]), "A_step_count")
        for i, (op, step) in enumerate(zip(ops, plans[skill]["steps"])):
            require((op["op"], op["target"], op["role"], op.get("wire_expected_effect", op["expected_effect"]))
                    == (step["op"], step["control_id"], s["x-control-roles"][step["control_id"]], step["expected_effect"]), "A_operation_mismatch")
            required = op.get("wire_requires_approval", op["requires_approval"])
            s["definitions"]["Action"]["allOf"].append(then(condition(skill_id=skill, step_index=i),
                                                                const(requires_approval=required)))
    for fact, names in FACT_ARGS.items():
        s["definitions"]["Fact"]["allOf"].append(then(condition(predicate=fact), {"arguments": exact(*names)}))
    # Separate narrow schema, not a replacement for the existing v0.3 contract.
    s["allOf"] = [{"anyOf": [
        {"properties":{"message_type":{"enum":["Skill","IntentUpdate","Action","TaskState"]},
                       "skill_id":{"enum":list(SKILLS)}}, "required":["message_type","skill_id"]},
        condition(message_type="Observation", active_app="files"),
        condition(message_type="ApprovalDecision"), condition(message_type="ActionResult")
    ]}]
    s["title"] = "SkyGlide v0.4 — supervised Explorer acceptance, explicit host opt-in"
    s["description"] = "Single-task test contract. Not production authorization. A/C/D native acceptance is pending."
    s["x-draft-status"] = {"status":"supervised_acceptance_only", "production_enabled":False,
                           "A_commit":A_COMMIT,"C_reference_commit":C_COMMIT}
    s["x-explorer-uia-review"]["activation"] = "A RuntimePort inspected; supervised scope only"
    s["x-explorer-contract-review"]["execution_enabled"] = False
    s["x-explorer-contract-review"]["supervised_opt_in"] = True
    s["x-explorer-contract-review"]["rename_policy"] = "wire approval on choose, fill, confirm; optional submit also approved"
    s["x-explorer-contract-review"]["new_wire_names"] = "aligned with pinned A RuntimePort, C acceptance pending"
    s["examples"] = []  # old browser examples remain in v0.3 and the gated draft
    jsonschema.Draft7Validator.check_schema(s)
    return s

class SupervisedContract:
    """Use only within one trusted, disposable Explorer host task.

    validate() is structural/semantic validation, NOT authorization. The port
    checks actual target, scope, revisions, TTL, dispatch and trusted approval.
    C must consume settlement and call verify_state before terminal UI claims.
    """
    def __init__(self, base_path, a_root, *, session_id, task_id, window_id, scope_ref, skill_id,
                 supervised_test=False, schema_path=None):
        require(supervised_test is True, "explicit_supervised_opt_in_required")
        require(skill_id in SKILLS, "unsupported_skill")
        for name, value in (("session",session_id),("task",task_id),("win",window_id),("scope",scope_ref)):
            require(isinstance(value,str) and re.fullmatch(name+r"_[0-9a-f]{3,32}",value), "invalid_scope_identity")
        caps = verify_a(a_root)
        self.draft = DraftValidator(base_path, a_root)
        expected = build_supervised(self.draft.base, caps)
        path = Path(schema_path or Path(__file__).with_name(SCHEMA_NAME))
        require(json.loads(path.read_text(encoding="utf-8")) == expected, "unreviewed_supervised_schema")
        self.checker = jsonschema.Draft7Validator(expected)
        self.schema = expected
        self.session_id,self.task_id,self.window_id,self.scope_ref,self.skill_id = session_id,task_id,window_id,scope_ref,skill_id

    def validate(self, msg):
        require(isinstance(msg,dict), "expected_object")
        try:
            encoded = json.dumps(msg,ensure_ascii=False,allow_nan=False).encode()
        except (ValueError,TypeError,RecursionError):
            raise ValueError("invalid_json_values") from None
        require(len(encoded)<=512*1024 and b"\\n" not in encoded and b"\\r" not in encoded,"unsafe_message")
        require(self.checker.is_valid(msg), "supervised_schema_mismatch")
        self.draft.review_shape_only(msg)
        now = self.draft.team.utc(msg["timestamp"])
        k = msg["message_type"]
        require(msg["session_id"]==self.session_id, "session_mismatch")
        for field,expected in (("task_id",self.task_id),("window_id",self.window_id),("skill_id",self.skill_id)):
            require(field not in msg or msg[field]==expected, "scope_identity_mismatch")
        e=msg.get("explorer_evidence")
        if e:
            require(e["scope_ref"]==self.scope_ref, "evidence_scope_mismatch")
            require((e["stage"]=="search_verified")== (self.skill_id==FIND), "evidence_skill_mismatch")
        if k=="Observation":
            require(msg["screenshot_ref"] is None, "screen_reference_blocked")
            by_pred={f["predicate"]:f["arguments"] for f in msg["facts"]}
            require(set(by_pred)<=FILE_FACTS[self.skill_id],"foreign_fact")
            proof=set(by_pred)&set(PROOF.values())
            require((not e and not proof) or (e and proof=={PROOF[e["stage"]]}), "missing_or_extra_proof")
            if e and e["stage"]!="created_pending_name":
                param="filename" if self.skill_id==FIND else "folder_name"
                require(by_pred[PROOF[e["stage"]]]=={param:e["observed_name_ref"]},"evidence_name_mismatch")
            ids=set()
            for element in msg["elements"]:
                cid=element["control_id"]
                require(cid in FILE_CONTROLS[self.skill_id], "foreign_control")
                require(element["element_id"] not in ids, "duplicate_element")
                ids.add(element["element_id"])
                require(self.schema["x-control-roles"][cid]==element["role"],"role_mismatch")
                x1,y1,x2,y2=element["bbox"]; size=msg["screen_size"]
                require(0<=x1<x2<=size["width"] and 0<=y1<y2<=size["height"],"invalid_bbox")
        elif k=="Action":
            require(0<(self.draft.team.utc(msg["expires_at"])-now).total_seconds()<=30,"invalid_action_ttl")
        elif k=="IntentUpdate":
            require((msg["update_type"]=="new")== (msg["base_intent_revision"]==0),"invalid_base")
            require(len(set(msg["parameters"].values()))==len(msg["parameters"]),"ambiguous_slots")
        elif k=="Skill":
            frames=msg["evidence"]["frame_indices"]
            require(len(frames)==len(msg["steps"]) and frames==sorted(frames),"invalid_frame_order")
        elif k=="ActionResult":
            require(msg["observation_before"]!=msg["observation_after"],"missing_fresh_observation")
            require(msg["status"]!=PARTIAL or self.skill_id==CREATE,"partial_not_create")
        elif k=="TaskState":
            require(msg["completed_steps"]<=msg["total_steps"],"step_count")
            if msg["status"] in ("completed",PARTIAL):
                require(msg["pending_approval"] is None,"terminal_pending_approval")
                if msg["status"]=="completed":
                    require(msg["parameters"]=={("filename" if self.skill_id==FIND else "folder_name"):e["observed_name_ref"]},"evidence_name_mismatch")
        return msg

    def verify_settlement(self, action, result, after, *, current_slot_ref):
        """Check a received real result against its paired observation and action.
        C owns revision/lease settlement; this does not certify native provenance.
        """
        for msg in (action,result,after): self.validate(msg)
        require([m["message_type"] for m in (action,result,after)]==["Action","ActionResult","Observation"], "wrong_settlement_kind")
        for key in ("task_id","action_id","intent_revision","plan_revision"):
            require(action[key]==result[key],"settlement_identity")
        require(action["observation_id"]==result["observation_before"],"settlement_identity")
        require(after["observation_id"]!=action["observation_id"],"missing_fresh_observation")
        require(self.draft.team.utc(action["timestamp"])<=self.draft.team.utc(after["timestamp"])<=self.draft.team.utc(result["timestamp"]),"settlement_time")
        if result["status"] in ("success",PARTIAL):
            require(result["observation_after"]==after["observation_id"],"settlement_observation")
        if result["status"]==PARTIAL:
            require(result["explorer_evidence"]==after.get("explorer_evidence"),"settlement_evidence")
        if result["status"]=="success":
            pred=action["expected_effect"]
            require({"predicate":pred,"arguments":{n:current_slot_ref for n in FACT_ARGS[pred]}} in after["facts"],"effect_not_verified")
        return True

    def verify_state(self,state,observation):
        self.validate(state); self.validate(observation)
        require(state["status"] in ("completed",PARTIAL),"not_verified_terminal_state")
        self.draft.review_state_evidence(state,observation,expected_scope_ref=self.scope_ref)
        return True

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",required=True,type=Path)
    p.add_argument("--a-root",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    s=build_supervised(load_base(a.base),verify_a(a.a_root))
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(s,f,indent=2,ensure_ascii=False); f.write("\n")
if __name__=="__main__":main()
