"""Ephemeral reviewed skill binding for the existing TaskBrain controller.

No new wire contract or scheduler. Host supplies real D slot ownership/type
authority and A capability authority. Opaque handles never enter SQLite.
"""
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from .catalog_contract import SLOT
from .dynamic_registry import DynamicSkillRegistry, SkillRecord, CapabilityAuthority
from .intent_adapter import GoalDelta
from .models import Transition
from .slot_binding import bind_reviewed_skill

TypedSlotAuthority = Callable[[str, str, str, str], bool]  # task_id, parameter, kind, handle


@dataclass(frozen=True)
class DynamicBinding:
    record: SkillRecord
    task_id: str
    slots: tuple[tuple[str, str], ...]
    goal: GoalDelta
    operators: tuple[Transition, ...]
    capability_authority: CapabilityAuthority
    slot_authority: TypedSlotAuthority

    def slots_valid(self):
        try:
            return all(self.slot_authority(self.task_id, name,
                         self.record.template.parameters[name], slot) is True
                       for name, slot in self.slots)
        except Exception:
            return False

    def capabilities_valid(self, template):
        try:
            return (template.digest() == self.record.digest
                    and self.capability_authority(template.model_copy(deep=True)) is True)
        except Exception:
            return False

    def current(self, registry: DynamicSkillRegistry):
        return self.slots_valid() and registry.current_reviewed(
            self.record, capability_authority=self.capabilities_valid)

    def active(self, registry: DynamicSkillRegistry):
        return tuple(t.model_copy(deep=True) for t in self.operators) if self.current(registry) else ()

    def start(self, registry: DynamicSkillRegistry, start):
        return registry.start_if_current(self.record, capability_authority=self.capabilities_valid,
                                       start=lambda: self.slots_valid() and start())


def bind_dynamic(registry: DynamicSkillRegistry, *, task_id: str, application: str, scope_id: str,
                 skill_id: str, version: int, digest: str, slots: Mapping[str, str],
                 capability_authority: CapabilityAuthority,
                 slot_authority: TypedSlotAuthority) -> DynamicBinding:
    record = registry.get(scope_id=scope_id, application=application, skill_id=skill_id, version=version)
    checked = dict(slots)
    if (record.digest != digest or record.status != "reviewed" or
            set(checked) != set(record.template.parameters) or any(
                type(v) is not str or not SLOT.fullmatch(v) for v in checked.values())):
        raise ValueError("unreviewed skill, mismatched digest or invalid opaque parameters")
    # Registry review covers exact candidate digest. Only this task receives
    # approved copies; their parameterized originals are never installed in
    # the global operator store and cannot leak into a different skill.
    approved = tuple(t.model_copy(update={"status": "approved", "reviewed_by": record.reviewer,
                           "reviewed_evidence_refs": record.review_refs}) for t in record.template.operators)
    goal, pairs = bind_reviewed_skill(GoalDelta(upserts=record.template.goal), approved,
                                     checked, skill_id=skill_id)
    binding = DynamicBinding(record=record, task_id=task_id, slots=tuple(sorted(checked.items())),
                             goal=goal, operators=tuple(bound for _, bound in pairs),
                             capability_authority=capability_authority, slot_authority=slot_authority)
    if not binding.current(registry):
        raise PermissionError("release, typed slot or capability no longer authorized")
    return binding
