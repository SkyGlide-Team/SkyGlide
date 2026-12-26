"""Contract design ONLY. C agreed operation names; new evidence fields are D proposals.
No runtime calls, approval authority, or native observations are produced here.
"""
from copy import deepcopy

CREATE = "files.create_folder"
FIND = "files.find_file"
PARTIAL = "partial_creation"
CREATED = "explorer_folder_created"  # proposed predicate; not yet provided by A
NEW_CONTROLS = {"files_new_menu":"button", "files_new_folder":"menuitem", "files_folder_name":"textbox"}
OPS = [
    ("open_new_menu","click","files_new_menu",None,None,"menu_visible"),
    ("choose_new_folder","click","files_new_folder",None,None,CREATED),
    ("fill_folder_name","type_text","files_folder_name","folder_name",None,"name_entered"),
    ("confirm_folder_name","press_key","files_folder_name",None,"Enter","folder_exact_name"),
]
STEPS = [dict(zip(("op","action_type","control_id","parameter","key","expected_effect"),row)) for row in OPS]
KINDS = ("Skill","Action","TaskState")
SLOTS = {"type":"string","pattern":"^slot_[0-9a-f]{3,32}$","maxLength":37}

def exact(*names):
    return {"type":"object","properties":{n:deepcopy(SLOTS) for n in names},
            "required":list(names),"additionalProperties":False}

def condition(**fields):
    return {"properties":{k:{"const":v} for k,v in fields.items()}, "required":list(fields)}

def then(if_,props,required=()):
    out={"if":if_, "then":{"properties":props}}
    if required:out["then"]["required"]=list(required)
    return out

def const(**kwargs):
    return {k:{"const":v} for k,v in kwargs.items()}

def remove_skill_rule(rules,skill):
    return [r for r in rules if r.get("if",{}).get("properties",{}).get("skill_id",{}).get("const")!=skill]

def evidence_stage(*stages):
    return {"allOf":[{"$ref":"#/definitions/ExplorerEvidence"},{"properties":{"stage":{"enum":list(stages)}}}]}

def extend_review(s):
    defs=s["definitions"]
    s["x-draft-status"]["status"]="contract_shape_review_only; blocked_pending_A_and_C_runtime"
    s["x-draft-status"]["blocked_message_types"]=list(KINDS)+["Explorer Observation","partial ActionResult"]
    s["x-draft-status"]["blocked_skills"]=[CREATE,FIND]
    s["x-explorer-uia-review"]["activation"]="execution blocked; approved operation vocabulary added to review shape; new evidence vocabulary requires C/A review"
    s["x-explorer-contract-review"]={
        "approval":"C agreed operations and first mutation; proposed wire evidence and state vocabulary pending joint review",
        "execution_enabled":False,"scope_aliases":["folder_lab","search_lab"],
        "scope_aliases_authorize_access":False,
        "rename_policy":"conservative approval on fill and confirm until A proves the exact rename commit boundary",
        "new_wire_names":"proposed: explorer_folder_created, ExplorerEvidence, explorer_evidence, partial_creation",
        "search_policy":"type_filename may finish only on fresh verified document_found evidence; submit_search optional, approved if needed",
        "trusted_evidence":"A/C must attest scope, identity, observed name, parent and independent match count; schema shape is not attestation",
        "stop_policy":"If create occurred, never report plain cancellation without reconciliation; report partial_creation with evidence, or verified final artifact. Never automatically delete or create again.",
    }
    for kind in ("Step","Action"):
        defs[kind]["properties"]["op"]["enum"] += [x[0] for x in OPS]
    for kind in ("Step","Element"):
        defs[kind]["properties"]["control_id"]["enum"] += list(NEW_CONTROLS)
    s["x-control-roles"].update(NEW_CONTROLS)
    for kind in ("Step","Action"):
        defs[kind]["properties"]["expected_effect"]["enum"].append(CREATED)
    defs["Fact"]["properties"]["predicate"]["enum"].append(CREATED)
    defs["Fact"]["allOf"]=[then(condition(predicate=CREATED),{"arguments":exact()})]
    # Preserve existing browser plans. Search retains its three-step declaration,
    # but the final step becomes optional after independently verified results.
    plan={"preconditions":["app_is_open"],"steps":deepcopy(STEPS),"expected_effects":["folder_exact_name"]}
    s["x-operation-plans"][CREATE]=plan
    s["x-operation-plans"][FIND]["optional_step_indices"]=[2]
    s["x-operation-plans"][FIND]["completion_evidence_after_steps"]=[2,3]
    defs["ExplorerEvidence"]={
        "type":"object","additionalProperties":False,
        "required":["stage","scope_ref","artifact_ref","observed_name_ref","observed_parent_ref","observation_id","independent_match_count"],
        "properties":{
            "stage":{"enum":["created_pending_name","folder_final","search_verified"]},
            "scope_ref":{"type":"string","pattern":"^scope_[0-9a-f]{3,32}$"},
            "artifact_ref":{"type":"string","pattern":"^artifact_[0-9a-f]{3,32}$"},
            "observed_name_ref":deepcopy(SLOTS),
            "observed_parent_ref":{"type":"string","pattern":"^dir_[0-9a-f]{3,32}$"},
            "observation_id":deepcopy(defs["Observation"]["properties"]["observation_id"]),
            "independent_match_count":{"const":1}
        }
    }
    for kind in ("Observation","TaskState","ActionResult"):
        defs[kind]["properties"]["explorer_evidence"]={"$ref":"#/definitions/ExplorerEvidence"}
    # Prior gate is deliberately removed only from this offline review shape.
    for kind in KINDS:
        defs[kind]["allOf"]=[r for r in defs[kind]["allOf"] if "not" not in r]
    skill=defs["Skill"]
    skill["allOf"]=remove_skill_rule(skill["allOf"],CREATE)
    skill["allOf"].append(then(condition(skill_id=CREATE),const(application="files",parameters=[{"name":"folder_name","type":"string","required":True}],preconditions=plan["preconditions"],steps=STEPS,expected_effects=plan["expected_effects"])))
    action=defs["Action"]
    action["allOf"].append(then(condition(skill_id=CREATE),{"step_index":{"minimum":0,"maximum":3}}))
    for i,step in enumerate(STEPS):
        props=const(op=step["op"],action_type=step["action_type"],key=step["key"],
                    expected_effect=step["expected_effect"],requires_approval=i!=0)
        props["parameters"]=exact(step["parameter"]) if step["parameter"] else exact()
        action["allOf"].append(then(condition(skill_id=CREATE,step_index=i),props))
    task=defs["TaskState"]
    task["properties"]["status"]["enum"].append(PARTIAL)
    task["allOf"]=remove_skill_rule(remove_skill_rule(task["allOf"],CREATE),FIND)
    task["allOf"].append(then(condition(skill_id=CREATE),dict(const(active_app="files",total_steps=4,success_conditions=["folder_exact_name"]),parameters=exact("folder_name"),completed_steps={"minimum":0,"maximum":4})))
    task["allOf"].append(then(condition(skill_id=FIND),dict(const(active_app="files",success_conditions=["document_found"]),parameters=exact("filename"),total_steps={"enum":[2,3]},completed_steps={"minimum":0,"maximum":3})))
    for n in (2,3):
        task["allOf"].append(then(condition(skill_id=FIND,total_steps=n),{"completed_steps":{"maximum":n}}))
        task["allOf"].append(then(condition(skill_id=FIND,total_steps=n,status="completed"),dict(const(completed_steps=n),explorer_evidence=evidence_stage("search_verified")),["explorer_evidence"]))
    task["allOf"].append(then(condition(skill_id=CREATE,status="completed"),dict(const(completed_steps=4),explorer_evidence=evidence_stage("folder_final")),["explorer_evidence"]))
    task["allOf"].append(then(condition(status=PARTIAL),dict(const(skill_id=CREATE,active_app="files",pending_approval=None),completed_steps={"maximum":3},explorer_evidence=evidence_stage("created_pending_name")),["explorer_evidence"]))
    # No evidence field on unrelated tasks; partial artifact cannot be represented
    # by attaching evidence to a plain cancelled task.
    allowed_task={"anyOf":[condition(status=PARTIAL),condition(skill_id=CREATE,status="completed"),condition(skill_id=FIND,status="completed")]}
    task["allOf"].append({"if":{"required":["explorer_evidence"]},"then":allowed_task})
    obs=defs["Observation"]
    obs["allOf"]=[then({"required":["explorer_evidence"]},const(active_app="files"))]
    for predicate,stage in [(CREATED,"created_pending_name"),("folder_exact_name","folder_final"),("document_found","search_verified")]:
        obs["allOf"].append(then({"allOf":[condition(active_app="files"),{"properties":{"facts":{"contains":condition(predicate=predicate)}}}]},
                                 {"explorer_evidence":evidence_stage(stage)},["explorer_evidence"]))
    obs["allOf"].append({"if":{"not":condition(active_app="files")},"then":{"properties":{
        "elements":{"items":{"not":{"properties":{"control_id":{"enum":list(NEW_CONTROLS)}},"required":["control_id"]}}},
        "facts":{"items":{"not":condition(predicate=CREATED)}}
    }}})
    # Evidence is not an action target; actual row/ancestry stays with A.
    result=defs["ActionResult"]
    result["properties"]["status"]["enum"].append(PARTIAL)
    result["allOf"].append(then(condition(status=PARTIAL),{
        "error_code":{"enum":["cancelled","unverified"]},
        "observation_after":deepcopy(defs["Observation"]["properties"]["observation_id"]),
        "explorer_evidence":evidence_stage("created_pending_name")},["explorer_evidence"]))
    result["allOf"].append({"if":{"required":["explorer_evidence"]},"then":condition(status=PARTIAL)})
    s["title"]="SkyGlide v0.4 DRAFT — offline review shape, never deploy"
    return s

def gate_review(review):
    s=deepcopy(review)
    # Reject both pending file skills at the schema level in the deliverable draft.
    # The ungated review shape is in-memory only, for isolated offline validation.
    s["allOf"]=[
        {"not":{"properties":{"message_type":{"enum":list(KINDS)},"skill_id":{"enum":[CREATE,FIND]}},"required":["message_type","skill_id"]}},
        {"not":condition(message_type="Observation",active_app="files")},
        {"not":condition(message_type="ActionResult",status=PARTIAL)}
    ]
    s["title"]="SkyGlide v0.4 DRAFT — pending file execution hard-blocked"
    return s
