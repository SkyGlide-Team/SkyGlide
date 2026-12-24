# Interface contract book

[Existing v0.3 schema](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/skyglide/SkyGlide_Contracts_v0.3.json) · [Trace validator](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/skyglide/skyglide_contracts.py) · [Complete synthetic trace](examples/fixture_trace.json)

## Existing wire

Use the schema's required lists exactly. Omitted optional keys and nullable required keys have different meanings. Each link is a synthetic example from the pinned trace. `UIElement` is the nested `Element` type. A proposal becomes a wire `Action` only at trusted dispatch. Never send the proposed internal records below to a v0.3 receiver.

### [TaskState](examples/task_state.json) · C → D,B

Required · schema_version, message_type, session_id, timestamp, task_id, intent_revision, plan_revision, status, skill_id, skill_version, parameters, active_app, completed_steps, total_steps, success_conditions, pending_approval, last_observation_id. Optional · none. Publish monotonic revisions. Test out-of-order feedback.

### [ActionResult](examples/action_result.json) · A → C,B

Required · schema_version, message_type, session_id, timestamp, task_id, intent_revision, plan_revision, action_id, status, observation_before, observation_after, execution_time_ms, error_code. Optional · none. Match before and after IDs. Test missing post-commit evidence.

### [Observation](examples/observation.json) · A → B,C,D

Required · schema_version, message_type, session_id, timestamp, observation_id, active_app, window_id, screenshot_ref, screen_size, elements, facts, capture_scope, conditions. Optional · none. Reject stale scope, missing attestation or future timestamp. Test a moved window.

### [ApprovalDecision](examples/approval_decision.json) · D → C

Required · schema_version, message_type, session_id, timestamp, task_id, intent_revision, plan_revision, action_id, observation_id, approval_id, decision. Optional · none. Bind exact action to authenticated local grant. Test reused approval.

### [Action](examples/action.json) · C → A

Required · schema_version, message_type, session_id, timestamp, task_id, intent_revision, plan_revision, action_id, observation_id, skill_id, skill_version, step_index, window_id, target_element_id, op, action_type, parameters, key, expected_effect, requires_approval, approval_id, expires_at. Optional · none. Check exact target, revision and expiry. Test wrong window.

### [IntentUpdate](examples/intent_update.json) · D → C

Required · schema_version, message_type, session_id, timestamp, task_id, intent_id, update_type, base_intent_revision, source, language, skill_id, parameters, references, confidence. Optional · none. Reject stale base revisions or unowned slots. Test one corrected field.

### [Skill](examples/skill.json) · B → C

Required · schema_version, message_type, session_id, timestamp, skill_id, version, application, parameters, preconditions, steps, expected_effects, evidence, review_status. Optional · none. Reject unreviewed operations. Approval of a skill does not approve Save.

### [Demonstration](examples/demonstration.json) · A,D → B

Required · schema_version, message_type, session_id, timestamp, demonstration_id, application, video_ref, audio_ref, frame_count, mode, events, privacy_reviewed. Optional · none. Reject revoked consent. B must not open a missing clip.

### [UIElement](examples/ui_element.json) · A → B,C,D

Required · element_id, control_id, role, bbox, enabled, confidence. Optional · none. Nested Element in Observation. Duplicate name with different parent must stay ambiguous.

## Proposed internal records

These are illustrative **internal-1** DTOs. Each example is an independent test vector. The placeholder grants, digests, scores and durations cannot authorize real work. All keys shown are required. The only optional top-level key is `trace_ref` for a local redacted audit ID. Reject unknown fields and non-finite values. Carry session, task, endpoint identity and cancellation epoch in the trusted host context. Never accept these from an inference response.

### [VideoFrame](examples/video_frame.json) · A → A

Required · version_tag, stream_id, seq, buffer_ref, elapsed_ms. Local, zero-copy reference only. Expired buffer → drop. Simulate ring overwrite.

### [FrameMetadata](examples/frame_metadata.json) · A → B

Required · version_tag, seq, elapsed_ms, width, height, scale, origin. Local, exclude titles. Dimensions must be positive. Test monitor offset and 2x scale.

### [VideoStream](examples/video_stream.json) · D+A → A

Required · version_tag, stream_id, window_ref, consent_ref, fps, ring_ms. Device grant registry only. Revoke grant → close and purge. Reject a second window.

### [UserAction](examples/user_action.json) · A → B

Required · version_tag, elapsed_ms, role, verb, frame_ids. No literal keys or pointer trails. Missing temporal bracket → mark inferred. Test dropped sample.

### [SkillCandidate](examples/skill_candidate.json) · B → B+C

Required · version_tag, skill_id, version, goal, application, scope, method, parameters, preconditions, required_steps, optional_steps, effects, predicates, evidence, confidence, review_status, provenance, capabilities, recovery. Sanitized labels and evidence handles. Reject missing evidence or capabilities. Candidate is inert. Alter one step to invalidate digest.

### [SkillVersion](examples/skill_version.json) · B+reviewer → C

Required · version_tag, skill_id, version, digest, review_ref, status. Local review record. Resolve digest from trusted store. Tampering or revocation → quarantine.

### [SkillBinding](examples/skill_binding.json) · C → C+A

Required · version_tag, digest, scope, slots, intent_revision. Task-local slot references. Wrong slot owner or version → reject and ask.

### [WorldState](examples/world_state.json) · A+C → C

Required · version_tag, observation_id, known, unknown, predicted. Local facts only. Predicted values must not be used as observations. Test an unknown goal.

### [DecisionRequest](examples/decision_request.json) · C → model adapter

Required · version_tag, request_id, observation_id, intent_revision, plan_revision, options, facts, choice_map, deadline_ms. Local by default, approved minimized facts only. Budget begins at enqueue on the host clock. Drop a late response.

### [DecisionResponse](examples/decision_response.json) · model adapter → C

Required · version_tag, request_id, choice, confidence. No literal values. Match outstanding request exactly once. Unknown choice → hold. Score is illustrative.

### [ActionProposal](examples/action_proposal.json) · C → host

Required · version_tag, id, op, target_ref, observation_id, intent_revision, plan_revision, digest. Never send to native input directly. Missing current target → refresh. Test stale proposal.

### [ApprovalRequest](examples/approval_request.json) · C → D

Required · version_tag, id, action_id, window_ref, intent_revision, plan_revision, expires_in_ms. Trusted device UI. Timeout or changed window → deny. Require a new prompt after correction.

### [AuthorizedAction](examples/authorized_action.json) · host+C → A

Required · version_tag, action_id, approval_ref, session_ref, task_ref, observation_id, window_ref, intent_revision, plan_revision. Local capability handle only. Look up immutable full action and authority. Replay after consumption → reject.

### [VerificationResult](examples/verification_result.json) · A+C → C+D

Required · version_tag, action_id, status, evidence_refs, effect. Redacted evidence. Missing independent delta → unverified. Test a pre-existing name.

### [CancellationRequest](examples/cancellation_request.json) · D+C → A

Required · version_tag, action_id, session_ref, task_ref, window_ref, intent_revision, plan_revision, reason. Local priority control. Wrong identity → no-op. Post-commit → reconcile. Test both sides of commit.

### [ErrorEvent](examples/error_event.json) · A+B+C+D → host+D

Required · version_tag, code, retryable, requires_reconciliation. No exception text or user values. Uncertain effect → suppress retries. Reject unknown codes and secrets.

[Internal shape checks](examples/internal_shapes.json) constrain the outer structure only. Nested semantics, freshness, provenance and authorization require the independent host checks above. [Full candidate example](examples/skill_candidate.json) complements the fixed wire skill.

## Python boundary sketch

```python
from typing import Protocol, Literal
from dataclasses import dataclass

@dataclass(frozen=True)
class Choice:
    request_id: str
    choice: str
    confidence: float

class Router(Protocol):
    async def choose(self, request: dict) -> Choice: ...

class HostAuthority(Protocol):
    def begin_input(self) -> int: ...
    def validate_current(self, proposal: dict, epoch: int) -> bool: ...
    def stop(self, identity: dict) -> Literal["revoked", "committed", "unknown"]: ...

class DesktopPort(Protocol):
    def capture(self) -> dict: ...
    def authorize_and_start(self, action: dict, approval: dict | None) -> bool: ...
    def request_cancel(self, identity: dict) -> bool: ...
    def poll_result(self) -> tuple[dict, dict] | None: ...
```

Keep the model's choice separate from the action body. Validate the chosen ID against the frozen option map, reacquire evidence and recheck under the commit gate. A separate preflight check never replaces the final check.

## Migration

1. Preserve strict v0.3 on the existing catalog. Run the linked fixture trace and negative tests on every branch.
2. Keep research payloads behind a feature flag in a local adapter. Normalize once and review the normalized digest. Reject missing evidence rather than inventing fields.
3. Publish a separate negotiated version only after producers and consumers agree on new primitives and round-trip fixtures. Run both validators on their own versions in CI.
4. Switch one read-only skill first. Reset the feature flag on incompatible behavior. Never down-convert a new method by dropping its constraints.
