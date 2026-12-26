"""Revisioned, single-task adaptive controller for Track C.

No model calls or desktop automation here. An authorized runtime must use
the shared dispatch gate for every action; no independent executable queue.
"""
from collections.abc import Callable, Iterable
from hashlib import sha256
import json
from threading import Event, Lock
from typing import Literal
from uuid import uuid4

from pydantic import Field
from .intent_adapter import GoalDelta, IntentEvent, apply_goal_delta
from .logic import would_change, holds_all
from .models import Condition, InternalModel, Transition, WorldState
from .planner import plan
from .verification import verify_effects

TaskStatus = Literal[
    "awaiting_intent", "grounding_intent", "awaiting_observation", "ready",
    "action_pending", "in_flight", "paused", "cancelled", "succeeded",
    "no_plan", "budget_exhausted", "needs_review",
]
Outcome = Literal["verified", "mismatch", "unknown", "failed"]


class ActionLease(InternalModel):
    """Internal proposal, not permission to act or a grounded A action."""
    action_id: str
    task_id: str
    intent_revision: int = Field(ge=1)
    plan_revision: int = Field(ge=1)
    observation_id: str
    timestamp_ms: int
    application: str
    scope_id: str
    window_id: str
    transition: Transition


class TaskSnapshot(InternalModel):
    task_id: str
    intent_revision: int
    plan_revision: int
    input_epoch: int
    status: TaskStatus
    goals: tuple[Condition, ...]
    blocked_targets: tuple[str, ...]
    pending_action_id: str | None = None
    in_flight_action_id: str | None = None
    verified_actions: int
    failed_actions: int
    last_outcome: Outcome | None = None
    review_reason: str | None = None
    inspection_target: str | None = None


def _attempt_key(state, action):
    # Ignore timestamps, observation/element IDs and unverified hypotheses.
    # Keep a task-local digest only. Typed JSON separates True from 1.
    data = json.dumps([state.known_values(), action.model_dump(mode="json")],
                      sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(data.encode()).digest()


class AdaptiveEngine:
    """One instance per task. Do not reuse it for another window/account.

    All event transitions and the short authorized action-start callback
    serialize through one lock. The runtime must start at most ONE action
    synchronously in that callback, never enqueue it for later. It reports
    completion separately. An already started external side effect cannot
    be rolled back by this engine. The runtime owns grounding and policy.
    """

    def __init__(self, *, task_id: str, application: str, scope_id: str,
                 window_id: str, operators: Callable[[], Iterable[Transition]],
                 max_depth: int = 8, max_states: int = 500, max_actions: int = 30, planner=None,
                 max_observations: int = 4096):
        if not all((task_id, application, scope_id, window_id)):
            raise ValueError("task and execution scope required")
        if min(max_depth, max_states, max_actions) < 1:
            raise ValueError("positive budgets required")
        if type(max_observations) is not int or max_observations < 2:
            raise ValueError("room for initial observation and settlement required")
        self._max_observations = max_observations
        self._task_id = task_id
        self._scope = (application, scope_id, window_id)
        self._planner = planner
        self._operators = operators  # trusted source, e.g. approved KnowledgeStore
        self._max_depth, self._max_states, self._max_actions = max_depth, max_states, max_actions
        self._lock = Lock()
        self._superseded = Event()
        self._intent_revision = self._plan_revision = self._epoch = 0
        self._goals: tuple[Condition, ...] = ()
        self._blocked: frozenset[str] = frozenset()
        self._seen: set[str] = set()
        self._pending: ActionLease | None = None
        self._flight: tuple[ActionLease, WorldState] | None = None
        self._state: WorldState | None = None
        self._last_ts = -1
        self._search_block: Literal["no_plan", "budget_exhausted"] | None = None
        self._observations: set[str] = set()
        self._attempts: set[bytes] = set()  # bounded by the action budget
        self._inspection = None
        self._review_reason: str | None = None
        self._grounding = self._paused = self._cancelled = self._review = False
        self._verified = self._failed = self._started = 0
        self._outcome: Outcome | None = None
        self._status: TaskStatus = "awaiting_intent"

    def invalidate_observation(self):
        """Close a proposal or interrupt planning before requesting a capture."""
        with self._lock:
            if self._status not in {"ready", "action_pending", "awaiting_observation",
                                    "no_plan", "budget_exhausted"}:
                return False
            self._invalidate()
            self._refresh()
            return True

    def _invalidate(self):
        self._superseded.set()
        self._superseded = Event()
        self._pending = None
        self._state = None
        self._inspection = None
        self._search_block = None
        self._plan_revision += 1

    def _refresh(self):
        if self._cancelled:
            self._status = "cancelled"
        elif self._grounding:
            self._status = "grounding_intent"
        elif self._paused:
            self._status = "paused"
        elif self._flight:
            self._status = "in_flight"
        elif self._review:
            self._status = "needs_review"
        elif not self._goals:
            self._status = "awaiting_intent"
        elif self._pending:
            self._status = "action_pending"
        elif self._state is None:
            self._status = "awaiting_observation"
        elif holds_all(self._goals, self._state.known_values()):
            self._status = "succeeded"
        elif len(self._observations) >= self._max_observations:
            self._review_reason = "observation_budget"
            self._status = "needs_review"
        elif self._started >= self._max_actions:
            self._status = "needs_review"
        elif self._search_block:
            self._status = self._search_block
        else:
            self._status = "ready"

    def snapshot(self) -> TaskSnapshot:
        with self._lock:
            return TaskSnapshot(task_id=self._task_id, intent_revision=self._intent_revision,
                                plan_revision=self._plan_revision, input_epoch=self._epoch,
                                status=self._status, goals=self._goals,
                                blocked_targets=tuple(sorted(self._blocked)),
                                pending_action_id=self._pending.action_id if self._pending else None,
                                in_flight_action_id=self._flight[0].action_id if self._flight else None,
                                verified_actions=self._verified, failed_actions=self._failed,
                                last_outcome=self._outcome,
                                inspection_target=self._inspection,
                review_reason=self._review_reason or (
                                    "action_budget" if self._status == "needs_review" else None))

    def begin_input(self) -> int:
        """UI calls immediately at input onset, BEFORE ASR/VLM inference."""
        with self._lock:
            if self._cancelled:
                raise ValueError("cancelled task is terminal")
            self._epoch += 1
            self._grounding = True
            self._invalidate()
            self._refresh()
            return self._epoch

    def apply_intent(self, event: IntentEvent, *, input_epoch: int,
                     resolution: GoalDelta | None = None,
                     on_accept: Callable[[], None] | None = None) -> bool:
        """Accept only latest input, current task/revision and valid resolution.

        Missing/invalid resolution leaves the input gate closed. Caller must
        clarify with user. A late/duplicate model result never reopens it.
        """
        with self._lock:
            if (self._cancelled or not self._grounding or input_epoch != self._epoch
                or event.task_id != self._task_id or event.intent_id in self._seen
                or event.base_intent_revision != self._intent_revision):
                return False
            kind = event.update_type
            if on_accept is not None and kind not in {"new_task", "modify"}:
                return False
            if kind in {"new_task", "modify", "replace", "clarify"}:
                if resolution is None or (kind == "new_task" and self._goals) or (
                    kind in {"modify", "replace"} and not self._goals
                ):
                    return False
                try:
                    new_goals = apply_goal_delta(self._goals, resolution,
                                                 replace=kind in {"new_task", "replace"} or not self._goals)
                except ValueError:
                    return False
                # Trusted internal hook only: atomically publish the prepared
                # dynamic binding with the accepted intent, not before it.
                if on_accept is not None:
                    on_accept()
                if new_goals != self._goals:
                    self._attempts.clear()
                self._goals = new_goals
                self._blocked |= frozenset(resolution.block_targets)
                # Changing intent does not clear an unresolved action outcome.
            elif resolution is not None:
                return False
            elif kind == "cancel":
                self._cancelled = True
            elif kind == "pause":
                self._paused = True
            elif kind == "resume":
                if not self._paused or not self._goals:
                    return False
                self._paused = False
            self._seen.add(event.intent_id)
            self._intent_revision += 1
            self._grounding = False
            self._invalidate()
            self._refresh()
            return True

    def emergency_stop(self):
        """Direct trusted stop; does not depend on a model or confidence."""
        with self._lock:
            if not self._cancelled:
                self._cancelled = True
                self._grounding = False
                self._intent_revision += 1
                self._epoch += 1
                self._invalidate()
                self._refresh()

    def _check_observation(self, state: WorldState):
        if (state.application, state.scope_id, state.window_id) != self._scope:
            raise ValueError("observation belongs to another execution scope")
        if (not state.observation_id or state.timestamp_ms <= self._last_ts
                or state.observation_id in self._observations):
            raise ValueError("stale observation")

    def _remember(self, state: WorldState):
        self._last_ts = state.timestamp_ms
        self._observations.add(state.observation_id)
        self._state = state.model_copy(deep=True)

    def observation_token(self) -> int:
        """Request this token BEFORE capturing a new planning observation."""
        with self._lock:
            if self._cancelled or self._flight or self._grounding:
                raise RuntimeError("cannot start a planning capture in this state")
            return self._plan_revision

    def observe(self, state: WorldState, *, capture_token: int):
        """Receive fresh sanitized/grounded evidence; invalidate old proposal.

        Reject captures requested before the latest intent or plan generation.
        A must take a genuinely new frame after requesting the token.
        In-flight actions need finish_action instead of a generic observation.
        """
        with self._lock:
            if self._cancelled or self._flight or self._grounding:
                raise RuntimeError("cannot accept planning observation in this state")
            if capture_token != self._plan_revision:
                raise ValueError("capture token invalidated by newer state or intent")
            if len(self._observations) >= self._max_observations:
                raise RuntimeError("observation budget exhausted")
            self._check_observation(state)
            self._invalidate()
            self._remember(state)
            self._refresh()

    def _eligible(self) -> tuple[Transition, ...]:
        return tuple(op.model_copy(deep=True) for op in self._operators()
                     if op.status == "approved" and op.action.target not in self._blocked)

    def next_action(self) -> ActionLease | None:
        """Replan from actual state; return at most one proposed action."""
        # Search outside the lock so a new input can invalidate the work.
        with self._lock:
            self._refresh()
            if self._pending:
                return self._pending.model_copy(deep=True)
            if self._status != "ready":
                return None
            assert self._state is not None
            state, goals = self._state.model_copy(deep=True), self._goals
            generation = self._plan_revision
        # Registry reads can wait for disk or policy checks. STOP must be
        # able to close the gate while an operator snapshot is being loaded.
        operators = self._eligible()
        approved = {op.model_dump_json() for op in operators}
        with self._lock:
            if generation != self._plan_revision or self._status != "ready":
                return None
            superseded = self._superseded
        planner = self._planner or plan
        options = dict(max_depth=self._max_depth, max_states=self._max_states)
        if getattr(type(planner), "interruptible", False) is True:
            options["cancelled"] = superseded.is_set
        result = planner(state, goals, operators, **options)
        with self._lock:
            # Input/observation/policy revision may have changed during search.
            if generation != self._plan_revision or self._status != "ready":
                return None
            # A planner is advisory. _refresh already checked the trusted
            # observation and established the goal was not satisfied.
            current = self._state
            if result.based_on_observation_id != current.observation_id or result.status == "goal_satisfied":
                return self._require_review("invalid_plan")
            if result.status == "needs_clarification":
                return self._require_review("clarification")
            if result.status != "planned":
                if (result.status == "no_plan" and result.inspection_target and
                        any(o.action.target == result.inspection_target and
                            (o.application,o.scope_id)==self._scope[:2] for o in operators)):
                    # Advisory re-read only. Never an action or a fact.
                    self._inspection = result.inspection_target
                self._search_block = result.status
                self._status = result.status
                return None
            if not result.transitions:
                return self._require_review("invalid_plan")
            first = result.transitions[0]
            if (first.model_dump_json() not in approved
                    or (first.application, first.scope_id) != self._scope[:2]
                    or not holds_all(first.preconditions, current.known_values())
                    or not would_change(first.expected_effects, current.known_values())):
                return self._require_review("invalid_plan")
            if _attempt_key(current, first.action) in self._attempts:
                return self._require_review("repeated_action")
            self._plan_revision += 1
            self._pending = ActionLease(
                action_id=str(uuid4()), task_id=self._task_id,
                intent_revision=self._intent_revision, plan_revision=self._plan_revision,
                observation_id=current.observation_id, timestamp_ms=current.timestamp_ms,
                application=current.application, scope_id=current.scope_id, window_id=current.window_id,
                transition=first.model_copy(deep=True),
            )
            self._refresh()
            return self._pending.model_copy(deep=True)

    def _require_review(self, reason):
        self._review = True
        self._review_reason = reason
        self._refresh()

    def dispatch(self, lease: ActionLease, *, start_authorized: Callable[[ActionLease], bool]) -> bool:
        """Atomic action-start gate shared with A, not a permission grant.

        Callback must recheck current window/grounding/privacy/approval/
        observation freshness at the runtime, then start a single action
        immediately. Return True iff started, False iff definitely not started.
        A callback exception is an uncertain effect: fail closed and require
        reconciliation. No new input is accepted inside this short callback;
        do not call engine methods or run long inference from it.
        """
        with self._lock:
            if (self._status != "action_pending" or self._flight is not None
                or self._pending is None or self._state is None
                or lease.model_dump_json() != self._pending.model_dump_json()
                or lease.intent_revision != self._intent_revision
                or lease.plan_revision != self._plan_revision
                or lease.observation_id != self._state.observation_id):
                return False
            if (not any(lease.transition.model_dump_json() == op.model_dump_json()
                        for op in self._eligible())
                or not holds_all(lease.transition.preconditions, self._state.known_values())):
                self._invalidate()
                self._refresh()
                return False
            # Record before running the callback: uncertain exceptions cannot
            # cause an automatic duplicate retry.
            self._flight = (self._pending, self._state)
            self._started += 1
            self._invalidate()
            self._refresh()
            try:
                started = start_authorized(self._flight[0].model_copy(deep=True))
                if type(started) is not bool:
                    raise TypeError("start_authorized must return bool")
            except Exception:
                self._require_review("uncertain_start")
                self._outcome = "unknown"
                self._refresh()
                raise
            if not started:
                self._flight = None
                self._started -= 1
                self._refresh()
            return started

    def in_flight_evidence(self) -> tuple[ActionLease, WorldState] | None:
        """Trusted C integration only: snapshot for post-settlement learning."""
        with self._lock:
            if self._flight is None:
                return None
            return tuple(item.model_copy(deep=True) for item in self._flight)

    def finish_action(self, *, action_id: str, intent_revision: int, plan_revision: int,
                      status: Literal["completed", "failed", "cancelled"],
                      after: WorldState) -> Outcome:
        """Reconcile a known in-flight attempt, including a stale-intent result.

        A must wait for the action to settle before taking the after observation.
        A result from an older intent never restores that intent. A transport
        failure is not proof that its side effects did not happen.
        """
        with self._lock:
            if status not in {"completed", "failed", "cancelled"} or self._flight is None:
                raise ValueError("no matching in-flight action")
            lease, before = self._flight
            if (action_id, intent_revision, plan_revision) != (
                lease.action_id, lease.intent_revision, lease.plan_revision
            ):
                raise ValueError("action result identity/revision mismatch")
            self._check_observation(after)
            result = verify_effects(lease.transition, before, after)
            outcome: Outcome = result if status == "completed" else "failed"
            self._flight = None
            self._invalidate()
            self._remember(after)
            self._outcome = outcome
            if outcome == "verified":
                self._verified += 1
                if not self._grounding and lease.intent_revision == self._intent_revision:
                    self._attempts.add(_attempt_key(before, lease.transition.action))
            else:
                self._failed += 1
                self._require_review("effect_" + outcome)
            # An old result is useful evidence, not a current-generation
            # planning snapshot. Require a new observation after input.
            if self._grounding or lease.intent_revision != self._intent_revision:
                self._state = None
            self._refresh()
            return outcome

    def acknowledge_review(self):
        """Trusted human/operator resolves uncertainty; request fresh evidence.

        Does not undo side effects, replenish the action budget, or resume a
        paused/cancelled task. An unresolved in-flight attempt cannot clear.
        """
        with self._lock:
            if self._flight:
                raise RuntimeError("reconcile the in-flight action first")
            if not self._review:
                raise RuntimeError("no review pending")
            self._review = False
            self._review_reason = None
            self._attempts.clear()
            self._invalidate()
            self._refresh()
