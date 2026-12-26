"""NB20 isolated lab release. No promotion to the canonical catalog or native desktop."""
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from intelligence import Condition, Effect, EvidenceFact, WorldState
from intelligence.decision_router import DecisionRouter
from intelligence.dynamic_binding import bind_dynamic
from intelligence.dynamic_registry import DynamicSkillRegistry
from intelligence.dynamic_skill_adapter import (ActionCapability, CapabilityProfile, FactCapability,
    ReviewedMeaning, StepMeaning, canonical_digest, compile_research_candidate, matching_skills)

HERE = Path(__file__).resolve().parent
SKILL = "bookmarks.rename_folder"
SCOPE = "offline.nb20.disposable"
ALIAS = "تغيير اسم مجلد المفضلة"
CANDIDATE = "1d192572bac64a23c80b961af5edcfc5fc6d9ad4aca36e4a94f156d97da93c07"
RELEASE = "446be1dd30f676615f703c404413c1a2d3b10d7c3cf2ccd2459121c809c0f904"
OLD, NEW = "$slot.folder_name", "$slot.new_folder_name"
# Independent semantic mapping to the controls reviewed in A and Chrome.
# This is a vocabulary, not an executable sequence. Order comes from the
# candidate and the dependencies must yield a complete grounded plan.
MAPPING = {
    "Save": ("button","save","click", {"editor":OLD,"typed":NEW}, {"prior":OLD,"persisted":NEW}),
    "Rename": ("menuitem","rename","click", {"menu":OLD}, {"editor":OLD}),
    "Target folder three-dot menu": ("button","more","click", {"unique":OLD}, {"menu":OLD}),
    "Name field in Rename folder dialog": ("textbox","name","type_text", {"editor":OLD}, {"typed":NEW}),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def compile_nb20(path):
    pins=json.loads((HERE/"pins.json").read_bytes())["research"]
    raw=Path(path).read_bytes()
    require(digest(raw)==pins["SkyGlide_NB20_Learn_by_Watching.zip"],"changed NB20 source")
    from io import BytesIO
    with ZipFile(BytesIO(raw)) as z:
        hashes=json.loads(z.read("nb20_export_manifest.json"))["artifacts"]
        for key,value in hashes.items():
            require(digest(z.read(key))==value,"NB20 artifact mismatch")
        data=z.read("nb20_reviewed_candidate.json")
        require(digest(data)==CANDIDATE,"unreviewed extraction")
        item=json.loads(data)
        media=json.loads(z.read("nb20_frame_manifest.json"))
        audit=json.loads(z.read("nb20_evidence_audit.json"))
    evidence=item["evidence"]
    require(item["skill_id"]==SKILL and item["source"]=="human_demonstration"
            and item["ready_for_execution"] is False and evidence["semantic_evidence_review"]=="passed"
            and evidence["video_sha256"]==media["video_sha256"]
            and evidence["raw_prediction_sha256"]==hashes["nb20_raw_prediction.txt"]==audit["raw_sha256"]
            and audit["reference_integrity"], "unlinked source")
    frames=media["selected_frames"]
    index={f["frame_index"]:i for i,f in enumerate(frames)}
    require(len(index)==len(frames) and tuple(index)==tuple(sorted(index)) and
            set(evidence["final_state_frames"])<=index.keys(),"frame linkage")
    frame_hashes=tuple(f["sha256"] for f in frames)
    actions=tuple(ActionCapability(role=role,name=label,target=target,operation=op,
        effect_facts=tuple(after)) for label,(role,target,op,_,after) in MAPPING.items())
    facts=tuple(FactCapability(fact=f,kind="string",goal_verifier=f in {"prior","persisted"})
                for f in ("unique","menu","editor","typed","prior","persisted"))
    caps=CapabilityProfile(application="browser",scope_id=SCOPE,revision=1,actions=actions,facts=facts)
    steps, meanings=[],[]
    for i,row in enumerate(item["steps"]):
        label=row["semantic_target"]
        role,target,operation,before,after=MAPPING[label]
        indices=tuple(index[n] for n in row["evidence_frames"])
        require(row.get("requires_approval",False)==(target=="save"),"approval boundary")
        # NB20 uses the old name to ground a row, not as text to type.
        require(row.get("parameter")=={"more":"folder_name","name":"new_folder_name"}.get(target),
                "wrong parameter role")
        steps.append(dict(action=row["action"],target=dict(role=role,name=label),key=None,
                          parameter=row.get("parameter") if row["action"]=="fill" else None,frame=indices[0]))
        meanings.append(StepMeaning(step_index=i,evidence_frames=indices,
            preconditions=tuple(Condition(fact=k,value=v) for k,v in before.items()),
            expected_effects=tuple(Effect(fact=k,value=v) for k,v in after.items())))
    payload=dict(schema_version="research-04.1",execution_allowed=False,status="candidate",
        candidate=dict(objective=SKILL,description="NB20 reviewed semantic projection "+CANDIDATE,
            parameters=item["parameters"],steps=steps,uncertainties=[],
            preconditions=[dict(target=steps[0]["target"],state="visible")],
            verification=[dict(target=steps[-1]["target"],state="hidden")],
            expected_effects=item["expected_effects"]))
    refs=("nb20:"+CANDIDATE,"video:"+evidence["video_sha256"],"raw:"+audit["raw_sha256"])
    meaning=ReviewedMeaning(candidate_digest=canonical_digest(payload),skill_id=SKILL,version=item["version"],
        aliases=(ALIAS,SKILL),initial=(Condition(fact="unique",value=OLD),),
        goal=(Condition(fact="prior",value=OLD),Condition(fact="persisted",value=NEW)),
        steps=tuple(meanings),review_evidence_refs=refs)
    template=compile_research_candidate(payload,frame_hashes=frame_hashes,meaning=meaning,capabilities=caps)
    return template,caps,dict(candidate=CANDIDATE,video=evidence["video_sha256"],source=digest(raw),
        manifest=hashes["nb20_frame_manifest.json"],raw=audit["raw_sha256"],projection=meaning.candidate_digest,
        frame_ids=[r["evidence_frames"] for r in item["steps"]],source_status=item["review_status"],
        original_media_reverified=False,session_id=evidence["session_id"],template=template.digest())


def load_lab(archive, database, query, *, release):
    template,caps,info=compile_nb20(archive)
    require(not database.exists(),"lab requires fresh registry")
    registry=DynamicSkillRegistry(database)
    record=registry.register(template, storage_authority=lambda t,d: t==template and d==template.digest())
    scope=dict(scope_id=SCOPE,application="browser")
    require(not registry.available(**scope,capability_authority=caps.supports),"candidate leaked")
    require(release==RELEASE==record.digest,"no matching disposable lab review")
    refs=("candidate:"+CANDIDATE,"capability:"+caps.digest(),"offline-Chrome-only")
    reviewer="track-c.disposable-method-review"
    registry.decide(**scope,skill_id=SKILL,version=1,digest=release,reviewer=reviewer,
        decision="reviewed",evidence_refs=refs,capability_authority=caps.supports,
        review_authority=lambda t,d,r,decision,e: (t,d,r,decision,e)==(template,RELEASE,reviewer,"reviewed",refs))
    reopened=DynamicSkillRegistry(database)
    matches=matching_skills(query,reopened.available(**scope,capability_authority=caps.supports))
    require(len(matches)==1 and matches[0].digest==RELEASE,"ambiguous or unknown skill")
    return reopened,caps,matches[0],info


def bind(registry,caps,record,workflow):
    slots=workflow.slots
    refs=dict(workflow.port.parameters)
    def valid(task,name,kind,ref):
        return (task==slots.task_id and kind=="string" and refs.get(name)==ref and
                slots.owns(slots.session_id,task,ref) and slots.current_value(name)==slots.resolve(ref))
    return bind_dynamic(registry,task_id=slots.task_id,application=caps.application,scope_id=caps.scope_id,
        skill_id=record.template.skill_id,version=record.template.version,digest=record.digest,slots=refs,
        capability_authority=caps.supports,slot_authority=valid)


def route(binding,registry,observations,serial):
    oid="read"+str(serial)
    state=WorldState(application="browser",scope_id=SCOPE,window_id="lab",observation_id=oid,
        timestamp_ms=serial,facts={k:EvidenceFact(key=k,value=v,observation_id=oid) for k,v in observations.items()})
    plan=DecisionRouter(focus="search")(state,binding.goal.upserts,binding.active(registry))
    require(plan.status=="planned","no verified route")
    return plan.transitions
