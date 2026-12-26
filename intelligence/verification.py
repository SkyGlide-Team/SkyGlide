"""Evaluate actual observed outcomes, not an engine's 'executed' acknowledgement."""
from typing import Literal
from .logic import same_value
from .models import Transition, WorldState


def verify_effects(operator: Transition, before: WorldState,
                   after: WorldState) -> Literal["verified", "mismatch", "unknown"]:
    if (before.application, before.scope_id) != (operator.application, operator.scope_id):
        return "unknown"
    if (after.application, after.scope_id, after.window_id) != (
        before.application, before.scope_id, before.window_id
    ) or after.observation_id == before.observation_id or after.timestamp_ms <= before.timestamp_ms:
        return "unknown"
    actual = after.known_values()
    missing = False
    for effect in operator.expected_effects:
        if effect.fact not in actual:
            missing = True
        elif not same_value(actual[effect.fact], effect.value):
            return "mismatch"
    # A matching after-state alone cannot attribute a pre-existing effect
    # to this attempt. Predicted availability of a control is never proof.
    prior = before.known_values()
    if missing or all(e.fact in prior and same_value(prior[e.fact], e.value)
                      for e in operator.expected_effects):
        return "unknown"
    return "verified"
