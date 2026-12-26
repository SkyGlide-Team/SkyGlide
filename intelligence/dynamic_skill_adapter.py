"""C-side adapter for B research-04.1 (private integration, not a wire schema).

B describes what it saw; a reviewed mapping describes *observable* symbolic
effects. Never turn free-text effects into facts or silently invent actions.
A's trusted capability manifest is an explicit prerequisite for compilation.
No desktop execution, model inference or permission grant occurs here.
"""
from collections.abc import Mapping
import hashlib
import json
import re
import unicodedata
from typing import Literal

from pydantic import Field, model_validator
from .models import ActionTemplate, Condition, Effect, InternalModel, Transition, WorldState
from .dynamic_registry import SkillRecord, SkillTemplate
from .planner import plan

ParameterType = Literal["string", "number", "integer", "boolean", "string[]"]
_SYMBOL = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,127}\Z")
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_ROLES = {"button", "menuitem", "textbox", "checkbox", "radio", "combobox", "tab",
          "treeitem", "option", "link"}
_KEYS = {"Enter", "Escape", "Tab", "Space"}
_B_FIELDS = {"objective", "description", "parameters", "preconditions", "steps",
             "expected_effects", "verification", "uncertainties"}


def canonical_digest(value) -> str:
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def _valid_name(value):
    return type(value) is str and bool(_SYMBOL.fullmatch(value))


def _phrase(value):
    return (type(value) is str and 0 < len(value.strip()) <= 240
            and not any(ord(c) < 32 for c in value) and "[REDACTED_" not in value)


def _check_target(target):
    if (type(target) is not dict or set(target) != {"role", "name"}
            or target["role"] not in _ROLES or not _phrase(target["name"])):
        raise ValueError("invalid B semantic target")


def _validate_b(payload, frame_count):
    """Validate the exact NB04 gateway envelope, not a look-alike schema."""
    if type(payload) is not dict or set(payload) != {
            "schema_version", "status", "execution_allowed", "candidate"}:
        raise ValueError("unsupported B envelope")
    if (payload["schema_version"] != "research-04.1" or payload["status"] != "candidate"
            or payload["execution_allowed"] is not False):
        raise ValueError("B output must be an inert research-04.1 candidate")
    if type(frame_count) is not int or not 1 <= frame_count <= 32:
        raise ValueError("reviewed frame manifest required")
    x = payload["candidate"]
    if type(x) is not dict or set(x) != _B_FIELDS:
        raise ValueError("invalid B candidate fields")
    if not _phrase(x["objective"]) or not _phrase(x["description"]):
        raise ValueError("invalid candidate description")
    params = x["parameters"]
    if (type(params) is not dict or len(params) > 12 or
            any(not re.fullmatch(r"[a-z][a-z_]{0,39}", k) or v not in ("string", "number", "string[]")
                for k, v in params.items())):
        raise ValueError("invalid candidate parameter declaration")
    for key in ("preconditions", "verification"):
        if type(x[key]) is not list or not 1 <= len(x[key]) <= 12:
            raise ValueError("missing candidate conditions")
        for pred in x[key]:
            if (type(pred) is not dict or set(pred) != {"target", "state"}
                    or pred["state"] not in {"visible", "hidden", "checked", "unchecked"}):
                raise ValueError("invalid candidate condition")
            _check_target(pred["target"])
    if (type(x["expected_effects"]) is not list or not 1 <= len(x["expected_effects"]) <= 12
            or not all(_phrase(v) for v in x["expected_effects"])):
        raise ValueError("missing candidate effects")
    if (type(x["uncertainties"]) is not list or len(x["uncertainties"]) > 16
            or not all(_phrase(item) for item in x["uncertainties"])):
        raise ValueError("invalid uncertainty list")
    if type(x["steps"]) is not list or not 1 <= len(x["steps"]) <= 20:
        raise ValueError("missing candidate steps")
    previous = -1
    for step in x["steps"]:
        if type(step) is not dict or set(step) != {"action", "target", "parameter", "key", "frame"}:
            raise ValueError("invalid candidate step")
        _check_target(step["target"])
        op, frame = step["action"], step["frame"]
        if (op not in {"click", "fill", "press", "select"} or type(frame) is not int
                or not previous <= frame < frame_count):
            raise ValueError("invalid action or frame")
        previous = frame
        if ((op in {"fill", "select"} and step["parameter"] not in params)
                or (op not in {"fill", "select"} and step["parameter"] is not None)
                or (op == "press" and step["key"] not in _KEYS)
                or (op != "press" and step["key"] is not None)):
            raise ValueError("invalid parameter or key")
    return x


def inspect_research_source(payload, *, frame_hashes):
    """Shared compiler intake. Return a detached, untrusted description only."""
    if not all(type(h) is str and _SHA.fullmatch(h) for h in frame_hashes):
        raise ValueError("invalid frame evidence digest")
    payload = json.loads(json.dumps(payload, ensure_ascii=False, allow_nan=False))
    return canonical_digest(payload), _validate_b(payload, len(frame_hashes))


class FactCapability(InternalModel):
    fact: str
    kind: ParameterType
    goal_verifier: bool = False  # A can independently observe actual goal, not just UI visibility.
    literals: tuple[str | bool | int | float, ...] = ()

    @model_validator(mode="after")
    def check_capability(self):
        if not _valid_name(self.fact):
            raise ValueError("invalid fact identity")
        for value in self.literals:
            if not _typed(value, self.kind):
                raise ValueError("literal type mismatch")
            if isinstance(value, str) and (value.startswith(("slot_", "$slot.")) or not _phrase(value)):
                raise ValueError("task-specific or invalid capability literal")
        return self


def _typed(value, kind):
    return type(value) in {"string": (str,), "number": (int, float), "integer": (int,),
                           "boolean": (bool,), "string[]": ()}[kind]


class ActionCapability(InternalModel):
    role: str
    name: str  # exact demonstrated accessible label; A resolves semantics afresh at runtime.
    target: str  # durable semantic ID
    operation: Literal["click", "type_text", "press_key", "set_options"]
    effect_facts: tuple[str, ...] = Field(min_length=1)
    invalidatable_facts: tuple[str, ...] = ()
    keys: tuple[str, ...] = ()

    @model_validator(mode="after")
    def check_action(self):
        if (self.role not in _ROLES or self.role == "link" or not _phrase(self.name)
                or not _valid_name(self.target)):
            raise ValueError("unsupported semantic target")
        if (self.operation == "press_key" and (not self.keys or not set(self.keys) <= _KEYS)
                or self.operation != "press_key" and self.keys):
            raise ValueError("unsupported key capability")
        return self


class CapabilityProfile(InternalModel):
    """Trusted A/C manifest, not an assertion of live desktop support.

    The only initial primitive mappings supplied are click, fill→type_text,
    press→press_key. A select operation must get explicit supported semantics
    from A; this adapter never turns select into a guessed click.
    """
    application: str
    scope_id: str
    revision: int = Field(ge=1)
    actions: tuple[ActionCapability, ...] = Field(min_length=1)
    facts: tuple[FactCapability, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def check_profile(self):
        fact_ids = {f.fact for f in self.facts}
        if (not _valid_name(self.application) or not _valid_name(self.scope_id)
                or len(fact_ids) != len(self.facts)):
            raise ValueError("invalid capability profile")
        if len({(a.role, a.name, a.operation) for a in self.actions}) != len(self.actions):
            raise ValueError("ambiguous demonstrated target capability")
        if len({(a.target, a.operation) for a in self.actions}) != len(self.actions):
            raise ValueError("ambiguous runtime capability")
        if any(not set(a.effect_facts + a.invalidatable_facts) <= fact_ids for a in self.actions):
            raise ValueError("action references unobservable fact")
        return self

    def digest(self):
        return canonical_digest(self.model_dump(mode="json"))

    def map_action(self, step):
        op = {"click": "click", "fill": "type_text", "press": "press_key",
              "select": "set_options"}.get(step["action"])
        matches = [a for a in self.actions if (a.role, a.name, a.operation) ==
                   (step["target"]["role"], step["target"]["name"], op)]
        if len(matches) != 1:
            raise ValueError("unsupported or ambiguous B action; no guessed primitive")
        cap = matches[0]
        args = {}
        if op == "set_options":
            args = {"options": "$slot." + step["parameter"]}
        if op == "type_text":
            args = {"text": "$slot." + step["parameter"]}
        if op == "press_key":
            if step["key"] not in cap.keys:
                raise ValueError("key not in runtime capability")
            args = {"key": step["key"]}
        return ActionTemplate(type=op, target=cap.target, arguments=args)

    def _validate_fact(self, pred, parameters, *, goal=False):
        facts = {f.fact: f for f in self.facts}
        cap = facts.get(pred.fact)
        if cap is None or goal and not cap.goal_verifier:
            raise ValueError("fact is not independently observable for this purpose")
        value = pred.value
        if isinstance(pred, Condition) and pred.operator != "equals":
            raise ValueError("initial dynamic adapter requires exact observable predicates")
        if isinstance(value, str) and value.startswith("$slot."):
            if parameters.get(value[6:]) != cap.kind:
                raise ValueError("symbolic parameter/fact type mismatch")
        elif not _typed(value, cap.kind) or not any(type(value) is type(v) and value == v
                                                    for v in cap.literals):
            raise ValueError("literal not in trusted fact capability")

    def validate_template(self, template):
        if (template.application, template.scope_id) != (self.application, self.scope_id):
            raise ValueError("template scope mismatch")
        for goal in template.goal:
            self._validate_fact(goal, template.parameters, goal=True)
        for op in template.operators:
            matching = [a for a in self.actions if (a.target, a.operation) ==
                        (op.action.target, op.action.type)]
            if len(matching) != 1:
                raise ValueError("unknown runtime action")
            cap = matching[0]
            if not {e.fact for e in (*op.expected_effects, *op.predicted_effects)} <= set(cap.effect_facts):
                raise ValueError("action cannot assert that effect")
            if not set(op.invalidates) <= set(cap.invalidatable_facts):
                raise ValueError("unknown invalidation")
            for pred in (*op.preconditions, *op.expected_effects, *op.predicted_effects):
                self._validate_fact(pred, template.parameters)
            args = op.action.arguments
            if op.action.type == "click" and args:
                raise ValueError("unexpected click arguments")
            if op.action.type == "set_options":
                ref = args.get("options")
                if (set(args) != {"options"} or type(ref) is not str or not ref.startswith("$slot.")
                        or template.parameters.get(ref[6:]) != "string[]"
                        or not any(e.value == ref for e in op.expected_effects)):
                    raise ValueError("ordered option list and observable effect required")
            if op.action.type == "type_text" and (
                    set(args) != {"text"} or not isinstance(args["text"], str)
                    or not args["text"].startswith("$slot.")
                    or template.parameters.get(args["text"][6:]) not in ("string", "number")):
                raise ValueError("text must be a declared task parameter")
            if op.action.type == "press_key" and (set(args) != {"key"} or args["key"] not in cap.keys):
                raise ValueError("unsupported key arguments")

    def supports(self, template):
        try:
            self.validate_template(template)
            return True
        except (ValueError, TypeError, KeyError):
            return False


class StepMeaning(InternalModel):
    step_index: int = Field(ge=0)
    preconditions: tuple[Condition, ...]
    expected_effects: tuple[Effect, ...] = Field(min_length=1)
    invalidates: tuple[str, ...] = ()
    evidence_frames: tuple[int, ...] = Field(min_length=1)


class ReviewedMeaning(InternalModel):
    """Independent reviewer annotations, bound to the *unchanged* B candidate.

    Final goals, initial facts and transition effects are explicitly derived
    from review evidence, not from the natural-language B expected_effects.
    A reviewer must independently validate them against the demonstration and
    actual supported runtime observables. This object itself is not approval.
    """
    candidate_digest: str
    skill_id: str
    version: int = Field(ge=1)
    aliases: tuple[str, ...] = Field(min_length=1)
    initial: tuple[Condition, ...] = Field(min_length=1)
    goal: tuple[Condition, ...] = Field(min_length=1)
    steps: tuple[StepMeaning, ...] = Field(min_length=1)
    review_evidence_refs: tuple[str, ...] = Field(min_length=1)


def compile_research_candidate(payload: dict, *, frame_hashes: tuple[str, ...],
                               meaning: ReviewedMeaning, capabilities: CapabilityProfile) -> SkillTemplate:
    """Compile only exact evidence-bound, capability-supported candidate steps.

    Caller verifies the reviewed sanitized frame hashes against actual media;
    this compiler validates their structure and binds references. Any missing
    step semantics, unsupported operation or unreachable reviewed goal blocks
    compilation, not automatic repair. Result remains a candidate.
    """
    digest, data = inspect_research_source(payload, frame_hashes=frame_hashes)
    if data["uncertainties"]:
        raise ValueError("unresolved candidate uncertainty; return to review")
    if not isinstance(meaning, ReviewedMeaning) or not isinstance(capabilities, CapabilityProfile):
        raise ValueError("reviewed meaning and supported capability profile required")
    meaning = ReviewedMeaning.model_validate_json(meaning.model_dump_json())
    capabilities = CapabilityProfile.model_validate_json(capabilities.model_dump_json())
    if meaning.candidate_digest != digest:
        raise ValueError("review is for a different candidate")
    if tuple(a.step_index for a in meaning.steps) != tuple(range(len(data["steps"]))):
        raise ValueError("missing or reordered reviewed step semantics")
    if not all(_valid_name(r) for r in meaning.review_evidence_refs):
        raise ValueError("invalid review evidence identifiers")
    ops = []
    for step, annotation in zip(data["steps"], meaning.steps):
        if (step["frame"] not in annotation.evidence_frames
                or len(set(annotation.evidence_frames)) != len(annotation.evidence_frames)
                or any(not 0 <= i < len(frame_hashes) for i in annotation.evidence_frames)):
            raise ValueError("missing exact step evidence")
        action = capabilities.map_action(step)
        refs = ("candidate:" + digest, "capability:" + capabilities.digest(),
                *(f"frame:{i}:{frame_hashes[i]}" for i in annotation.evidence_frames),
                *meaning.review_evidence_refs)
        identity = canonical_digest([meaning.skill_id, meaning.version, capabilities.digest(),
                                     digest, annotation.model_dump(mode="json")])
        ops.append(Transition(transition_id="dyn_" + identity, application=capabilities.application,
                              scope_id=capabilities.scope_id, action=action,
                              preconditions=annotation.preconditions,
                              expected_effects=annotation.expected_effects,
                              invalidates=annotation.invalidates, evidence_refs=refs,
                              source_skill_id=meaning.skill_id, source_skill_version=meaning.version))
    template = SkillTemplate(skill_id=meaning.skill_id, version=meaning.version,
                             application=capabilities.application, scope_id=capabilities.scope_id,
                             aliases=meaning.aliases, parameters=data["parameters"],
                             goal=meaning.goal, operators=tuple(ops))
    capabilities.validate_template(template)
    # Symbolic feasibility check over *reviewed example* initial facts. These
    # facts never become a live observation; this is a compile-time check only.
    from .models import EvidenceFact
    if len({p.fact for p in meaning.initial}) != len(meaning.initial):
        raise ValueError("conflicting initial predicates")
    for p in meaning.initial:
        capabilities._validate_fact(p, template.parameters)
    state = WorldState(application=template.application, scope_id=template.scope_id,
                       window_id="compile_only", observation_id="reviewed_initial", timestamp_ms=0,
                       facts={p.fact: EvidenceFact(key=p.fact, value=p.value,
                              observation_id="reviewed_initial") for p in meaning.initial})
    temporary = tuple(t.model_copy(update={"status": "approved", "reviewed_by": "compile_only",
                            "reviewed_evidence_refs": ("compile_only",)}) for t in ops)
    feasibility = plan(state, template.goal, temporary, max_depth=min(8, len(ops)), max_states=500)
    if feasibility.status != "planned":
        raise ValueError("reviewed goal not reachable from demonstrated initial state")
    # A candidate with actions the goal can never need is not necessarily
    # complete; the reviewer remains responsible for required workflow rules.
    return template


def alias_key(text: str) -> str:
    """Conservative bilingual exact matching. No substring/guess execution."""
    normalized = unicodedata.normalize("NFKC", text).casefold()
    normalized = normalized.translate(str.maketrans("أإآٱ", "اااا"))
    normalized = "".join(c for c in normalized if c != "ـ" and not unicodedata.combining(c))
    return " ".join(normalized.split())


def matching_skills(query: str, records: tuple[SkillRecord, ...]) -> tuple[SkillRecord, ...]:
    """Return all exact aliases in an already scoped registry discovery snapshot.

    Zero or multiple results require D clarification or explicit selection.
    Semantic language-model retrieval remains D's responsibility.
    """
    key = alias_key(query)
    return tuple(r.model_copy(deep=True) for r in records if key and r.status == "reviewed"
                 and key in {alias_key(alias) for alias in r.template.aliases})
