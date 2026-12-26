"""Authored software-only exercise. Never loads or approves a B candidate."""
from hashlib import sha256
from intelligence import Condition, Effect
from intelligence.dynamic_skill_adapter import (CapabilityProfile, ReviewedMeaning, StepMeaning,
    canonical_digest, matching_skills)
from intelligence.dynamic_wire import DynamicWireProfile
from intelligence.wire_v03 import fingerprint
from run_event_host_acceptance import main


def profile(brain, contract, wire, a):
    cap = CapabilityProfile.model_validate_json((a / "docs/chrome_bookmarks_capabilities.json").read_bytes())
    actions = [("click", "button", "Organize"), ("click", "menuitem", "Add new folder"),
               ("fill", "textbox", "Name"), ("click", "button", "Save")]
    steps = [dict(action=action, target=dict(role=role, name=name), key=None, frame=i,
                  parameter="folder_name" if action == "fill" else None)
             for i, (action, role, name) in enumerate(actions)]
    source = dict(schema_version="research-04.1", status="candidate", execution_allowed=False,
        candidate=dict(objective="Create a named folder", description="Synthetic controlled folder example",
            parameters={"folder_name":"string"}, steps=steps, uncertainties=[],
            preconditions=[dict(target=steps[0]["target"], state="visible")],
            expected_effects=["One exact folder under the selected bar"],
            verification=[dict(target=dict(role="treeitem", name="Folder"), state="visible")]))
    def condition(key, value=True):
        return Condition(fact=key, value=value)
    name = "$slot.folder_name"
    initial = (condition("bookmarks_bar_selected"),)
    dialog = condition("folder_dialog_visible")
    stages = ((initial, "menu_visible", True, ()),
              ((condition("menu_visible"),), "folder_dialog_visible", True, ("menu_visible",)),
              ((dialog,), "name_entered", name, ()),
              ((dialog, condition("name_entered", name)), "folder_exact_name", name,
               ("folder_dialog_visible", "name_entered")))
    meaning = ReviewedMeaning(candidate_digest=canonical_digest(source), skill_id="bookmarks.create_folder",
        version=1, aliases=("أنشئ مجلد إشارات",), initial=initial, goal=(condition("folder_exact_name", name),),
        steps=tuple(StepMeaning(step_index=i, preconditions=pre, expected_effects=(Effect(fact=k, value=v),),
            invalidates=removed, evidence_frames=(i,)) for i,(pre,k,v,removed) in enumerate(stages)),
        review_evidence_refs=("authored_fixture",))
    hashes = tuple(sha256(f"synthetic-{i}".encode()).hexdigest() for i in range(4))
    candidate = brain.compile_and_register_skill(source, frame_hashes=hashes, meaning=meaning,
        capabilities=cap, storage_authority=lambda *_: True)
    registry = brain.dynamic_skills
    mapping = candidate.digest, fingerprint(wire), cap.digest()
    def link(record, authority):
        return DynamicWireProfile(contract, wire, registry=registry, record=record,
                                  capabilities=cap, pair_authority=authority)
    def authorized(*digests):
        return digests == mapping
    try:
        link(candidate, authorized)
    except ValueError:
        pass
    else:
        raise AssertionError("candidate reached wire")
    reviewed = registry.decide(scope_id=cap.scope_id, application=cap.application, skill_id=meaning.skill_id,
        version=1, digest=candidate.digest, reviewer="synthetic_test", decision="reviewed",
        evidence_refs=("test_only",), review_authority=lambda *_: True, capability_authority=cap.supports)
    try:
        link(reviewed, lambda *_: False)
    except PermissionError:
        pass
    else:
        raise AssertionError("missing cross-review")
    records = registry.available(scope_id=cap.scope_id, application=cap.application, capability_authority=cap.supports)
    selected, = matching_skills("أنشئ مجلد إشارات", records)
    permitted = [True]
    def temporary(*digests):
        return permitted[0] and authorized(*digests)
    prior = link(selected, temporary)
    permitted[0] = False
    def forbidden():
        raise AssertionError("revoked pairing reached runtime")
    if prior.start_if_current(forbidden):
        raise AssertionError("revoked pairing remained active")
    return link(selected, authorized)


if __name__ == "__main__":
    raise SystemExit(main(software_profile=profile))
