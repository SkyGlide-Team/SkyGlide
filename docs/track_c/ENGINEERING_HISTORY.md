> **Historical archive — not the current integration contract.** Read [the live Track C README](../../README_Track_C.md) first. Older interfaces and relative paths below reflect their original checkpoint (from repository root) and may be superseded by v0.3.

# SkyGlide — Track C: Symbolic World Model & Adaptive Intelligence

Implementation checkpoints for the internal symbolic reasoning and adaptive execution core. It
does not modify the shared wire schemas, A's runtime, B's skill library, or D's
interaction layer. The agreed example JSON is accepted as input by an adapter.

## Run

Use Python 3.11+ and Pydantic 2.x (match the shared project environment).
From this directory:

```bash
python -m pip install 'pydantic>=2,<3'
python -m unittest discover -s tests/track_c -v
```

## Components

- `models.py`: internal state, predicates, actions, transitions, provenance, and plan status.
- `world_state.py`: validates sanitized observation and evidence references, excludes inferred facts from trusted planning.
- `skill_adapter.py`: compiles structured Skill input into candidate operators.
- `knowledge_store.py`: local SQLite transition history, explicit evidence review and revision control.
- `planner.py`: bounded state-space search using only approved operators; predictions do not mutate actual state.
- `verification.py`: checks expected effects against a newer actual same-window observation.
- `learning.py`: proposes transition hypotheses from allowlisted observed state changes.
- `intent_adapter.py`: reads the control fields of the shared draft IntentUpdate and applies typed goal deltas.
- `goal_grounding.py`: constrains semantic intent resolution to approved goal facts/values via an injected model adapter.
- `adaptive.py`: task lifecycle, intent/plan revisions, input epochs, observation tokens, single-action dispatch leases, replanning and post-action verification.

## Integration

1. A provides a sanitized Observation. A *does not* have to output semantic facts yet.
   C's state-grounding adapter must populate EvidenceFact from reliable UI evidence (model
   hypotheses are inferred, not trusted). The current build accepts grounded facts as an
   explicit argument; real visual grounding is not yet implemented.
2. B provides the agreed Skill JSON. This draft supports primitive typed predicates and
   concrete effects. Optional parameter references used by the tests are a proposed
   extension; confirm with B. Explicit step dependencies must be represented by
   preconditions before compiling. Never interpret free text as executable code.
3. C compiles candidate knowledge; persistence requires the caller's informed data
   policy approval. A trusted review operation supplies explicit reviewer/evidence to
   promote an operator version (review logic/UI and authentication are not built here).
4. The planner returns a predicted sequence. In the integrated product, only the next
   freshly grounded, authorized action is sent to A. After the action, C must observe
   and verify again; a predicted goal is NOT task success.
5. D calls the input gate immediately at voice/text input onset. C resolves the intent,
   applies the update, invalidates old proposals, and waits for a new observation.
   A must invoke the single-action dispatch gate and return independently observed
   results. See the integration guide below.

## Privacy boundary

This core does not capture screenshots, transmit data, or log raw recordings. It
assumes that A/D supply sanitized observations and that B supplies privacy-reviewed
skill content. SQLite stores structured operator content, which may itself be sensitive;
the caller must apply value-level minimization/approval, access control, and deletion
policy before calling add_candidate. A flag alone is not proof of sanitization or data
authorization. Do not put production values in tests, Git, or example knowledge.
Learned hypotheses cannot be used as approved operators without review. No automatic
causal claim is made from a single before/after pair.

## Tests

Synthetic fixtures are deliberately isolated in `tests/track_c`; they are not a
computer-use benchmark or real model evaluation. They check planner logic, unknown
facts, approved knowledge only, reuse of finished work, scope isolation, persistence,
Arabic parameter preservation, observed verification, mid-execution changes,
late model responses, concurrent search cancellation, stale captures, action/result
identity, bounded grounding and failed-action review. The grounding tests use a
fake structured-output model, so they do NOT measure understanding of Arabic.

## Merge plan

This checkpoint is isolated in `track-c/intelligence`. Review the shared contracts
and integration adapters with the team before merging. The A, B and D runtime
components have not been integrated or tested end to end.

## Adaptive execution: integration guide

### Architectural ownership

| Track | Must provide to C | C returns |
|---|---|---|
| A — runtime | Sanitized observation, grounded facts/evidence or UI metadata, same-window settled action outcome; trusted start callback | Next semantic action lease, task status and revisions |
| B — skills | Versioned skill with grounded preconditions/effects and reviewed operator evidence | Candidate/approved symbolic transitions and available goal catalog |
| D — interaction | Immediate input-start signal; finalized IntentUpdate; sanitized semantic payload from Arabic/English/video/audio grounding | Interpreted goal, clarification, current status |
| Shared privacy | Input and persistence authorization, scoped execution policy and user approval | Proposal and state metadata; C does not grant execution permission |

No additional cross-team wire fields are required by this checkpoint. The internal
`ActionLease`, `GoalDelta`, and `TaskSnapshot` are NOT new shared schemas.
The adapter follows the recovered v0.1 draft field names
(`intent_id`, `task_id`, `update_type`, `base_intent_revision`); verify
with D against the actual shared file before final integration.

### Wiring order

1. Construct one `AdaptiveEngine` per task and approved application/account/window scope.
   Supply a callable returning current approved operators, not a permanent snapshot of retired
   knowledge. For cross-thread access, use a thread-safe provider or a separate SQLite
   connection per caller. Do not share a default SQLite connection across threads.
2. On the actual input start (not the end of ASR), call `epoch = engine.begin_input()`.
   Pause scheduling immediately. Retain that token with the async grounding request.
   Emergency stop calls `engine.emergency_stop()` directly; A also requests cancellation
   of any in-flight action if supported. Already externalized effects cannot be undone.
3. Read the finalized team's intent via `parse_intent_update(payload)`. For cancel/pause/resume,
   call `engine.apply_intent(event, input_epoch=epoch)` directly. For new/modify/replace/clarify,
   resolve the goal as below. Use the latest snapshot revision when constructing an event.
4. For a valid resolution, call
   `engine.apply_intent(event, input_epoch=epoch, resolution=result.delta)`.
   If it returns False or resolution requests clarification, show the question or error
   and keep the execution gate closed. Re-ask through a new input event. Goals are patched
   by fact key for modify/clarify; replacement resets the goal. Blocked user targets persist
   for this task; the independent enterprise policy is never weakened.
5. Get `capture_token = engine.observation_token()` **before** capturing a fresh permitted
   frame and grounding facts. Build a WorldState via `build_world_state`, then call
   `engine.observe(world, capture_token=capture_token)`. A stale token/window is rejected.
   All observations in a task need a consistent monotonic timestamp source. Gate timestamps
   do not prove a frame is live: A must not reuse buffered old evidence.
6. `lease = engine.next_action()` returns only the next proposal, or None.
   A grounds its semantic target against that observation; maps the action to the shared
   Action fields (`action_id`, `task_id`, `intent_revision`, `plan_revision`,
   `observation_id`, `action_type`, `target`, `parameters`, `expected_effects`);
   policy/approval fields belong to the actual runtime. Collect approvals outside the lock
   and revalidate them against the exact lease at action start.
7. Dispatch **only** through
   `engine.dispatch(lease, start_authorized=runtime_start)`. The callback must recheck
   focus/window, observation freshness, grounding, privacy, action permission, exact
   approval and start one action before returning. It may return False only if no action
   has started. It must be fast, synchronous and non-reentrant, NOT a queued action,
   long model call or entire multi-step task. An already started action may finish after
   a user interrupt; the shared gate prevents subsequent stale starts after input is accepted.
8. After that specific action has settled and A has captured new evidence, call
   `engine.finish_action(action_id=..., intent_revision=..., plan_revision=...,
   status=..., after=world)`. Map the team's actual ActionResult status to
   completed/failed/cancelled. Echo the action's original revisions, not the latest revisions.
   The engine verifies independent observed effects, not the runtime success flag. An
   old-intent outcome never restores the old plan. If the action is ambiguous/failed, the
   engine waits for trusted reconciliation and `acknowledge_review()` before further planning.
   No automatic rollback or replay of uncertain side effects.
9. Plan again from current observed facts. Only goal satisfaction in actual observed
   state can succeed. Facts that represent an exported/sent artifact must describe
   the relevant output, parameters and provenance rather than a generic success flag.

### Model boundary (D and C)

```python
from intelligence import parse_intent_update, ground_intent

# epoch = engine.begin_input()  # called earlier, on input onset
event = parse_intent_update(payload)

result = ground_intent(
    event,
    sanitized_payload={
        "goal": payload["goal"],
        "parameters": payload.get("parameters", {}),
        "references": payload.get("references", []),
        "language": payload["language"],
    },
    current_goals=engine.snapshot().goals,
    operators=approved_operators(),
    application="Reports",
    scope_id=authorized_scope,
    generate_json=local_llm_generate_json,  # supplied by D/shared model provider
    approved_for_model=privacy_decision,
)
if result.status == "resolved":
    accepted = engine.apply_intent(event, input_epoch=epoch, resolution=result.delta)
else:
    # Display result.question; old plan stays invalid.
    pass
```

`local_llm_generate_json(system_prompt, user_json, response_schema) -> str`
is a narrow injectable interface. This avoids binding C to a particular GPU,
Qwen version or hosted API. The model receives only approved structured
semantic input, not raw audio/video or the unfiltered screen. Integration
must supply a real local model and privacy decisions. The catalog is derived
from approved operator effects; novel parameter values need approved,
parameterized skills from B and cannot be hallucinated into existence.
Typed validation does not prove the user's meaning was correctly understood.
Do not treat model confidence as a permission or as a substitute for user confirmation.

### Definition of done for integration

- User changes "صدّر CSV" to "لا خله PDF" after a verified refresh;
  the old export is rejected and the refresh is not repeated.
- An input during model inference invalidates its late response;
  an input during action execution waits for the observed outcome.
- An ambiguous change keeps the gate closed until clarification.
- Stale observation/action/approval identifiers cannot trigger a click.
- A cancels subsequent work even if one action has already begun.
- Actual Arabic and English model inference, actual desktop control on both
  operating systems, policy integration, and benchmark comparison remain
  separate acceptance tests with A/B/D. These have not yet been run.

### Limitations

This core is scoped to one application/window per task and grounded finite
symbolic goals; cross-window navigation and automatically recovering lost
runtime results require further integration. Goal constraints beyond blocked
semantic targets and approved transitions must be enforced by the shared
policy layer. The controller does not train weights or autonomously approve
new transition hypotheses, and cannot interrupt an external action that
has already started. No comparison to SkyDive is claimed.

## Checkpoint 3 — Shared Brain & Continual Symbolic Learning

### Composition root (recommended for the team)

Instead of four independent agents, use a single `SkyGlideBrain` object in
the desktop application's backend. It owns one scoped local knowledge DB,
one shared model-provider interface, and one adaptive controller per task.
The same window cannot be scheduled by two brain sessions in the same process.
A still owns desktop capture, grounding and physical execution, B owns
demonstration/skill extraction, D owns multimodal input/interaction. C owns
task state, decisions, planning, learning and verification.

```python
from intelligence import SkyGlideBrain, LocalChatModel

# Replace YOUR_LOADED_MODEL_ID with the exact configured model ID.
# Use an already-running approved loopback inference server, not a cloud API.
model = LocalChatModel("http://127.0.0.1:8000/v1", "YOUR_LOADED_MODEL_ID")
brain = SkyGlideBrain("private_world.sqlite", generate_json=model)
task = brain.create_task(task_id="unique-task", application="Reports",
                         scope_id="authorized-account-and-app", window_id="runtime-window-id")

# A captures/grounds, B supplies versioned skill candidates, D sends intents.
# task.begin_input() -> task.submit_intent(...) -> task.observe(...)
# -> task.next_action() -> task.dispatch(...) -> task.finish_action(...)
# C only proposes actions; runtime independently checks permissions.
```

Use task methods rather than bypassing the facade and running an independent
planner or queue in A/D. `brain.release_task(task_id)` closes the session and
rejects release until the in-flight action settles. Persist a final task
snapshot in the application's own task history before release. The window
registry is process-local; the desktop app must enforce single backend
ownership of the real desktop across processes. Local file permissions,
private database directory and retention/deletion controls belong to the app.
Do not commit the SQLite DB, model secrets, or user recordings.

### Continual symbolic learning

1. From a completed, settled action, use allowlisted independently observed
   before/after facts plus the semantic action to form a context fingerprint.
   Unknown/inferred facts are ignored, not treated as negative evidence.
2. Record evidence once per action and per window observation pair; replays
   do not increase support. No-change attempts count as possible counterevidence
   in the same represented context.
3. Two consistent distinct recorded attempts (minimum engineering threshold,
   **not** statistical confidence or proof of causality) with no contradiction
   can yield a candidate. Stable identity excludes observation IDs.
4. `brain.materialize_learning(pattern_id, approved_for_storage=True)` saves that
   candidate. It is NOT executable yet. A trusted reviewer explicitly approves
   the transition with actual supporting evidence via `brain.review_knowledge`.
5. Future tasks retrieve approved rules from the same DB. A contradictory
   observed outcome suspends the affected **experience-derived** rule from
   the active planner without erasing prior evidence or approving a replacement.
   Resolve the context/evidence conflict with review. Existing demonstration
   rules from B retain their separately reviewed lifecycle.

Call `task.finish_action(..., approved_for_learning_storage=True,
learnable_facts=frozenset({"report.status"}), context_facts=frozenset(...))`
only for privacy-approved, independently grounded values. Learning is
opt-in; its failure is reported separately from action settlement, avoiding
a duplicate action retry. The shared policy must authorize both selected
fact values and action arguments (not merely the field names). A task can
learn from a completed action with a mismatched predicted result, but its
controller still requires a trusted review before executing further actions.
This is a continual update of symbolic knowledge, not retraining Qwen weights.
Distinct recordings can still be correlated; the candidate threshold is
conservative and should be evaluated with real tasks and context variations.

### Run the real-model intent regression independently

No teammate's runtime code is needed for the following evaluation. Start an
approved local Qwen-compatible chat server on your Mac or remote GPU host and
run the command on that host (or securely forward its port to loopback). Use the
actual model identifier configured in the server; this repo does not download
models or provision GPUs.

```bash
python -m evaluation.track_c.eval_intent \
  --base-url http://127.0.0.1:8000/v1 \
  --model YOUR_LOADED_MODEL_ID \
  --output intent_eval_results.json
```

The adapter enforces loopback URLs, disables proxies and redirects, and
never falls back to cloud. JSON response mode is requested; if the installed
backend only supports prompted JSON, use `--plain-prompt` and record that setting.
Use a private trusted inference server (loopback does not prove offline storage
or telemetry behavior). The tests use synthetic inputs only.

The suite has 16 synthetic text cases (10 Saudi Arabic/code-switching, 6 English),
including task changes, constraints, ambiguity and unsupported goals.
It reports exact **pipeline** intent-match accuracy by language, error counts,
and mean model-plus-grounding latency. It assesses the whole bounded grounding
pipeline, not uncensored model-only accuracy. These known regression cases
must not be reused as an unseen test after prompt tuning; build held-out cases
and an agreed baseline for capstone evaluation. No audio/video or real desktop
inference is assessed by this command. Actual model results are not claimed
until it has been run against loaded weights.

## Checkpoint 4 — actual team IntentUpdate v0.3 & Qwen evaluation

The attached file is Track **D**'s `intent_catalog.json`, catalog v1.0, team
schema 0.3, not B's video-derived Skill definitions. Exact unedited snapshot
in `evaluation/track_c/fixtures/intent_catalog.v1.json` (SHA-256:
`1c9bc42546fbe60e2d552e097da2786ec5c1c9118f3e5c53336039fb06a07dc4`).
Canonical ownership remains with the team. It defines 20 intents, including
three browser fixture adapters, and explicitly sets `live_execution: false`.
The other adapters are pending or blocked. No schema or skill was silently
invented from catalog labels.

**New integration:** `Catalog` / `validate_update` validate version, session,
skill ID, exact named parameters, slot-reference shape, language, timestamp,
fixture/confirmation policy. The received `new` maps to the existing internal
`new_task`, and modify/cancel retain revisions. Non-null references require the
team's actual reference schema; the current examples only define null. The
slot format prefix is not proof of ownership; D's local slot authority must
verify task/session ownership. Cancellation of a task uses the existing
controller stop gate; D must close/revoke its slot vault after the action
settles. No raw input belongs in C.

`CatalogSession` connects a TaskBrain to this contract. It rejects real
desktop dispatch with this fixture-only catalog, rejects blocked/pending
skills, and requires a real B skill binding and approved scoped transition
templates before proposing anything. `resolve_binding(event, reviewed_ops)`
returns the reviewed success predicate template, not generated actions.
The internal placeholder `$slot.<parameter>` binds in memory to a D-owned
opaque reference. Every required parameter must occur in success predicates
and reviewed operators. The concrete bound operators are task-local and
rechecked against the approved template revision at dispatch; only that skill
is eligible. No task slot refs are persisted as experience knowledge; this
requires a later reviewed generalization/redaction adapter. The integration
fixture tests are software tests, not claims of a real video-extracted skill.

**Needed from B/A:** the actual versioned Skill JSON for the browser workflows
with action semantics, required parameters, conditions, effects, and evidence
from demonstrations. A must provide the real sandbox adapter, slot resolution
at authorized action start, observations and verified outcome. A production
catalog and approved live runtime policy are separate requirements. Until
then C returns binding_missing rather than inventing success conditions.

### Full model run (Colab T4 or local Mac server)

Open `notebooks/Track_C_Qwen_Catalog_T4.ipynb` in Colab. The notebook includes
the exact catalog snapshot and evaluation implementation so no private GitHub
token is needed. Select T4 GPU, run all cells; default is actual
`Qwen/Qwen3-VL-4B-Instruct` with 4-bit NF4 and fp16 compute on CUDA.
Set LOAD_4BIT=False for an FP16 run if memory allows; use a new results file
for comparisons. The model code follows the official
[Qwen model card](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct).
No fake response path or silent cloud fallback. Use fictional data ONLY on
Colab; production privacy is not established by a Colab run.

The full suite has 122 cases: 100 independently authored paraphrases (all
20 skills across all five catalog language styles), 12 ambiguity/unsupported
cases, and 10 modification/cancellation cases. The same model runs two prompt
configurations (244 real generation calls) by default. Both see the same
skill IDs/parameters; the enhanced prompt includes contract semantics and
term variants. Exact match checks skill, update type and literal parameters;
valid resolved output is converted to opaque fixture slots and passed to
the real v0.3 validator. Reports include per-language, per-scenario exact
accuracy, parameter accuracy, clarification behavior, unsafe resolutions,
policy routing, latency and model/GPU metadata. Checkpoint after each case;
the report records planned/completed calls. No SkyDive baseline is claimed.
Use separate unseen human-authored cases for final generalization evaluation.

Mac: with the actual compatible local Qwen model already running, run
```bash
python -m evaluation.track_c.eval_catalog_qwen --backend local \
  --base-url http://127.0.0.1:8000/v1 --model YOUR_LOADED_MODEL_ID \
  --output catalog_mac_results.json
```
or for an approved CUDA GPU:
```bash
python -m evaluation.track_c.eval_catalog_qwen --backend cuda --4bit \
  --output catalog_t4_results.json
```
For a full run omit --limit. Model inference results are only valid once an
actual runtime executes successfully. These are synthetic text prompts,
not measured desktop, video or speech success.

## v0.3 runtime integration — adaptive symbolic execution

This update adds an actual in-process runtime boundary, not a second scheduler.
The existing `SkyGlideBrain`, `TaskBrain`, `AdaptiveEngine` and SQLite knowledge
store remain the composition root. `WireSession` bridges the exact team
messages; `RuntimeDriver` allows the app worker to advance capture, planning,
authorization and reconciliation without an autonomous action queue.

### Engineering rationale

- [Computer-Using World Model](https://arxiv.org/abs/2602.17365) predicts UI
  changes to compare candidate operations before real execution. We implement
  **symbolic** counterfactual consequences, not its neural screenshot synthesis.
- [Agent S](https://arxiv.org/abs/2410.08164) separates task/subtask experience
  from GUI grounding and uses feedback. Here B supplies reviewed skill
  operators, A supplies fresh current evidence, and C performs bounded search.
- [NeoCognition, Continual learning is world modeling](https://neocognition.io/blog/continual-learning-is-world-modeling)
  motivates consolidating experience into reusable symbolic knowledge. We use
  explicit, auditable rule learning and contradiction suspension, not their
  proprietary/experimental training system.
- [Inkling 2 Mini](https://thinkingmachines.ai/news/inkling-2-mini/) uses a
  looped Transformer; that is a different mechanism. We have not reproduced or
  benchmarked it. Repeated planning/verification here is not a looped neural
  model.

### Run

```sh
python -m pip install 'pydantic>=2,<3' 'jsonschema>=4,<5'
python -m unittest discover -s tests/track_c -q
python -m evaluation.track_c.eval_wire_scenarios --repetitions 10 --output wire_eval.json
```

The copies under `tests/track_c/fixtures` are **unchanged B-kit snapshots for
verification**, not the source of truth for a production release. The v0.3
schema snapshot SHA256 is
`d0a8bebaa011394b46723b0aa2c1ef10feb678ea9afed8bc5416eb68077ce915`.
Pass the team's actual contract path at composition time to `WireContract`;
pin its digest after the team approves that version. Never silently broaden a
wire vocabulary. In particular, v0.3 has fixed skill IDs and exact sequences;
our internal general planner supports arbitrary reviewed operators, but
new learned skill IDs/alternative operations require a team-approved extension
of the shared wire format and A semantic grounding.

### Host integration surface

1. A/D supply a scoped task, approved window, policy, trusted observation
   authority, slot ownership and independent approval authority.
2. B returns reviewed Skill metadata plus independent demonstration/review
   evidence. `SkillProfile(contract, skill, scope_id=...)` compiles candidate
   symbolic transitions. `profile.register(brain, storage_authorized=...,
   reviewer=..., review_refs=..., review_authority=...)` must check the actual
   approved skill digest and review evidence. A model's reviewed flag does not
   grant trust. Do not pass a trivial always-true callback outside tests.
3. Instantiate `WireSession` with the shared TaskBrain, validated D catalog,
   profile, session/window IDs, and trusted authorities. It pins exact skill
   version/approved operators. It refuses non-browser skills in this profile.
4. D calls `begin_input()` immediately at user input onset, not after model
   inference; then `submit_intent(payload, input_epoch=...)`. Non-null
   observation references must match a recent trusted view; non-null element
   references require an additional semantic authority from D. Modify carries
   all parameters, opaque slot references only. Cancel must contain no slots.
5. A captures using `capture_token()` before the fresh approved-window
   observation, then `observe(observation, capture_token=...)`. The frame may
   come from A's live stream. Strict message identities and same-second logical
   ordering are enforced separately from physical time and expiry.
6. `propose()` chooses one step by cost-aware symbolic planning over observed
   facts. `approve(decision)` accepts the matching authenticated, unexpired
   per-action consent. `dispatch(proposal, authorize_and_start=...)` shares the
   controller's atomic action gate. A must re-check current window, target,
   grounding, slot ownership, privacy and actual policy, then start one
   action immediately (no independently executable queue). Approval is never
   inferred from a skill or from similarity.
7. A calls `settle(result, after)` with matching action/revisions and an
   independently trusted fresh Observation, even if the attempt failed or was
   superseded. A late result reconciles a side effect but never restores the
   old intent. The session never assumes that cancelling can undo a committed
   action. `state()` returns the team TaskState; `snapshot()` gives more
   detailed C statuses including needs_review/no_plan. `RuntimeDriver.tick()`
   offers the capture/start/poll hooks; user approvals remain explicit.
8. Optional learning storage records only reviewed **template revision**
   feedback, verified/mismatch labels, and pseudonymous action identity.
   Contradictions suspend that version; they do not automatically invent,
   activate or persist a new rule or raw slots. Independent explicit review
   can create a new revision. Existing generic experience learning keeps its
   separate scoped, reviewed candidate publication path.

### A/D requirements and actual contract gaps

- A must provide current facts for active dialog type and every value to be
  committed (exact final name and URL where applicable); missing facts are
  UNKNOWN, not false and not remembered as currently true. Several kit
  rehearsal observations only provide the most recent effect, so they are
  insufficient for this more conservative runtime. Obtain fresh complete
  observations before commit; do not fill these facts from planner predictions.
- Target IDs must describe a unique enabled semantic control in the correct
  window and dialog, with input/approval freshness. The grounding confidence
  threshold is a conservative configured default (0.8), not a calibrated
  probability. Physical action/start authority must enforce actual UI identity.
- D must authenticate consent, maintain task-local stable opaque slot identity
  (including evidence comparison against old handles without allowing old
  handles to execute), signal input onset, and coordinate secure slot decoding
  with A. The wire format has no execution-release token; in-process callback
  is a proposed local integration boundary, not a cross-process security
  protocol. Agree authenticated IPC if runtime is separated.
- C plan revisions reflect actual plan changes, not just intent count. The
  kit trace validator requires fixed, sequential indices and plan revision
  equal to intent revision and is specific to its scripted rehearsal. Our
  proposals obey the **message schema** but a genuine adaptive execution
  cannot in general reproduce its predefined trace. Coordinate shared trace
  validator extension rather than faking step counters.
- v0.3 catalog explicitly has live_execution=false. RuntimeDriver is usable
  with a disposable sandbox adapter; it intentionally does not enable live
  enterprise desktop execution until A/D policy and auth are agreed/tested.
- No desktop app, video extraction, ASR or foundation model inference executes
  in these tests. The runner here lacks a functioning Chromium binary; real
  A + D + B integration is the next release gate, not an assumed success.

### Evaluation and release gate

The stateful software suite uses the same independent environment and exact
artifact oracle for the adaptive and fixed-order policies, across 10 initial
state families x 10 value variations (seed 20261223). This deliberately stresses
already-open and partially-filled dialogs, not a representative OSWorld or
SkyDive dataset. The safe fixed-order baseline stops when its initial expected
control/precondition is absent; it is **not** Agent S, B's planner, or SkyDive.
Measured local results:
- adaptive: 100/100 correct artifacts, 0 incorrect commits, 2.5 mean actions
  across its successful runs;
- fixed order: 20/100 correct artifacts, 0 incorrect commits, 4.5 mean actions
  across its successful runs;
- paired common-success cases: 20, 90 actions each (no improvement on the fresh
  starting state); different successful subsets must not be compared as
  speed gains. The nominal scenario suite deliberately uses 80% partial starts.
- unit tests cover stale consent/capture, cancellation mid-flight, uncertainty,
  stale references, ambiguous controls, same-second captures, incomplete
  pre-commit evidence, explicit review, exact slot correction, template
  isolation, and contradiction suspension.

For actual product evaluation, `evaluation/track_c/runtime_metrics.py` accepts
**independent real artifact oracle** records from A/D integration; count unknown
or false completion as failure, and require verified lack of forbidden effect
for stop cases. Record runtime/platform/evidence tier separately. Freeze
unseen tasks and demonstrations; run matched options with equal model/action
budgets, baseline and C, both Windows/macOS, Arabic/Saudi/mixed/English.
Require correct independent outcome, zero stale/unauthorized starts on known
adversarial cases, exact changed value, verified cancellation, latency p50/p95,
and action count. Never publish the software-test percentages as desktop
accuracy, benchmark parity, or security certification.
