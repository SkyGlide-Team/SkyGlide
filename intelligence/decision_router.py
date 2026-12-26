"""Optional, local bounded decision routing. No model can create an action."""
from dataclasses import dataclass
import json
from threading import Event, Lock, Thread
from time import monotonic, perf_counter_ns
from .logic import would_change, holds_all, predict
from .models import Plan
from .planner import plan, relevant_operations

@dataclass(frozen=True)
class RouteTrace:
    route: str
    candidates: int
    duration_ns: int
    fallback: bool = False
    selected_index: int | None = None

class DecisionRouter:
    """Instant for provably forced direct goals, symbolic for normal search,
    optional neural ranking or constrained recovery over reviewed operators.
    Model sees ordinal choices and structural metrics, not user values/UI text.
    Model selection cannot override the existing revision/approval/evidence gate.
    """
    interruptible = True

    def __init__(self, chooser=None, *, history=None, max_candidates=4, trace=None, shadow=True,
                 timeout_s=.25, recovery=None, symbolic_limit=None, focus="off"):
        if focus not in ("off","search","recovery"):
            raise ValueError("unknown goal filter")
        self.focus = focus
        self.recovery = recovery
        self.symbolic_limit = symbolic_limit
        if symbolic_limit is not None and (type(symbolic_limit) is not int or symbolic_limit < 1):
            raise ValueError("invalid symbolic search limit")
        if not .001 <= timeout_s <= 30:
            raise ValueError("invalid ranking deadline")
        self._timeout = timeout_s
        self._busy = Lock()
        if not 2 <= max_candidates <= 8:
            raise ValueError("invalid candidate budget")
        self.chooser, self.history, self.max_candidates, self.trace = chooser, history, max_candidates, trace
        self.shadow=shadow

    def _choose(self, data, cancelled, generate=None):
        # One outstanding call per router. A blocked transport cannot create a
        # queue. Its late answer has no path back into the task or next call.
        if cancelled() or not self._busy.acquire(blocking=False):
            return None
        ready, answer = Event(), []
        deadline = monotonic() + self._timeout

        def rank():
            try:
                if self.history:
                    data["history"] = self.history()
                if not cancelled() and monotonic() < deadline:
                    answer.append((generate or self.chooser)(data))
            except Exception:
                pass
            finally:
                self._busy.release()
                ready.set()

        try:
            Thread(target=rank, name="skyglide-c-ranking", daemon=True).start()
        except Exception:
            self._busy.release()
            raise
        while not cancelled() and monotonic() < deadline:
            if ready.wait(min(.005, max(0, deadline - monotonic()))):
                return answer[0] if answer and not cancelled() and monotonic() < deadline else None
        return None

    def __call__(self, state, goal, operators, *, max_depth=8, max_states=500, cancelled=lambda: False):
        start = perf_counter_ns()
        def finish(result, route, n=0, fallback=False, selected_index=None):
            if self.trace:
                self.trace(RouteTrace(route, n, perf_counter_ns()-start, fallback, selected_index))
            return result
        operators = tuple(operators)
        if self.focus == "search":
            operators = relevant_operations(state,goal,operators)
        known = state.known_values()
        eligible = tuple(t for t in operators if t.status == "approved"
                         and (t.application,t.scope_id)==(state.application,state.scope_id)
                         and holds_all(t.preconditions,known) and would_change(t.expected_effects, known))
        if goal and max_depth >= 1 and max_states >= 2 and not holds_all(goal,known) and len(eligible)==1:
            op = eligible[0]
            if holds_all(goal,predict(known,op.expected_effects,invalidates=op.invalidates)):
                return finish(Plan(status="planned",transitions=(op,),explored_states=2,
                                   based_on_observation_id=state.observation_id),"instant",1)
        budget = min(max_states, self.symbolic_limit or max_states)
        base = plan(state,goal,operators,max_depth=max_depth,max_states=budget)
        if self.recovery and base.status in {"no_plan","budget_exhausted"} and not cancelled():
            if self.focus == "recovery":
                operators = relevant_operations(state,goal,operators)
            request = self.recovery.request(state, goal, operators, max_depth)
            if request is not None:
                data, ops = request
                # A fully explored graph has no provable route. If the host
                # offers re-reads, narrow this call to information gathering.
                if base.status=="no_plan" and data.get("inspectable"):
                    data["inspection_only"] = True
                proposed = self._choose(data, cancelled, self.recovery.generate)
                if (data.get("inspection_only") and isinstance(proposed,dict)
                        and proposed.get("decision")=="plan"):
                    proposed = None
                if not cancelled():
                    try:
                        candidate = self.recovery.validate(proposed, ops, state, goal, max_depth)
                    except Exception:
                        candidate = None
                    if candidate is not None:
                        return finish(base if self.shadow else candidate,
                                      "recovery_shadow" if self.shadow else "recovery", len(ops))
                return finish(base, "recovery_rejected", len(ops), True)
        if self.chooser is None or base.status!="planned" or not 2 <= len(eligible) <= self.max_candidates:
            return finish(base,"symbolic",len(eligible))
        # Keep total alternative search bounded independently of baseline.
        from .models import EvidenceFact
        candidates = [base]
        for op in eligible:
            if op.transition_id == base.transitions[0].transition_id: continue
            values = predict(known,op.expected_effects+op.predicted_effects,invalidates=op.invalidates)
            if values==known: continue
            if holds_all(goal,values):
                path=(op,); explored=1
            elif max_depth>1 and max_states//len(eligible)>=2:
                simulated=state.model_copy(update={"facts":{k:EvidenceFact(key=k,value=v,
                                      observation_id=state.observation_id) for k,v in values.items()}})
                tail=plan(simulated,goal,operators,max_depth=max_depth-1,max_states=max_states//len(eligible))
                if tail.status!="planned": continue
                path=(op,)+tail.transitions; explored=tail.explored_states
            else: continue
            # No model-mediated deterioration of symbolic cost.
            if sum(t.planning_cost for t in path)>sum(t.planning_cost for t in base.transitions): continue
            candidates.append(Plan(status="planned",transitions=path,explored_states=explored,
                                     based_on_observation_id=state.observation_id))
        if len(candidates)<2: return finish(base,"symbolic",len(candidates))
        # All alternatives are equally safe under the existing runtime gate.
        data={"choices":[{"id":f"c{i}","steps":len(p.transitions),
                           "cost":sum(x.planning_cost for x in p.transitions)}
                          for i,p in enumerate(candidates)]}
        allowed = {c["id"] for c in data["choices"]}
        try:
            selected=self._choose(data, cancelled)
            if type(selected)!=str or selected not in allowed:
                raise ValueError("invalid decision")
            return finish(base if self.shadow else candidates[int(selected[1:])],
                          "neural_shadow" if self.shadow else "neural",len(candidates),selected_index=int(selected[1:]))
        except Exception:
            return finish(base,"symbolic",len(candidates),True)

class JsonChoice:
    def __init__(self, model): self.model=model
    def __call__(self, data):
        ids=[c["id"] for c in data["choices"]]
        schema={"type":"object","properties":{"choice":{"enum":ids}},"required":["choice"],"additionalProperties":False}
        raw=self.model("Choose the lowest cost then fewest steps; return a single allowed choice. No tools.",
                       json.dumps(data,ensure_ascii=False),schema)
        obj=json.loads(raw)
        if type(obj)!=dict or set(obj)!={"choice"} or obj["choice"] not in ids:
            raise ValueError("invalid model choice")
        return obj["choice"]
