"""Evidence-backed continual symbolic learning; no automatic weight updates."""
import hashlib
import json

from pydantic import Field, model_validator
from .logic import same_value
from .models import ActionTemplate, Condition, Effect, InternalModel, Scalar, Transition, WorldState


def identity(payload: object) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


class Experience(InternalModel):
    action_id: str
    application: str
    scope_id: str
    window_id: str
    before_id: str
    after_id: str
    action: ActionTemplate
    preconditions: tuple[Condition, ...]
    observed_after: tuple[Effect, ...]
    pattern_id: str

    @model_validator(mode="after")
    def validate_pattern(self):
        pre = [c.fact for c in self.preconditions]
        after = [e.fact for e in self.observed_after]
        if (not all((self.action_id,self.application,self.scope_id,self.window_id,
                     self.before_id,self.after_id)) or self.before_id == self.after_id
            or not after or pre != sorted(set(pre)) or after != sorted(set(after))
            or not set(after) <= set(pre) or
            any(c.operator != "equals" or c.value is None for c in self.preconditions) or
            any(e.value is None for e in self.observed_after)):
            raise ValueError("invalid typed experience")
        values = (*self.action.arguments.values(), self.action.target,
                  *(x.value for x in self.preconditions), *(x.value for x in self.observed_after))
        if any(isinstance(v, str) and v.startswith(("slot_", "$slot.")) for v in values):
            raise ValueError("ephemeral parameters cannot become reusable literals")
        payload = {
            "application":self.application, "scope":self.scope_id,
            "action":self.action.model_dump(mode="json"),
            "pre":[c.model_dump(mode="json") for c in self.preconditions],
            "tracked":after,
        }
        if self.pattern_id != "pattern_" + identity(payload):
            raise ValueError("experience fingerprint mismatch")
        return self

    @property
    def outcome_id(self) -> str:
        return identity([x.model_dump(mode="json") for x in self.observed_after])

    @property
    def refs(self) -> tuple[str, ...]:
        return (self.before_id, self.action_id, self.after_id)


class EvidenceSummary(InternalModel):
    pattern_id: str
    supports: int = Field(ge=0)  # number of matching observed outcomes
    conflicts: int = Field(ge=0)  # other outcomes with the same represented context
    required_support: int = Field(ge=2)
    evidence_refs: tuple[str, ...]
    candidate: Transition | None = None


def make_experience(before: WorldState, action: ActionTemplate, after: WorldState, *,
                    action_id: str, learnable_facts: frozenset[str],
                    context_facts: frozenset[str] = frozenset()) -> Experience | None:
    """Record one completed, independently observed, fully grounded attempt.

    All requested effect/context facts must be observed; missing/inferred facts
    aren't negative evidence. The caller verifies settled action identity and
    privacy policy. No-change attempts are kept as conflicting evidence.
    """
    if not action_id or not learnable_facts or learnable_facts & context_facts:
        raise ValueError("action identity and disjoint fact allowlists required")
    if ((before.application, before.scope_id, before.window_id) !=
        (after.application, after.scope_id, after.window_id) or
        before.observation_id == after.observation_id or
        after.timestamp_ms <= before.timestamp_ms):
        raise ValueError("experience requires fresh observations in one scope/window")
    left, right = before.known_values(), after.known_values()
    if not (learnable_facts | context_facts) <= left.keys() or not learnable_facts <= right.keys():
        return None
    pre = tuple(Condition(fact=k, value=left[k]) for k in sorted(learnable_facts | context_facts))
    observed = tuple(Effect(fact=k, value=right[k]) for k in sorted(learnable_facts))
    fingerprint = {
        "application":before.application, "scope":before.scope_id,
        "action":action.model_dump(mode="json"), "pre":[x.model_dump(mode="json") for x in pre],
        "tracked":sorted(learnable_facts),
    }
    return Experience(action_id=action_id, application=before.application,
                      scope_id=before.scope_id, window_id=before.window_id,
                      before_id=before.observation_id, after_id=after.observation_id,
                      action=action, preconditions=pre, observed_after=observed,
                      pattern_id="pattern_" + identity(fingerprint))


def summarize(experiences: tuple[Experience, ...], *, min_support: int = 2) -> EvidenceSummary:
    if min_support < 2 or not experiences:
        raise ValueError("at least 2 supporting attempts required for promotion")
    pattern = experiences[0].pattern_id
    if any(x.pattern_id != pattern for x in experiences):
        raise ValueError("mixed patterns")
    groups: dict[str, list[Experience]] = {}
    for item in experiences:
        groups.setdefault(item.outcome_id, []).append(item)
    winner = min(groups, key=lambda k: (-len(groups[k]), k))
    matches = groups[winner]
    first = matches[0]
    conflicts = len(experiences) - len(matches)
    refs = tuple(dict.fromkeys(ref for x in matches for ref in x.refs))
    before = {x.fact:x.value for x in first.preconditions}
    changes = tuple(x for x in first.observed_after if not same_value(x.value, before[x.fact]))
    candidate = None
    if len(matches) >= min_support and conflicts == 0 and changes:
        # Stable ID depends on represented context and outcome, not recording IDs.
        candidate = Transition(transition_id="exp_" + identity([pattern,winner]),
                               application=first.application, scope_id=first.scope_id,
                               action=first.action, preconditions=first.preconditions,
                               expected_effects=changes, evidence_refs=refs)
    return EvidenceSummary(pattern_id=pattern, supports=len(matches), conflicts=conflicts,
                           required_support=min_support, evidence_refs=refs, candidate=candidate)
