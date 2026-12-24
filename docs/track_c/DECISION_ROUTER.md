# Track C – event-driven decision routing
This is a backward-compatible opt-in layer. The default scheduler is still symbolic. No A/B/D paths or v0.3 schema fields changed.

## Composition
```python
from intelligence import SkyGlideBrain
from intelligence.decision_router import DecisionRouter, JsonChoice
from intelligence.streaming_model import StreamingChatModel
brain = SkyGlideBrain("private.sqlite", decision_router_factory=lambda history:
    DecisionRouter(history=history.decision_context))  # instant + symbolic, no network
# Optional local neural comparator:
# DecisionRouter(JsonChoice(local_model), history=history.decision_context, shadow=True)
```
EventHost shares the task's rolling history. Signal input onset and STOP through existing trusted APIs. Partial SSE outputs cannot be dispatched. Transport cancellation is cooperative between reads; the existing gate rejects stale output even if inference cannot be interrupted. History is bounded metadata, not verified state. Neural shadow choices are traced by ordinal; only approved same-scope feasible alternatives with no increase in symbolic cost are offered. A new observation and approval/revision checks remain mandatory. Neural ranking is not a substitute for actual intent understanding or a generic planner. The instant path handles one eligible operation whose expected effects directly satisfy the goal.

## B handoff
See integration/bc_handoff. Actual A capability manifest v1 supports Chrome create bookmark folder only. Internal dynamic candidate compilation now has a single compile-and-register API, but independent review/storage and capability authorities remain required. Dynamic novel skill binding works internally; WireSession still accepts the fixed v0.3 plans, not arbitrary research-04.1 skills. Do not label as native until a runtime and evidence mapping exist.

## Evidence and limits
Uploaded offload-v2 summary preserved verbatim as CSV. Qwen3.5-9B: 101/140 semantic, 27/40 Saudi, 19/28 task, 10 unsafe ambiguity resolutions; SenseNova-Loop-9B: 92/140, 26/40, 23/28, 4 unsafe ambiguity resolutions; Qwen3-VL-4B: 79/140, 19/40, 14/28, 9 unsafe ambiguity resolutions. Zero wrong commits for all in this software suite; this does not establish safety on desktop. Keep Qwen as provisional language model; SenseNova remains useful quality comparator. No model is production-certified. 
Handbook calls for shadow decisions using permitted options, explicit REPLAN/ASK/VERIFY and identical inputs. The fast-decision notebook uses authored folder-state cases with independent expected labels, an oracle-like deterministic policy (not a learned baseline), same inputs for Gemini Decision 2, Nemotron Decision 8B and Qwen. The actual router is separately exercised by software tests; the standalone benchmark is not an end-to-end speed test. 
Gemini: official guide https://codelabs.developers.google.com/getting-started-with-gemini-decisions-api ; opt-in cloud synthetic input only. Nemotron: https://docs.nvidia.com/nim/large-language-models/2.1.7/get-started/advanced/model-specific-deployment-considerations ; /v1/systemone not chat completions. BF16 requires Ampere+ and ~17 GB plus overhead: T4 unsupported, use approved compatible endpoint or skip. Qwen T4 uses prior pinned GGUF and runtime. No GPU/API/native desktop was executed here. No weights or cloud keys included.
