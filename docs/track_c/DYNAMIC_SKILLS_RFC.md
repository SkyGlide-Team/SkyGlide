# RFC C-001 — Dynamic Skill contract (proposed, NOT adopted)

**Status:** proposed for A/B/C/D review • 2026-12-23  
**Scope:** allow learning and safely executing a skill that was not pre-enumerated when the product was built. Preserve v0.3 compatibility while the team completes integration. No canonical contract, other branch, permission policy or live-execution setting has been changed.

## Why now

The received B Integration Kit v0.4 contains team schema v0.3. In `definitions.Skill`, the `skill_id` enum is limited to four IDs and each ID has a constant sequence in `allOf`. `x-operation-plans` is fixed; `skyglide_contracts.py:from_notebook` selects `PLANS[sid]`. D's catalog has 20 static intents, three browser fixture adapters, `live_execution:false`. C's `WireSession` pins one supported browser skill. These are useful controlled integration boundaries, not proof of learning an unknown task from video.

**Proposal:** dynamically *register and review* skills, while keeping a closed action vocabulary, app-level capabilities and strict authorization, fresh observation, independent verification and scope boundaries. New user skills must NOT add unrestricted shell/function calls or grant permissions. The initial runtime need only support a small real set of primitives; unseen skills composed of supported primitives are the target, not arbitrary unsupported apps.

## Decide together: minimum exchange

| Owner | Change proposed | Retain unchanged |
|---|---|---|
| B | Dynamic skill ID + revision, demonstrated goal/aliases (Arabic/English), typed inputs, structured conditions/transitions and evidence; candidate by default | B owns video capture/induction and evidence, existing v0.3 fixtures |
| A | Resolve reviewed semantic selectors against a live permitted window (role/name/context or verified visual grounding); expose actual supported primitives, predicates and observations | A owns capture, permissions at execution time, single action, result/stop |
| C | Validate & compile registration against agreed capabilities, use reviewed operators only, plan over current facts including unknown state, pin revision per task, reconcile result | Existing planner, Brain, verification and v0.3 adapter |
| D | Resolve intention to a **registered reviewed** skill/version, using user phrasing and authorized opaque inputs; dynamic registry lookup | Immediate input onset, privacy, consent, Opaque slot authority, stop |
| All | Agree naming, compatibility, trace version, review authority and actual app capabilities | No production enablement on fixture flags alone |

## Proposed internal representation (for discussion; not a full shared wire envelope)

A discovered skill is a versioned task goal plus operators. Each operator has observable preconditions, an allowed action and semantic target, expected observable effects, optional prediction-only effects/cost and evidence. A stage is not a mandatory index in a script. Plan can skip an already satisfied condition, select reviewed alternatives or stop if a necessary predicate is unknown. An inferred or predicted effect is not a verified fact. This is an example of **shape**, not learned evidence, actual model output or a live capability.

```json
{
  "skill_id": "reports.export_csv",
  "version": 1,
  "application": "reports",
  "aliases": ["صدّر التقرير", "export report"],
  "parameters": [{"name": "report_name", "type": "string", "required": true}],
  "goal": [{"fact": "artifact.csv_verified", "operator": "equals", "value": true}],
  "operators": [
    {
      "op_id": "open_export",
      "preconditions": [{"fact": "view.report_ready", "operator": "equals", "value": true}],
      "action": {"type": "click", "target": "report.export"},
      "expected_effects": [{"fact": "dialog.export_open", "value": true}],
      "invalidates": [],
      "evidence_refs": ["example_demonstration_segment"]
    }
  ],
  "review_status": "candidate"
}
```

The full skill must include enough reviewed operators for the goal; this deliberately abbreviated example is not executable and lacks the final export verification. Actual evidence must come from B and independent review. The selector and fact names must be resolvable by A in the allowed application; the runtime cannot infer authorization from names.

### Proposed constraints

- IDs are validated names, not arbitrary code. Per-app capability registry controls action types, target roles/selectors, parameter schema, supported observable predicates and allowed side effects. If no adapter supports them, return unavailable, not success.
- Parameters may occur as typed references in actions, predicate values or goal; use opaque task/session slots at execution. Persist only reviewed reusable templates + minimized provenance, never raw values from a user task. No model-supplied code, arbitrary URLs for inference or unrestricted tools.
- A review decision binds the exact canonical template digest, version, application, scope and evidence. Retire/suspend contradicted versions; review changes explicitly. A B-generated status alone does not grant execution.
- The canonical observation carries current evidence provenance and same-window identity; missing or masked facts are UNKNOWN. Select semantic targets on fresh approved frames, using AX/UIA metadata or validated grounding. If the same semantics resolve ambiguously, request clarification; never reuse stale pixel coordinates.
- Actions include task/action/observation, intent/plan, skill/version identities and approval/expiry. One authorized action at a time. D input onset revokes stale proposals/approvals; result from an already started action is reconciled with new evidence.
- Separate plan revision from intent revision; trace uses stable operation/attempt identity rather than assuming fixed step_index equals number completed. Do not alter existing v0.3 traces to make them pass by misreporting replan.
- Maintain v0.3 path for controlled initial integration. Team must decide the future schema version and migration mechanism before adopting new public messages; scope, review and runtime authorities remain mandatory.

## Questions that need an answer NOW (not after all tracks finish)

1. **B:** Can extraction produce candidate goal/operators/conditions using evidence from a previously unseen demonstration rather than only select a known plan? Share actual example + function signature.
2. **A:** What actual primitive actions, semantic targets and observed predicates are available on the first macOS/Windows runtime? How do we confirm independently a real artifact, not simply a returned success flag?
3. **D:** Can IntentUpdate bind a dynamically retrieved reviewed skill and maintain opaque parameter references across corrections, and where does authenticated policy/approval get enforced?
4. **C:** Will compiled candidates remain inert until review, current capabilities and scope are checked? How are conflicting effects, missing facts, outdated skill revisions and stale actions rejected?
5. **All:** Which repo path owns canonical schema, test vector and version? Agree on exact names together. Until approved, no track should use the sample as a production requirement.

## Acceptance (real integration gate)

- B demonstrates a skill not in the four v0.3 IDs; the skill was not manually scripted ahead of extraction. B supplies reviewed templates/evidence and D identifies it using new Arabic and English instructions.
- A has a real permitted application adapter supporting its actions and predicates. C can register the reviewed version independently of fixed IDs, plan over fresh facts and use its actions only through the authorization gate.
- A supplies real observations and independently checks expected final artifact. Re-run with changed inputs/starting state/layout, and a mid-run correction. No new stale actions, uncertain effects reconciled, no sensitive data in persistent knowledge.
- Compare with and without the symbolic component using the same model/runtime, tasks and budget; separately measure induction and language quality. Passing a schema unit test is NOT end-to-end success.

**Immediate parallel work:** first real desktop slice from A; real Qwen inference using non-sensitive data on approved hardware; actual extracted Skill from B; final-language IntentUpdate plus secure slot/approval service from D. C can integrate these as soon as first outputs arrive. Adopt this RFC only after agreement, with a new implementation and tests specific to that agreed contract.


<a id="internal-registry-implementation"></a>
## Internal registry implementation — available, not wired to production

The Brain now exposes `brain.dynamic_skills` ([implementation](../../intelligence/dynamic_registry.py)). This is a schema-neutral internal repository of normalized templates, **not** an adoption of the example JSON above and not a dispatcher.

- `SkillTemplate`: skill ID/version, scope/application, reusable aliases, typed parameter declarations, goal predicates, compiled **candidate** transitions; validates ownership, declared parameter uses, no prior task slot references in action/predicate values.
- `register(template, storage_authority=...)`: digest-addressed immutable version, persistent SQLite, candidate only. Idempotent same content; conflicting content at the same version rejected.
- `decide(..., digest=..., reviewer=..., decision=..., evidence_refs=..., review_authority=..., capability_authority=...)`: exact digest review, independent authority required, compare-and-set status, candidate → reviewed/rejected; reviewed → retired. No old version rollback or silent reactivation.
- `available(scope_id=..., application=..., capability_authority=...)`: latest reviewed release only, filtered by current capability checks, no fallback to older retired releases. This is a discovery snapshot, not consent; re-check revision/digest/current capabilities at binding and dispatch.
- No entry is inserted automatically into the active operator store; v0.3 cannot invoke this registry dynamically. The internal adapter now binds a reviewed registry entry to the existing Brain gate (see below); the shared wire mapping, actual authenticated review/policy, A grounding and D slot service remain integration dependencies. Do not implement a side scheduler.

Tests: [test_dynamic_registry.py](../../tests/track_c/test_dynamic_registry.py) uses actual SQLite persistence/reopen, new IDs, scoped discovery, retirement, rejection, revision conflicts and opaque parameter validation; inputs are authored test templates, NOT extracted videos. 6 new tests, 97 total passed on 2026-12-23. No model/desktop results claimed.

<a id="c-internal-dynamic-integration"></a>
## C internal dynamic integration — implemented 24 December

This is a **private C API**, not a change to team v0.3 or B's source schema.

| Producer / consumer | Input | Output / requirement |
|---|---|---|
| B → C | Unmodified research-04.1 candidate envelope from `novel_gateway.validate` and sanitized reviewed frame SHA-256 manifest | Candidate must remain execution_allowed=false; no unresolved uncertainty, unsupported action, or missing evidence |
| A + trusted reviewer → C | `CapabilityProfile` (actual app/scope, semantic targets, supported operations, observable facts and independent goal-verifier facts); `ReviewedMeaning` (bound candidate digest, complete annotated step preconditions/effects, initial facts, goal, evidence, ID/version/aliases) | Explicit verified semantics; no invention from free-text B effects. Mapping is reviewed once as skill knowledge, not per-case UI anchors. A must resolve target on each fresh actual observation. |
| C | `compile_research_candidate(payload, frame_hashes=..., meaning=..., capabilities=...)` | Inert `SkillTemplate`; verify types, action/observable permissions, evidence indices and symbolic goal reachability under the existing bounded planner. Refuses unsupported select, navigation links, and missing final effect. |
| C + trusted review | `brain.dynamic_skills.register(template, storage_authority=...)`, then `decide(...)` | Immutable exact digest; reviewed release discoverable through `available(...)`. Review and registration alone do not authorize desktop actions. |
| D → C | Known approved ID/version/digest from scoped discovery, authenticated internal IntentEvent, trusted typed opaque slot authority | `TaskBrain.submit_dynamic_intent(payload, input_epoch=..., skill_id=..., version=..., digest=..., slots=..., capability_authority=..., slot_authority=...)`. Full current parameters; preserve unchanged handles, reject no-op or abandoned handles; same skill/version per task. |
| C → A | Existing internal ActionLease via task.next_action / task.dispatch | Short authenticated immediate start callback; check runtime policy, window, fresh target and consent. Runtime must never enqueue later. Registry release, typed slots and capabilities rechecked; registry writer blocks start, not the input/stop loop. |
| A → C | Existing trusted WorldState / ActionResult reconciliation | Actual observed effect and independent goal, not simulated state. Input changes and cancellation still use existing controller. No persistence of opaque task values. |

C's conservative `matching_skills` returns all exact normalized Arabic/English aliases from a scoped reviewed registry snapshot; zero/multiple are clarification cases. D may supply semantic retrieval over the same authorized registry; not implemented as a new LLM in C. Actual voice, dialect accuracy, live UI grounding, age/freshness/approval and physical cancellation remain application responsibilities. Capabilities and slot callbacks must be short, local and non-reentrant; no remote inference during start. The internal API is not exposed via the v0.3 WireSession. No direct model-to-desktop action route.

**Tests:** [test_dynamic_skill_integration.py](../../tests/track_c/test_dynamic_skill_integration.py) — 20 authored software cases, same real C controller and persistent SQLite; all 133 C tests pass. This is not an extraction result or a desktop benchmark. A real B export is needed; research summaries/candidate hashes alone are insufficient. Compiler frame digests are references: trusted B/host must establish media provenance, privacy review and independent outcome meaning. An unsupported B step (e.g. research select) must be supported by A and agreed, not guessed. No production schema migration, A/B/D code updates, or new dependencies.
