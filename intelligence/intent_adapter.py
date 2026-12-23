"""Internal adapter for the team's IntentUpdate contract (v0.1 draft).

The language/vision resolver is deliberately a separate trust boundary.
Raw text, ASR fragments and model confidence are not executable instructions.
No shared wire schema is defined or modified here.
"""
from collections.abc import Mapping
from typing import Any, Literal

from pydantic import Field, model_validator
from .models import Condition, InternalModel

UpdateType = Literal["new_task", "modify", "replace", "cancel", "clarify", "pause", "resume"]


class IntentEvent(InternalModel):
    intent_id: str = Field(min_length=1)
    task_id: str = Field(min_length=1)
    update_type: UpdateType
    base_intent_revision: int = Field(ge=0)


class GoalDelta(InternalModel):
    """Resolved, validated internal intent; NOT a new cross-team JSON schema.

    For modify/clarify, upserts replace only goals with the same fact key.
    A new_task/replace supplies the complete goal. Explicit removals are only
    used in modify/clarify. Blocked targets are additive for this task.
    """
    upserts: tuple[Condition, ...] = ()
    remove_facts: tuple[str, ...] = ()
    block_targets: tuple[str, ...] = ()

    @model_validator(mode="after")
    def check_unique(self):
        keys = [c.fact for c in self.upserts]
        if len(set(keys)) != len(keys) or set(keys) & set(self.remove_facts):
            raise ValueError("ambiguous goal delta")
        if any(not x.strip() for x in (*self.remove_facts, *self.block_targets)):
            raise ValueError("empty fact or target")
        return self


def parse_intent_update(payload: Mapping[str, Any]) -> IntentEvent:
    """Read only the control fields from v0.1 IntentUpdate.

    D/C grounding must separately supply a GoalDelta derived from the full
    payload (goal, parameters and referenced UI element). Do not guess a
    symbolic predicate from a raw Arabic/English string here.
    """
    return IntentEvent.model_validate({key: payload[key] for key in (
        "intent_id", "task_id", "update_type", "base_intent_revision"
    )})


def apply_goal_delta(previous: tuple[Condition, ...], delta: GoalDelta, *,
                     replace: bool) -> tuple[Condition, ...]:
    if replace and delta.remove_facts:
        raise ValueError("replacement describes complete goals, not removals")
    merged = {} if replace else {c.fact: c for c in previous}
    for key in delta.remove_facts:
        if key not in merged:
            raise ValueError("cannot remove an unknown goal")
        del merged[key]
    merged.update({condition.fact: condition for condition in delta.upserts})
    if not merged:
        raise ValueError("resolved intent must contain a goal")
    return tuple(merged[key] for key in sorted(merged))
