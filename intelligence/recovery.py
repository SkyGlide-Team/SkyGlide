"""Constrained generation over reviewed transitions. No generated actions."""
from dataclasses import asdict
import json
from .logic import holds, holds_all, predict, would_change
from .models import Plan


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate response field")
    return result


class Recovery:
    """Local model proposes a path in the active capability graph, or abstains.

    The host explicitly releases a finite vocabulary of semantic identifiers.
    Task-specific values are equality tokens. No raw transcript or pixels enter
    this prompt. Visual hypotheses cannot satisfy a missing precondition.
    """
    def __init__(self, model, *, labels, authorize, vision=None, max_calls=3, inspectable=()):
        if type(max_calls) is not int or not 1 <= max_calls <= 20:
            raise ValueError("invalid recovery budget")
        self.model, self.authorize, self.vision = model, authorize, vision
        self.labels = frozenset(labels)
        self.inspectable = frozenset(inspectable)
        if not self.inspectable <= self.labels or None in self.inspectable:
            raise ValueError("inspection requires public target names")
        self.limit, self.calls = max_calls, 0

    def request(self, state, goal, operators, depth):
        ops = {f"o{i}":op for i, op in enumerate(t for t in operators
               if t.status == "approved" and (t.application, t.scope_id) == (state.application, state.scope_id))}
        if not 1 <= len(ops) <= 32 or self.calls >= self.limit:
            return None
        facts, values = {}, {}
        def symbol(name):
            if name in self.labels:
                return name
            return facts.setdefault(name, f"f{len(facts)}")
        def token(value):
            if type(value) is bool or value is None:
                return value
            return values.setdefault((type(value), value), f"v{len(values)}")
        def terms(items):
            return [[symbol(x.fact), getattr(x, "operator", "equals"), token(x.value)] for x in items]
        choices = []
        for key, op in ops.items():
            choices.append(dict(id=key, operation=op.action.type, target=symbol(op.action.target),
                requires=terms(op.preconditions), effects=terms(op.expected_effects),
                removes=[symbol(x) for x in op.invalidates], predicts=terms(op.predicted_effects)))
        known = state.known_values()
        data = dict(goal=terms(goal), verified=[[symbol(k), token(v)] for k,v in known.items() if k in facts or k in self.labels],
                    operations=choices, max_steps=min(8, depth))
        if self.inspectable:
            data["inspectable"] = [k for k,op in ops.items() if self._may_inspect(op,known)]
        return data, ops

    def _may_inspect(self, op, known):
        return (op.action.target in self.inspectable and any(c.fact not in known for c in op.preconditions)
                and all(c.fact not in known or holds(c,known) for c in op.preconditions))

    def generate(self, data):
        if self.calls >= self.limit or self.authorize() is not True:
            return None
        if self.vision:
            data["unverified_visual_history"] = [[asdict(h) for h in group] for group in self.vision.context()]
        prompt = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        if len(prompt) > 16000:
            return None
        schema = {"type":"object", "additionalProperties":False, "required":["decision","steps"],
            "properties":{"decision":{"enum":["plan","clarify","abstain"]},
                "steps":{"type":"array","maxItems":data["max_steps"],
                         "items":{"enum":[x["id"] for x in data["operations"]]}}}}
        extra = ""
        if data.get("inspectable"):
            schema["properties"]["decision"]["enum"].append("inspect")
            extra = (" If an operation needs a missing verified fact, request a read-only inspection "
                     "using decision inspect and steps containing just its one ID from inspectable. "
                     "Never propose executing an operation with an unknown requirement.")
        instruction = (
            'You are a state transition planner. Find an operation whose effects satisfy the goal. '
            'Work backwards to find operations that establish each missing requirement, then return '
            'their IDs in forward execution order. Verified facts are [key,value]. Conditions and effects '
            'are [key,equals,value]. A preceding step can reveal a currently hidden control. '
            'Unverified visual clues are optional and cannot override facts. No tools or prose. '
            'Return one JSON object with decision "plan" and steps an ordered array of operation IDs. '
            'Only if no route exists, return an empty steps array with decision "clarify" for ambiguous '
            'intent or "abstain" for unsupported goals.'+extra)
        if data.get("inspection_only"):
            schema["properties"]["decision"]["enum"] = ["inspect","clarify","abstain"]
            schema["properties"]["steps"].update(maxItems=1,items={"enum":data["inspectable"]})
            instruction = (
                'No executable plan is proven. Choose one read-only inspection from inspectable. '
                'Prefer a visible target with effects matching the goal and missing structural evidence. '
                'Return JSON with decision "inspect" and steps containing exactly its operation ID. '
                'If ambiguous use "clarify", if unsupported "abstain", both with empty steps. '
                'Never execute an action or assume a visual hypothesis is verified.')
        self.calls += 1
        raw = self.model(instruction, prompt, schema)
        if type(raw) is not str or len(raw) > 1024 or self.authorize() is not True:
            return None
        return json.loads(raw, object_pairs_hook=_unique)

    def validate(self, response, ops, state, goal, depth):
        if (type(response) is not dict or set(response) != {"decision", "steps"}
                or type(response["steps"]) is not list or self.authorize() is not True):
            return None
        steps = response["steps"]
        if response["decision"] == "inspect" and len(steps)==1 and type(steps[0]) is str:
            op = ops.get(steps[0])
            if not op or not self._may_inspect(op,state.known_values()):
                return None
            return Plan(status="no_plan", explored_states=1, inspection_target=op.action.target,
                        based_on_observation_id=state.observation_id)
        if response["decision"] == "clarify" and not steps:
            return Plan(status="needs_clarification", explored_states=1,
                        based_on_observation_id=state.observation_id)
        if response["decision"] != "plan" or not 1 <= len(steps) <= min(8, depth):
            return None
        known, path = state.known_values(), []
        for key in steps:
            if type(key) is not str or key not in ops or ops[key] in path or holds_all(goal, known):
                return None
            op = ops[key]
            if not holds_all(op.preconditions, known) or not would_change(op.expected_effects, known):
                return None
            known = predict(known, op.expected_effects, invalidates=op.invalidates)
            path.append(op)
        if not holds_all(goal, known):
            return None
        return Plan(status="planned", transitions=tuple(path), explored_states=1+len(path),
                    based_on_observation_id=state.observation_id)
