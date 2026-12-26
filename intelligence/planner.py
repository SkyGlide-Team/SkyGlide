"""Bounded cost-aware symbolic search, not an executor or LLM wrapper."""
import heapq
import itertools
import json
from collections.abc import Iterable
from .logic import would_change, holds_all, predict, same_value
from .models import Condition, Plan, Transition, WorldState


def _key(values: dict) -> str:
    return json.dumps(values, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def plan(state: WorldState, goal: tuple[Condition, ...], operators: Iterable[Transition],
         *, max_depth: int = 8, max_states: int = 500) -> Plan:
    """Uniform-cost search with delete/unknown effects and strict resource budgets.

    Track depth as well as cost: a cheap long path must not prune a shorter
    path that can still achieve the goal within max_depth. Only observed facts
    enter search. A rollout never changes the real world or authorizes an action.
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
    serial = itertools.count()
    queue = [(0, 0, next(serial), known, ())]
    initial = _key(known)
    best = {(initial, 0): 0}
    explored, limited = 0, False
    while queue:
        cost, depth, _, values, path = heapq.heappop(queue)
        key = _key(values)
        if best.get((key, depth)) != cost:
            continue
        if explored >= max_states:
            limited = True
            break
        explored += 1
        if holds_all(goal, values):
            return Plan(status="planned", transitions=path, explored_states=explored,
                        based_on_observation_id=obs_id)
        for op in eligible:
            if not holds_all(op.preconditions, values) or not would_change(op.expected_effects, values):
                continue
            new = predict(values, op.expected_effects + op.predicted_effects,
                          invalidates=op.invalidates)
            new_key = _key(new)
            if new_key == key:
                continue
            new_cost, d = cost + op.planning_cost, depth + 1
            if any(best.get((new_key, n), float("inf")) <= new_cost for n in range(d + 1)):
                continue
            if d > max_depth:
                limited = True
                continue
            if (new_key, d) not in best and len(best) >= max_states:
                limited = True
                continue
            best[(new_key, d)] = new_cost
            heapq.heappush(queue, (new_cost, d, next(serial), new, (*path, op)))
    return Plan(status="budget_exhausted" if limited else "no_plan",
                explored_states=explored, based_on_observation_id=obs_id)


def relevant_operations(state, goal, operators):
    """Backward dependency closure, preserving the approved registration order.

    Keep every possible producer and invalidator. Expected effects also affect
    whether a step is a no-op, even when only its prediction is wanted. This
    filter changes search breadth, never the truth of a fact or a capability.
    """
    from collections import defaultdict
    scope = state.application, state.scope_id
    ops = tuple(t for t in operators if t.status=="approved" and (t.application,t.scope_id)==scope)
    writes = defaultdict(list)
    for i, op in enumerate(ops):
        for effect in op.expected_effects + op.predicted_effects:
            writes[effect.fact].append(i)
        for fact in op.invalidates:
            writes[fact].append(i)
    # A currently satisfied field is not necessarily permanent. Only
    # remove producers whose effects cannot change under *any* scoped step.
    known = state.known_values()
    constant = {k for k in known if all(
        k not in ops[i].invalidates and
        all(same_value(e.value,known[k]) for e in ops[i].expected_effects+ops[i].predicted_effects
            if e.fact == k) for i in writes.get(k,()))}
    selected, visited = set(), set()
    frontier = [c.fact for c in goal]
    while frontier:
        key = frontier.pop()
        if key in visited:
            continue
        visited.add(key)
        for i in writes.get(key, ()):
            if i not in selected:
                if all(e.fact in constant for e in ops[i].expected_effects):
                    continue
                selected.add(i)
                frontier.extend(c.fact for c in ops[i].preconditions)
                frontier.extend(e.fact for e in ops[i].expected_effects)
    return tuple(op for i,op in enumerate(ops) if i in selected)
