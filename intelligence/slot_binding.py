"""Bind reviewed symbolic templates in memory to task-local opaque slots.

The internal placeholder syntax '$slot.<parameter>' is NOT a change to the
team's Skill JSON. A trusted B/C adapter must map the actual reviewed Skill
definition to these templates. No raw value is needed in C or stored here.
"""
from collections.abc import Mapping, Iterable
import hashlib
import json
from .intent_adapter import GoalDelta
from .models import Transition, Condition, Effect, ActionTemplate


def bind_reviewed_skill(goal_template: GoalDelta, operators: Iterable[Transition],
                        slots: Mapping[str,str], *, skill_id: str):
    used_goal: set[str] = set()
    used_op: set[str] = set()
    def bind(value, used):
        if isinstance(value,str) and value.startswith("$slot."):
            name=value.removeprefix("$slot.")
            if name not in slots:
                raise ValueError("unresolved symbolic parameter")
            used.add(name)
            return slots[name]
        # A persistent reviewed template must not contain prior-session slot IDs.
        if isinstance(value,str) and value.startswith("slot_"):
            raise ValueError("persisted task-specific slot reference refused")
        return value

    if goal_template.remove_facts or not goal_template.upserts:
        raise ValueError("trusted skill binding must describe complete success predicates")
    goals=tuple(Condition(fact=c.fact,operator=c.operator,value=bind(c.value,used_goal))
                for c in goal_template.upserts)
    if set(slots)!=used_goal:
        raise ValueError("success predicates must reference each required slot")
    pairs=[]
    for original in operators:
        if original.status!="approved" or original.source_skill_id!=skill_id:
            raise ValueError("unreviewed or wrong-skill operator")
        pre=tuple(Condition(fact=c.fact,operator=c.operator,value=bind(c.value,used_op))
                  for c in original.preconditions)
        eff=tuple(Effect(fact=e.fact,value=bind(e.value,used_op)) for e in original.expected_effects)
        predicted=tuple(Effect(fact=e.fact,value=bind(e.value,used_op))
                        for e in original.predicted_effects)
        action=ActionTemplate(type=original.action.type,target=original.action.target,
                              arguments={k:bind(v,used_op) for k,v in original.action.arguments.items()})
        digest=hashlib.sha256(json.dumps([original.transition_id,original.revision,dict(slots)],
                                        sort_keys=True).encode()).hexdigest()
        bound=Transition.model_validate({**original.model_dump(),"transition_id":"bound_"+digest,
                                        "action":action,"preconditions":pre,"expected_effects":eff,
                                        "predicted_effects":predicted})
        pairs.append((original.model_copy(deep=True),bound))
    if not pairs or set(slots)!=used_op:
        raise ValueError("missing reviewed symbolic operator parameter binding")
    return GoalDelta(upserts=goals,block_targets=goal_template.block_targets),tuple(pairs)
