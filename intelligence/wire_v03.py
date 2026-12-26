"""Team v0.3 boundary: versioned skill, grounded state and typed predicates.

The supplied schema is deliberately closed to four plans, only three of which
have a browser fixture adapter. This module does not extend that contract or
pretend it describes arbitrary learned skills. Unknown values remain unknown.
"""
from __future__ import annotations
import hashlib
import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping
import jsonschema

from .models import ActionTemplate, Condition, Effect, EvidenceFact, Transition, WorldState
from .intent_adapter import GoalDelta


def utc(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def stamp(now: datetime) -> str:
    if now.tzinfo is None:
        raise ValueError("clock must be timezone aware")
    return now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fingerprint(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":"), allow_nan=False).encode()).hexdigest()


class WireContract:
    """Validate the exact team schema supplied by the host, not a new schema."""
    def __init__(self, path: str | Path, *, expected_sha256: str | None = None):
        raw = Path(path).read_bytes()
        self.digest = hashlib.sha256(raw).hexdigest()
        if expected_sha256 is not None and self.digest != expected_sha256:
            raise ValueError("contract digest mismatch")
        schema = json.loads(raw)
        jsonschema.Draft7Validator.check_schema(schema)
        if not {"Skill", "Observation", "IntentUpdate", "Action", "ActionResult",
                "TaskState", "ApprovalDecision"} <= set(schema["definitions"]):
            raise ValueError("not a team v0.3 contract")
        self._validator = jsonschema.Draft7Validator(schema, format_checker=jsonschema.FormatChecker())
        self.plans = deepcopy(schema["x-operation-plans"])
        self.roles = deepcopy(schema["x-control-roles"])
        self.registry = deepcopy(schema["x-intent-registry"])

    def validate(self, payload: Mapping[str, Any], kind: str) -> dict:
        if not isinstance(payload, Mapping):
            raise ValueError("invalid message")
        try:
            data = deepcopy(dict(payload))
            if len(json.dumps(data, ensure_ascii=False, allow_nan=False).encode()) > 512*1024:
                raise ValueError("message too large")
            if data.get("message_type") != kind or data.get("schema_version") != "0.3":
                raise ValueError("wrong message type/version")
            if not self._validator.is_valid(data):
                raise ValueError("wire schema mismatch")
            utc(data["timestamp"])
        except (TypeError, OverflowError, RecursionError, KeyError) as exc:
            raise ValueError("invalid message") from exc
        return data


# Explicit semantics, not frame-position memorization. The adapter must report
# every currently true value needed at commit, even when an earlier step
# entered it. A final fact is authoritative only via a trusted evidence port.
_EFFECT_ARGS = {
    "explorer_folder_created": (), "menu_visible": (), "folder_dialog_visible": (), "bookmark_dialog_visible": (),
    "name_entered": None, "url_entered": ("url",),
    "folder_exact_name": ("folder_name",),
    "bookmark_exact_title_and_url": ("bookmark_name", "url"),
    "exact_row_visible": ("query",),
    "element_is_focused": (), "query_entered": ("filename",), "document_found": ("filename",),
}
_DIALOG = {"bookmarks.create_folder": "folder_dialog_visible",
           "bookmarks.add_bookmark": "bookmark_dialog_visible"}


def fact_key(predicate: str, argument: str | None = None) -> str:
    return "ui." + predicate + ("." + argument if argument else "")


def control_key(control_id: str) -> str:
    return "target." + control_id + ".unique_enabled"


def _args(predicate: str, skill_id: str) -> tuple[str, ...]:
    args = _EFFECT_ARGS[predicate]
    if args is None:
        return ("folder_name",) if skill_id in {"bookmarks.create_folder", "files.create_folder"} else ("bookmark_name",)
    return args


def _effects(predicate: str, params: tuple[str, ...]) -> tuple[Effect, ...]:
    return tuple(Effect(fact=fact_key(predicate, name), value="$slot."+name)
                 for name in params) if params else (Effect(fact=fact_key(predicate), value=True),)


class SkillProfile:
    """Compile a reviewed v0.3 skill into *candidate* reusable transitions.

    Approval is separate, via KnowledgeStore.review; a field in incoming JSON
    cannot confer permission. Review scope is supplied by the trusted host.
    """
    wire_version = "0.3"
    supported = {"browser": _DIALOG.keys() | {"bookmarks.search"}}

    def __init__(self, contract: WireContract, skill: Mapping[str, Any], *, scope_id: str):
        msg = contract.validate(skill, "Skill")
        if msg["review_status"] != "reviewed":
            raise ValueError("candidate skill requires independent review")
        if msg["skill_id"] not in self.supported.get(msg["application"], ()):
            raise ValueError("no runtime profile for skill")
        if not scope_id:
            raise ValueError("trusted scope required")
        self._message, self.scope_id = msg, scope_id
        self.skill_id, self.version = msg["skill_id"], msg["version"]
        self.digest = fingerprint(msg)
        self.parameters = tuple(p["name"] for p in msg["parameters"])
        if msg["evidence"]["frame_indices"] != sorted(msg["evidence"]["frame_indices"]) or len(
                msg["evidence"]["frame_indices"]) != len(msg["steps"]):
            raise ValueError("invalid evidence ordering")
        self._operators = self._compile(contract)
        self._goal = GoalDelta(upserts=tuple(
            Condition(fact=e.fact, value=e.value)
            for predicate in msg["expected_effects"]
            for e in _effects(predicate, _args(predicate, self.skill_id))))
        if set(self.parameters) != {c.value.removeprefix("$slot.") for c in self._goal.upserts
                                   if isinstance(c.value, str) and c.value.startswith("$slot.")}:
            raise ValueError("goal must verify every parameter")

    @staticmethod
    def explorer_review(skill_id, *, manifest, operations, draft):
        """Return a read-only profile with no live operators or registration."""
        from .explorer_review import ExplorerProfile
        return ExplorerProfile.from_sources(skill_id, manifest=manifest,
                                            operations=operations, draft=draft)

    @property
    def application(self):
        return self._message["application"]

    def current(self):
        return True

    def start_if_current(self, start):
        return start()

    def requires_approval(self, step_index):
        return self._message["steps"][step_index]["op"] == "save"

    @property
    def goal(self):
        return self._goal.model_copy(deep=True)

    @property
    def operators(self):
        return tuple(x.model_copy(deep=True) for x in self._operators)

    @property
    def steps(self):
        return deepcopy(self._message["steps"])

    def _compile(self, contract):
        msg = self._message
        steps = msg["steps"]
        dialog = _DIALOG.get(self.skill_id)
        all_controls = set(contract.roles)
        ui_transient = {"menu_visible", "folder_dialog_visible", "bookmark_dialog_visible"}
        refs = tuple(f'{msg["session_id"]}/{msg["evidence"]["demonstration_id"]}/frame/{n}'
                     for n in msg["evidence"]["frame_indices"])
        operators = []
        for i, step in enumerate(steps):
            op, target, parameter = step["op"], step["control_id"], step["parameter"]
            effect = step["expected_effect"]
            conditions = [Condition(fact=control_key(target), value=True)]
            if i == 0:
                conditions += [Condition(fact=fact_key(p),value=True) for p in msg["preconditions"]]
            if op.startswith("choose_add"):
                conditions.append(Condition(fact=fact_key("menu_visible"),value=True))
            # Require explicit current dialog evidence, not merely a textbox
            # with the same generic name. Missing state blocks commit.
            if dialog and op in {"fill_name", "fill_url", "save"}:
                conditions.append(Condition(fact=fact_key(dialog),value=True))
            if op == "save":
                for name in self.parameters:
                    predicate = "url_entered" if name == "url" else "name_entered"
                    conditions.append(Condition(fact=fact_key(predicate,name),value="$slot."+name))
            arguments = {parameter:"$slot."+parameter} if parameter else {}
            if step["key"]:
                arguments["key"] = step["key"]
            effects = _effects(effect,_args(effect,self.skill_id))
            # Counterfactual search can hypothesize controls made available by
            # opening a screen, but never substitutes this for fresh grounding.
            predicted = []
            invalidates = set()
            if op == "open_organize" or op.startswith("choose_add") or op == "save":
                invalidates |= {control_key(c) for c in all_controls}
                invalidates |= {fact_key(p) for p in ui_transient}
                invalidates |= {fact_key("name_entered",n) for n in ("folder_name","bookmark_name")}
                invalidates.add(fact_key("url_entered","url"))
                if op.startswith("choose_add"):
                    # Both editable fields and Save are predicted for the
                    # dialog, including different interaction orders.
                    for s in steps[i+1:]:
                        if s["op"] in {"fill_name","fill_url","save"}:
                            predicted.append(Effect(fact=control_key(s["control_id"]),value=True))
                elif op == "open_organize":
                    predicted.append(Effect(fact=control_key(steps[i+1]["control_id"]),value=True))
            # Fill operations may expose an initially disabled Save or next
            # field; predicted availability is never post-action verification.
            if op in {"fill_name", "fill_url"}:
                for s in steps[i+1:]:
                    if s["op"] in {"fill_url","save"}:
                        predicted.append(Effect(fact=control_key(s["control_id"]),value=True))
            unique = {e.fact:e for e in predicted}
            invalidates -= {e.fact for e in effects} | set(unique)
            semantic = {"skill":self.skill_id,"version":self.version,"scope":self.scope_id,
                        "step":i,"pre":[x.model_dump() for x in conditions],
                        "effect":[x.model_dump() for x in effects],
                        "predicted":[x.model_dump() for x in unique.values()],
                        "invalidates":sorted(invalidates),"operation":step}
            operators.append(Transition(
                transition_id="wire_"+fingerprint(semantic), application=self.application,
                scope_id=self.scope_id,action=ActionTemplate(type=step["action_type"],target=target,arguments=arguments),
                preconditions=tuple(conditions),expected_effects=effects,
                predicted_effects=tuple(unique.values()),invalidates=tuple(sorted(invalidates)),
                planning_cost=3 if op=="save" else 1,evidence_refs=(refs[i],),
                source_skill_id=self.skill_id,source_skill_version=self.version))
        return tuple(operators)

    def step_index(self, action: ActionTemplate) -> int:
        choices = [(i,s) for i,s in enumerate(self.steps)
                   if s["control_id"]==action.target and s["action_type"]==action.type and
                   set(action.arguments)==({s["parameter"]} if s["parameter"] else set()) |
                   ({"key"} if s["key"] else set())]
        if len(choices)!=1:
            raise ValueError("ambiguous action-to-step binding")
        return choices[0][0]

    def register(self, brain, *, storage_authorized: bool, reviewer: str, review_refs: tuple[str,...],
                 review_authority):
        """Explicit trusted review of exact Skill digest; never auto-promote.
        review_authority is a host supplied check (e.g. local review ledger),
        not a boolean or a field in the model output.
        """
        if not storage_authorized or not reviewer or not review_refs or not review_authority(
                self.digest, reviewer, review_refs):
            raise PermissionError("independent review/storage required")
        # Reject mixed old/new versions at the session level. Storage retains history.
        if any(ref.startswith("slot_") for ref in review_refs):
            raise ValueError("task references cannot be persisted")
        with brain._store() as db:
            for op in self.operators:
                item=db.add_candidate(op,approved_for_storage=True)
                if item.status=="candidate":
                    db.review(item.transition_id,reviewer=reviewer,approve=True,
                              reviewed_evidence_refs=review_refs,expected_revision=item.revision)
                elif item.status!="approved":
                    raise ValueError("retired skill operator")


def decode_observation(contract: WireContract, raw, *, profile: SkillProfile, session_id: str,
                       window_id: str, trusted_observation, slot_authority, logical_timestamp_ms: int,
                       minimum_confidence: float=.8, control_context=None):
    """Ground fresh evidence from A, never from an ActionResult or prediction.

    trusted_observation must authenticate origin and privacy sanitation in
    the app. The schema's approved_window field alone is not that proof.
    """
    msg=contract.validate(raw,"Observation")
    if (msg["session_id"],msg["window_id"],msg["active_app"])!=(session_id,window_id,profile.application):
        raise ValueError("wrong observation scope")
    if not trusted_observation(msg):
        raise PermissionError("untrusted or unsanitized observation")
    if not 0 <= minimum_confidence <= 1:
        raise ValueError("invalid grounding threshold")
    oid=msg["observation_id"]
    facts={}
    def add(k,v,ids=()):
        if k in facts:
            raise ValueError("duplicate or conflicting observation fact")
        facts[k]=EvidenceFact(key=k,value=v,observation_id=oid,element_ids=ids)
    seen=set()
    groups={}
    width,height=msg["screen_size"]["width"],msg["screen_size"]["height"]
    for element in msg["elements"]:
        eid=element["element_id"]
        x1,y1,x2,y2=element["bbox"]
        if (eid in seen or not 0<=x1<x2<=width or not 0<=y1<y2<=height
                or contract.roles[element["control_id"]]!=element["role"]):
            raise ValueError("invalid observation element")
        seen.add(eid)
        groups.setdefault(element["control_id"],[]).append(element)
    targets={}
    relations = control_context.index(deepcopy(msg)) if control_context else {}
    for cid, group in groups.items():
        candidates=[e for e in group if e["enabled"]]
        if control_context and cid in control_context.containers:
            chosen = control_context.resolve(cid, candidates, relations, minimum_confidence)
            key = control_key(cid)
            if chosen is not None:
                link = relations[chosen["element_id"]]
                targets[cid] = link.element_id
                facts[key] = EvidenceFact(key=key, value=True, observation_id=oid,
                    element_ids=(link.element_id,), modality=link.source, container=link.container,
                    confidence=min(link.confidence, chosen["confidence"]))
            elif candidates:
                ids = tuple(e["element_id"] for e in candidates)
                hints = [relations[i] for i in ids if i in relations and relations[i].source == "vision"]
                facts[key] = EvidenceFact(key=key, value=None, observation_id=oid, element_ids=ids,
                    source="inferred", modality="vision" if hints else "runtime", confidence=0)
            continue
        # Even a low confidence second target is ambiguous.
        if len(candidates)==1 and candidates[0]["confidence"]>=minimum_confidence:
            targets[cid]=candidates[0]["element_id"]
            add(control_key(cid),True,(targets[cid],))
    for condition in msg["conditions"]:
        add(fact_key(condition),True)
    for entry in msg["facts"]:
        predicate, args=entry["predicate"],entry["arguments"]
        if set(args)!=set(_args(predicate,profile.skill_id)):
            raise ValueError("fact parameter semantics mismatch")
        if any(not slot_authority(ref) for ref in args.values()):
            raise PermissionError("unattested opaque evidence reference")
        if args:
            for name,ref in args.items():
                add(fact_key(predicate,name),ref)
        else:
            add(fact_key(predicate),True)
    if all(fact_key(p) in facts for p in ("folder_dialog_visible","bookmark_dialog_visible")):
        raise ValueError("conflicting active dialog evidence")
    return WorldState(application=profile.application,scope_id=profile.scope_id,window_id=window_id,
                      observation_id=oid,timestamp_ms=logical_timestamp_ms,facts=facts),targets
