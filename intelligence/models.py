"""Internal Track C types. Shared wire contracts belong to the team, not here."""
from typing import Literal, TypeAlias
from pydantic import BaseModel, ConfigDict, Field, model_validator

Scalar: TypeAlias = str | int | float | bool | None
ActionType = Literal["click", "double_click", "type_text", "press_key", "scroll", "drag", "wait", "set_options"]


class InternalModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, allow_inf_nan=False)


class Condition(InternalModel):
    fact: str = Field(min_length=1)
    operator: Literal["equals", "not_equals", "exists"] = "equals"
    value: Scalar = None


class Effect(InternalModel):
    fact: str = Field(min_length=1)
    value: Scalar


class EvidenceFact(InternalModel):
    key: str = Field(min_length=1)
    value: Scalar
    observation_id: str
    element_ids: tuple[str, ...] = ()
    source: Literal["observed", "inferred"] = "observed"
    modality: Literal["accessibility", "independent_read", "vision", "runtime"] = "runtime"
    container: str | None = None
    confidence: float = Field(default=1.0, ge=0, le=1)


class WorldState(InternalModel):
    application: str
    scope_id: str
    window_id: str
    observation_id: str
    timestamp_ms: int = Field(ge=0)
    facts: dict[str, EvidenceFact]

    @model_validator(mode="after")
    def validate_fact_keys(self):
        for key, fact in self.facts.items():
            if key != fact.key or fact.observation_id != self.observation_id:
                raise ValueError("fact key/evidence must belong to this observation")
        return self

    def known_values(self) -> dict[str, Scalar]:
        # Inference is not a verified fact. None means unknown.
        return {k: f.value for k, f in self.facts.items()
                if f.source == "observed" and f.modality != "vision" and f.value is not None}


class ActionTemplate(InternalModel):
    type: ActionType
    target: str | None = None  # durable semantic target, NOT a screenshot element ID
    arguments: dict[str, Scalar] = Field(default_factory=dict)

    @model_validator(mode="after")
    def require_target(self):
        if self.type in {"click", "double_click", "type_text", "drag", "set_options"} and not self.target:
            raise ValueError("action needs a semantic target")
        return self


class Transition(InternalModel):
    transition_id: str
    application: str
    scope_id: str
    action: ActionTemplate
    preconditions: tuple[Condition, ...] = ()
    expected_effects: tuple[Effect, ...] = Field(min_length=1)
    evidence_refs: tuple[str, ...] = Field(min_length=1)
    # Search-only consequences (e.g. predicted controls becoming available).
    # Completion is checked against expected_effects, never the rollout.
    predicted_effects: tuple[Effect, ...] = ()
    invalidates: tuple[str, ...] = ()
    planning_cost: int = Field(default=1, ge=1, le=1000)
    source_skill_id: str | None = None
    source_skill_version: int | None = None
    status: Literal["candidate", "approved", "retired"] = "candidate"
    revision: int = Field(default=1, ge=1)
    reviewed_by: str | None = None
    reviewed_evidence_refs: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_transition(self):
        keys = [x.fact for x in self.expected_effects]
        if len(set(keys)) != len(keys):
            raise ValueError("effects cannot assign the same fact twice")
        predicted = [x.fact for x in self.predicted_effects]
        if len(set(predicted)) != len(predicted) or set(keys) & set(predicted):
            raise ValueError("ambiguous predicted assignments")
        if len(set(self.invalidates)) != len(self.invalidates):
            raise ValueError("duplicate invalidation")
        if set(self.invalidates) & (set(keys) | set(predicted)):
            raise ValueError("cannot invalidate and assign the same fact")
        if (self.source_skill_id is None) != (self.source_skill_version is None):
            raise ValueError("skill provenance must include ID and version")
        if self.status == "approved" and (not self.reviewed_by or not self.reviewed_evidence_refs):
            raise ValueError("approved knowledge requires an explicit review and evidence")
        return self


class Plan(InternalModel):
    status: Literal["goal_satisfied", "planned", "no_plan", "budget_exhausted", "needs_clarification"]
    transitions: tuple[Transition, ...] = ()
    explored_states: int = Field(ge=0)
    based_on_observation_id: str
    inspection_target: str | None = None
