"""Compile the agreed JSON Skill into candidate symbolic operators.

This is an adapter, not a replacement for Track B's Skill schema/library.
The v1 shape supports the previously agreed concrete scalar predicates.
Optional {"parameter": "<name>"} bindings are proposed extensions; coordinate
with Track B before making them part of the shared contract.
"""
import hashlib
import json
from typing import Any, Mapping

from .models import ActionTemplate, Condition, Effect, Transition


def _bind(value: Any, parameters: Mapping[str, Any]) -> Any:
    if isinstance(value, dict) and set(value) == {"parameter"}:
        name = value["parameter"]
        if name not in parameters:
            raise ValueError(f"missing parameter {name}")
        return parameters[name]
    return value


def _identity(payload: dict) -> str:
    content = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "tr_" + hashlib.sha256(content.encode("utf-8")).hexdigest()[:24]


def compile_skill(skill: Mapping[str, Any], *, scope_id: str,
                  parameters: Mapping[str, Any] | None = None) -> tuple[Transition, ...]:
    """Return unapproved candidates; there is no automatic trust promotion."""
    parameters = parameters or {}
    declared = {p["name"]: p for p in skill.get("parameters", [])}
    for name, spec in declared.items():
        if spec.get("required", False) and name not in parameters:
            raise ValueError(f"missing required parameter: {name}")
        if name in parameters:
            expected_types = {"string": str, "integer": int, "number": (int, float),
                              "boolean": bool}
            expected = expected_types.get(spec["type"])
            if expected is None or type(parameters[name]) not in (
                expected if isinstance(expected, tuple) else (expected,)
            ):
                raise ValueError(f"invalid parameter type: {name}")
    if set(parameters) - set(declared):
        raise ValueError("unknown skill parameter")

    version = skill["skill_version"]
    if type(version) is not int or version < 1:
        raise ValueError("invalid skill version")
    evidence = tuple(skill.get("evidence_refs", []))
    steps = skill.get("steps", [])
    if not steps or not evidence:
        raise ValueError("a candidate skill must contain steps and provenance")
    result = []
    seen = set()
    for step in steps:
        step_id = step["step_id"]
        if step_id in seen:
            raise ValueError("duplicate step_id")
        seen.add(step_id)
        if step.get("depends_on"):
            raise ValueError("explicit step dependencies need encoding as verified preconditions")
        conditions = tuple(Condition(fact=c["fact"], operator=c.get("operator", "equals"),
                                     value=_bind(c.get("value"), parameters))
                           for c in step.get("preconditions", []))
        effects = tuple(Effect(fact=e["fact"], value=_bind(e["value"], parameters))
                        for e in step["expected_effects"])
        predicted = tuple(Effect(fact=e["fact"], value=_bind(e["value"], parameters))
                          for e in step.get("predicted_effects", []))
        invalidates = tuple(step.get("invalidates", []))
        cost = step.get("planning_cost", 1)
        action = ActionTemplate(type=step["action"], target=step.get("target"),
                               arguments={k: _bind(v, parameters)
                                          for k, v in step.get("arguments", {}).items()})
        identity = {
            "scope": scope_id, "application": skill["application"], "skill": skill["skill_id"],
            "version": version, "step": step_id, "action": action.model_dump(mode="json"),
            "preconditions": [c.model_dump(mode="json") for c in conditions],
            "effects": [e.model_dump(mode="json") for e in effects],
        }
        if predicted or invalidates or cost != 1:
            identity.update(predicted=[e.model_dump(mode="json") for e in predicted],
                            invalidates=invalidates, cost=cost)
        result.append(Transition(transition_id=_identity(identity),
                      application=skill["application"], scope_id=scope_id, action=action,
                      preconditions=conditions, expected_effects=effects,
                      evidence_refs=evidence, predicted_effects=predicted,
                      invalidates=invalidates, planning_cost=cost,
                      source_skill_id=skill["skill_id"],
                      source_skill_version=version))
    return tuple(result)
