"""Propose symbolic transition hypotheses from reliable before/after evidence."""
import hashlib
import json
from .logic import same_value
from .models import ActionTemplate, Condition, Effect, Transition, WorldState


def propose_transition(before: WorldState, action: ActionTemplate, after: WorldState,
                       *, action_id: str, learnable_facts: frozenset[str],
                       context_facts: frozenset[str] = frozenset()) -> Transition | None:
    """A state change after an action is correlation, not proof of causation.

    Only allowed structured fact keys are considered. The caller must restrict
    input values and action arguments to non-sensitive data. Result is a
    candidate, which cannot be planned with until it is explicitly reviewed.
    """
    if not action_id or learnable_facts & context_facts:
        raise ValueError("action identity required; context/effect keys must be disjoint")
    if (before.application, before.scope_id, before.window_id) != (
        after.application, after.scope_id, after.window_id
    ) or before.observation_id == after.observation_id or after.timestamp_ms <= before.timestamp_ms:
        raise ValueError("cross-window/stale evidence cannot establish transition")
    left, right = before.known_values(), after.known_values()
    if not context_facts <= left.keys():
        raise ValueError("required context unknown")
    changed = sorted(k for k in learnable_facts if k in left and k in right and
                     not same_value(left[k], right[k]))
    if not changed:
        return None
    conditions = tuple(Condition(fact=k, value=left[k]) for k in sorted(set(changed) | context_facts))
    effects = tuple(Effect(fact=k, value=right[k]) for k in changed)
    evidence = (before.observation_id, action_id, after.observation_id)
    payload = {"application": before.application, "scope": before.scope_id,
               "action": action.model_dump(mode="json"),
               "pre": [c.model_dump(mode="json") for c in conditions],
               "effects": [e.model_dump(mode="json") for e in effects], "evidence": evidence}
    key = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:24]
    return Transition(transition_id="learn_" + key, application=before.application,
                      scope_id=before.scope_id, action=action,
                      preconditions=conditions, expected_effects=effects, evidence_refs=evidence)
