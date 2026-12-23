"""Bounded state-space symbolic search, not an executor or LLM wrapper."""
import json
from collections import deque
from collections.abc import Iterable
from .logic import holds_all, predict
from .models import Condition, Plan, Transition, WorldState


def _key(values: dict) -> str:
    return json.dumps(values, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def plan(state: WorldState, goal: tuple[Condition, ...], operators: Iterable[Transition],
         *, max_depth: int = 8, max_states: int = 500) -> Plan:
    """Shortest known action sequence within a bounded search.

    All search effects are predictions. In production execute at most one
    authorized, freshly grounded action, observe actual outcome, and plan again.
    """
    if not goal or max_depth < 1 or max_states < 1:
        raise ValueError("non-empty goal and positive budgets required")
    known = state.known_values()
    obs_id = state.observation_id
    if holds_all(goal, known):
        return Plan(status="goal_satisfied", explored_states=1, based_on_observation_id=obs_id)
    eligible = sorted((t for t in operators if t.status == "approved" and
                       t.application == state.application and t.scope_id == state.scope_id),
                      key=lambda t: t.transition_id)
    queue = deque([(known, ())])
    visited = {_key(known)}
    explored = 0
    limited = False
    while queue:
        if explored >= max_states:
            limited = True
            break
        values, path = queue.popleft()
        explored += 1
        if holds_all(goal, values):
            return Plan(status="planned", transitions=path, explored_states=explored,
                        based_on_observation_id=obs_id)
        for op in eligible:
            if not holds_all(op.preconditions, values):
                continue
            new = predict(values, op.expected_effects)
            key = _key(new)
            if key in visited:
                continue
            if len(path) >= max_depth:
                limited = True
                continue
            if len(visited) >= max_states:
                limited = True
                continue
            visited.add(key)
            queue.append((new, (*path, op)))
    return Plan(status="budget_exhausted" if limited else "no_plan",
                explored_states=explored, based_on_observation_id=obs_id)
