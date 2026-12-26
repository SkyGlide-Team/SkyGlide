# Decision routing

[Implementation](../../intelligence/decision_router.py) · [Regression tests](../../tests/track_c/test_router_streaming.py) · [Model evidence](../../evaluation/track_c/live/QUALIFICATION.md)

The base planner is deterministic. A host can opt into routing when it creates a brain. The database path should be private.

```python
from intelligence import SkyGlideBrain
from intelligence.decision_router import DecisionRouter

brain = SkyGlideBrain(
    "private.sqlite",
    decision_router_factory=lambda history: DecisionRouter(
        focus="search", history=history.decision_context
    ),
)
```

1. **Instant.** Within the depth and state limits, exactly one eligible operation must change state and achieve the entire goal. Eligibility requires reviewed status, application, scope and satisfied conditions.
2. **Symbolic.** Bounded uniform-cost search considers feasible effects and invalidations. With search focus, the router first selects operations relevant to the goal. Some hosts use the ordinary planner directly. Replan after observing each effect.
3. **Optional neural ranking.** With a configured chooser and multiple feasible alternatives, the router presents ordinal IDs, lengths and costs. Alternatives cannot exceed the symbolic cost. Invalid or late choices fall back to the baseline. Shadow mode records the selection while keeping the baseline.
4. **Optional recovery.** After no plan or budget exhaustion, a configured recovery adapter may request an inspection or a constrained route. When the search found no plan and a fresh read is available, only inspection is requested. Validate every step against current evidence. Reject invalid proposals. A model cannot authorize a start.

The host retains the task revision, observation and approval checks regardless of route. A stopped model request can still consume compute. The gate prevents stale output from starting an action. Streaming text transport and sampled visual hints are separate features.
