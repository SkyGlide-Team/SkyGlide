# Track C — Event-driven Brain (increment 1)

**Status:** implemented in an isolated branch; software-tested on the existing
v0.3 fixture. Not a live desktop/voice/video/model benchmark. The frozen C
baseline remains commit `6c54f2c4320e87862792821fa24d9ede55d41e8a`.
No schema or A/B/D source changes. Keep the A/C acceptance handoff unchanged.

## Why

SkyGlide-Handbook1, pp. 1–3, 14–15 and 52 is consistent with this direction:
one authorized action, fresh evidence, bounded memory, local interruption,
and a replaceable planner. The handbook proposes comparing dedicated neural
choice models and advises against treating the heuristic shortcut as the
target decision engine. C retains that comparison as an open decision; a
deterministic instant route is only for proven unambiguous operations and
local controls. The neural/symbolic decision router and actual streaming
model adapter are subsequent increments, not implemented by this host.

## What this branch adds

| File | Purpose |
|---|---|
| `intelligence/event_host.py` | One worker drives the existing RuntimeDriver; waits on coalesced signals/settlement polling; control events go through the existing gate directly. |
| `intelligence/rolling_context.py` | Bounded, in-memory typed control/effect event metadata, filtered recall by revision; no raw inputs or storage. |
| `tests/track_c/test_event_host.py` | Real C controller + stateful software A substitute, threaded interruption and correction tests. |

The host never replaces the symbolic state, skill registry, planner, or
WireSession. Every native action still passes the single existing dispatch
gate and A's independent authorization. No speculative native actions.

## Integration — no new messages

| Track | Existing interface | C host entry point / behavior |
|---|---|---|
| A | RuntimePort.capture, authorize_and_start, poll_result, request_cancel when supported | Same RuntimeDriver adapter. Optional `notify_runtime_result()` wakes the worker; periodic settlement polling works without it. |
| B | Reviewed Skill, typed parameters, effects and version | Unchanged reviewed-skill binding and symbolic planner. No raw video goes into this host. |
| D | Trusted input onset, IntentUpdate (v0.3), ApprovalDecision, STOP | `begin_input()` before inference; pass its epoch to `submit_intent()`; `approve()` and `stop()`. |
| C | TaskState and approval proposal | `view()` for host UI feedback. Existing `WireSession.state()` stays available; view is not an authorization. |

Composition once the application owns its approved runtime/slot/policy:
```python
from intelligence.runtime_driver import RuntimeDriver
from intelligence.event_host import EventHost

# session and runtime are the team's existing trusted composition objects.
driver = RuntimeDriver(session, runtime)
host = EventHost(driver)
host.start()

# D's trusted callbacks, not model tool calls or web content:
epoch = host.begin_input()    # immediate, before ASR/model
# ... resolve local slots and the existing IntentUpdate schema ...
receipt = host.submit_intent(intent_update, input_epoch=epoch)
# D displays host.view().approval_proposal and obtains independent consent.
host.approve(approval_decision)
# STOP (local control), not queued behind inference:
host.stop()
# Shutdown returns False if an effect still requires reconciliation.
settled = host.close(timeout=2)
```

**Do not drive RuntimeDriver.tick/refresh from another worker** while EventHost
owns it. Use the existing A runtime affinity bridge if native APIs require a
specific thread. Callbacks for start/cancel must remain short and conform to
the port contract; the host's stop/close is not a hard real-time guarantee.
`request_refresh()` coalesces explicit trusted refresh requests, not every
frame. The approval wait is idle; old approvals still fail at WireSession.
A continuing native stream and cloud/audio consent remain A/D responsibilities.
The current v0.3 WireSession remains fixture-restricted: this branch does not
promote fixture catalog capabilities to production.

On ambiguous runtime failure, the host faults, closes the gate where possible
and never retries an action. If an effect is outstanding, the application must
keep its runtime/session and perform supervised reconciliation after the owner
worker has stopped; it must not start a new task on that window. A STOP/cancel
acknowledgement is not rollback. A committed effect must be observed and reported.

## Rolling Context scope and privacy

This is the first memory layer: a bounded chronological event projection,
not full semantic history or a neural KV cache. It stores only typed event
kinds, monotonic elapsed time, sequence, and snapshot revision counters at
report time. It never stores raw audio, frames, transcripts, slot refs,
action arguments, or model error text. Per-task in-memory only. Use
`recall(intent_revision=current_revision)` for current-intent recall;
older records may be inspected by the trusted host, never promoted to UI
facts. `clear()` discards retained metadata. No model context injection yet.

## Evidence and gates

Run from repository root:
```sh
python -m unittest discover -s tests/track_c -p test_event_host.py -v
python -m unittest discover -s tests/track_c -q
```

New cases: full 4-step software workflow with pre-save revision and exactly
one corrected artifact; no approval spin; STOP while capture blocked; STOP
while planning blocked; post-commit reconciliation; runtime refusal without
retry; capture fault without raw error retention; bounded revision-filtered
history. Repeated test suite is a concurrency smoke test, not proof of all
thread interleavings. The existing C tests and baseline are retained.

## Next, keep all changes inside C

1. Verify the current model benchmark on the frozen baseline.
2. Add a constrained decision interface (shadow neural ranking vs instant
   validated route vs existing symbolic search). Do not remove the baseline.
3. Extend the model adapter with bounded/cancellable SSE input/output handling;
   completed, validated proposals only, no token-by-token execution.
4. Compare host modes with identical models, tasks, timings, and A/D contracts.
   Measure actual input-onset-to-gate closure, stale action count, p50/p95
   settlement latency, model calls, verified success, and event backpressure.
5. Connect real A runtime, real D intent and real B reviewed skill. Then test
   desktop video/voice and Skydive-Arena. Do not claim streaming VLM perception
   from an event-driven host or SSE text alone.
