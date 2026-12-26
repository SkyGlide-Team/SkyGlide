"""Generate the gated v0.4 draft from the reviewed v0.3 contract (offline only)."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

BASE_SHA256 = "d0a8bebaa011394b46723b0aa2c1ef10feb678ea9afed8bc5416eb68077ce915"
FILE_SKILL = "files.create_folder"
BLOCKED_KINDS = ("Skill", "Action", "TaskState")

def build_observations(base):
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
    # These are observations and coordination constraints, NOT active wire
    # operations, selectors, or capabilities. Retain the existing hard gate.
    s["x-explorer-uia-review"] = {
        "status": "observed_on_one_windows_build; pending_actual_A_backend_and_C_review",
        "source_archive_sha256": "84424309ff0559e8988954eb9d4cc57a79b4378e7d6bcaf8888698a9781bcec5",
        "source_file": "explorer_uia_observed.json",
        "environment": {"windows_build": "26300.10251", "explorer_file_version": "10.0.26100.1713",
                        "ui_language": "Arabic", "window_class": "CabinetWClass"},
        "capability_manifest": False,
        "proposed_control_ids": {
            "files_new_menu": {"role": "button", "automation_id": None, "class": "AppBarButton",
                               "parent_automation_id": "FileExplorerCommandBar"},
            "files_new_folder": {"role": "menuitem", "automation_id": None, "class": "MenuFlyoutItem",
                                 "parent_class": "MenuFlyout"},
            "files_folder_name": {"role": "textbox", "automation_id": None, "class": "UIRenameTextElement",
                                  "parent_class": "UIItemsView", "focused_rename_editor_required": True},
            "search_input": {"role": "textbox", "automation_id": "TextBox",
                             "parent_automation_id": "FileExplorerSearchBox",
                             "excluded_parent_automation_id": "PART_AutoSuggestBox"}
        },
        "proposed_create_sequence": ["open_new_menu", "choose_new_folder", "fill_folder_name", "confirm_folder_name"],
        "approval_boundary": {
            "first_mutation": "choose_new_folder",
            "require_current_action_and_intent_approval_before_first_mutation": True,
            "rename_is_separate_mutation": True,
            "next_mutation_requires_current_authorization": True,
            "actual_rename_dispatch_boundary_pending_A": True,
            "stop_or_revision_after_create": "reconcile actual artifact and rename state before any next mutation",
            "no_automatic_second_create_or_delete": True
        },
        "search_observation": {
            "setvalue_triggered_results_without_enter": True,
            "verify_query_scope_and_result_state_before_enter": True,
            "existing_v03_sequence_unchanged": True,
            "conditional_submit_semantics_pending_C_and_A": True,
            "row_automation_id_position_dependent": True,
            "visible_name_may_omit_extension": True,
            "row_properties_observed": ["System.ItemNameDisplay", "System.ItemFolderPathDisplay"],
            "require_exact_filename_and_resolved_parent_inside_authorized_root": True
        },
        "not_yet_tested": ["Explorer RuntimePort end-to-end", "v0.4 execution", "locale portability",
                           "duplicate names and ambiguity", "changed intent and STOP before or after Explorer mutation"],
        "activation": "blocked; no changes to Step, Element, Fact, x-operation-plans or x-control-roles"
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

def build_review(base):
    from explorer_contract_review import extend_review
    return extend_review(build_observations(base))

def build(base):
    from explorer_contract_review import gate_review
    return gate_review(build_review(base))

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
