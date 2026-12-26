"""Lossless reviewed bridge for representable browser skills only.

D's v0.3 plan remains closed. Preserve stricter runtime preconditions and
approval rules. Neither a matching demonstration nor a reviewed database
record authorizes the corresponding wire release on its own.
"""
from .models import Condition
from .wire_v03 import SkillProfile, control_key, fact_key, fingerprint


def _fact(item):
    value = item.value
    argument = value[6:] if isinstance(value, str) and value.startswith("$slot.") else None
    return type(item)(fact=fact_key(item.fact, argument), value=value)


class DynamicWireProfile(SkillProfile):
    def __init__(self, contract, skill, *, registry, record, capabilities, pair_authority):
        super().__init__(contract, skill, scope_id=capabilities.scope_id)
        self._registry = registry
        self._record = record.model_copy(deep=True)
        self._cap = capabilities.model_copy(deep=True)
        self._pair_authority = pair_authority
        template = self._record.template
        if (record.status != "reviewed" or template.digest() != record.digest
                or (template.skill_id, template.version, template.application) !=
                   (self.skill_id, self.version, self.application)
                or template.parameters != {name: "string" for name in self.parameters}
                or len(template.operators) != len(self.steps)):
            raise ValueError("no reviewed exact wire mapping")
        self._cap.validate_template(template)
        if tuple(map(_fact, template.goal)) != self.goal.upserts:
            raise ValueError("different independent goal")
        compiled = []
        for op, wire, step in zip(template.operators, self._operators, self.steps, strict=True):
            args = op.action.arguments
            if op.action.type == "type_text":
                args = {step["parameter"]: args["text"]}
            pre = (Condition(fact=control_key(step["control_id"]), value=True),
                   *map(_fact, op.preconditions))
            effects = tuple(map(_fact, op.expected_effects))
            removed = {key.split(".")[1] for key in wire.invalidates if key.startswith("ui.")}
            if (op.action.type != wire.action.type or op.action.target != wire.action.target
                    or args != wire.action.arguments or pre != wire.preconditions
                    or effects != wire.expected_effects or op.predicted_effects
                    or not set(op.invalidates) <= removed
                    or "capability:" + self._cap.digest() not in op.evidence_refs):
                raise ValueError("lossy dynamic to wire translation")
            # Keep the reviewed compiler's preconditions, effects and provenance.
            # Wire contributes target availability, invalidations and approvals.
            compiled.append(wire.model_copy(update={
                "transition_id":"wire_linked_" + fingerprint([record.digest, op.transition_id, wire.transition_id]),
                "preconditions":pre, "expected_effects":effects,
                "evidence_refs":wire.evidence_refs + op.evidence_refs}))
        self._operators = tuple(compiled)
        if not self.current():
            raise PermissionError("release or mapping review missing")

    def _authorized(self, template):
        try:
            return (template.digest() == self._record.digest and self._cap.supports(template)
                    and self._pair_authority(self._record.digest, self.digest, self._cap.digest()) is True)
        except Exception:
            return False

    def current(self):
        return self._registry.current_reviewed(self._record, capability_authority=self._authorized)

    def start_if_current(self, start):
        return self._registry.start_if_current(self._record, capability_authority=self._authorized, start=start)
