"""Shared SkyGlide brain facade. One persisted world knowledge, per-task state.

A/B/D interact through this integration surface. This is a Track C proposal,
not a replacement for the team's agreed wire schemas or other tracks.
"""
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
import sqlite3
from threading import Lock
from typing import Any, Literal

from .adaptive import AdaptiveEngine, ActionLease, Outcome
from .dynamic_registry import DynamicSkillRegistry
from .dynamic_binding import DynamicBinding, bind_dynamic, TypedSlotAuthority
from .dynamic_registry import CapabilityAuthority
from .experience import EvidenceSummary, make_experience
from .goal_grounding import ground_intent
from .intent_adapter import GoalDelta, parse_intent_update
from .knowledge_store import KnowledgeStore
from .planner import plan
from .rolling_context import RollingContext
from .dynamic_skill_adapter import compile_research_candidate
from .models import EvidenceFact, InternalModel, Transition, WorldState
from .skill_adapter import compile_skill
from .world_state import build_world_state

ModelGenerator = Callable[[str, str, dict], str]


class IntentDecision(InternalModel):
    status: Literal["accepted", "clarify", "stale_or_invalid"]
    question: str | None = None


class Settlement(InternalModel):
    outcome: Outcome
    learning: Literal["not_recorded", "recorded", "storage_error"]
    evidence: EvidenceSummary | None = None


class SkyGlideBrain:
    """App composition root for Track C's reasoning components.

    Use a single, private local knowledge path. Open a short-lived SQLite
    connection per call to avoid sharing thread-bound connections. The app
    owns lifecycle/authorization and must serialize desktop tasks per window.
    """
    def __init__(self, knowledge_path: str | Path, *, generate_json: ModelGenerator | None = None, decision_router_factory=None):
        self._path = Path(knowledge_path)
        if str(knowledge_path) == ":memory:":
            raise ValueError("shared brain requires a persistent local database path")
        self._generate_json = generate_json
        self._decision_router_factory = decision_router_factory
        self._tasks: dict[str, tuple[str, TaskBrain]] = {}
        self._used_task_ids: set[str] = set()
        self._task_lock = Lock()
        with self._store():
            pass
        # Internal candidate/review registry; does not activate wire execution.
        self.dynamic_skills = DynamicSkillRegistry(self._path)

    def _store(self) -> KnowledgeStore:
        return KnowledgeStore(self._path)

    def approved_operators(self, application: str, scope_id: str) -> tuple[Transition, ...]:
        with self._store() as db:
            return db.active(application=application, scope_id=scope_id)

    def import_skill(self, skill: Mapping[str, Any], *, scope_id: str,
                     approved_for_storage: bool,
                     parameters: Mapping[str, Any] | None = None) -> tuple[Transition, ...]:
        """B submits approved-for-storage skill knowledge, not executable trust."""
        if not approved_for_storage:
            raise PermissionError("skill storage is not authorized")
        candidates = compile_skill(skill, scope_id=scope_id, parameters=parameters)
        with self._store() as db:
            return tuple(db.add_candidate(c, approved_for_storage=True) for c in candidates)

    def compile_and_register_skill(self, payload, *, frame_hashes, meaning, capabilities,
                                   storage_authority):
        """Trusted B/C handoff: compilation and inert registration, never review."""
        template = compile_research_candidate(payload, frame_hashes=frame_hashes,
                                               meaning=meaning, capabilities=capabilities)
        return self.dynamic_skills.register(template, storage_authority=storage_authority)

    def materialize_learning(self, pattern_id: str, *, approved_for_storage: bool) -> Transition:
        with self._store() as db:
            return db.publish_experience_candidate(pattern_id, approved_for_storage=approved_for_storage)

    def review_knowledge(self, transition_id: str, *, reviewer: str, approve: bool,
                         evidence_refs: tuple[str, ...], expected_revision: int) -> Transition:
        """Trusted reviewer entry; identity/authentication remain upstream."""
        with self._store() as db:
            return db.review(transition_id, reviewer=reviewer, approve=approve,
                             reviewed_evidence_refs=evidence_refs, expected_revision=expected_revision)

    def create_task(self, *, task_id: str, application: str, scope_id: str,
                    window_id: str) -> "TaskBrain":
        with self._task_lock:
            if task_id in self._used_task_ids:
                raise ValueError("task ID already used")
            if any(window == window_id for window, _ in self._tasks.values()):
                raise RuntimeError("window already has an active brain session")
            task = TaskBrain(self, task_id=task_id, application=application, scope_id=scope_id,
                             window_id=window_id)
            self._tasks[task_id] = (window_id, task)
            self._used_task_ids.add(task_id)
            return task

    def release_task(self, task_id: str):
        """Close scheduling before freeing the window. Settle any in-flight
        action first and retain the final status in the product's task history.
        """
        with self._task_lock:
            _, task = self._tasks[task_id]
            task._close_for_release()
            del self._tasks[task_id]


class TaskBrain:
    """Per-task session around the sole adaptive scheduler for this task."""
    def __init__(self, brain: SkyGlideBrain, *, task_id: str, application: str,
                 scope_id: str, window_id: str):
        self._brain = brain
        self._settlement_lock = Lock()
        self._application, self._scope_id = application, scope_id
        self._catalog_skill_id: str | None = None
        self._catalog_bindings: tuple = ()
        self._dynamic_binding: DynamicBinding | None = None
        self._dynamic_flight: DynamicBinding | None = None
        self._dynamic_used_slots: set[str] = set()
        self.history = RollingContext()
        router = brain._decision_router_factory(self.history) if brain._decision_router_factory else plan
        self.controller = AdaptiveEngine(
            task_id=task_id, application=application, scope_id=scope_id, window_id=window_id,
            operators=self._active_operators, planner=router,
        )

    def _active_operators(self):
        if self._dynamic_binding is not None:
            return self._dynamic_binding.active(self._brain.dynamic_skills)
        operators = self._brain.approved_operators(self._application,self._scope_id)
        if self._catalog_skill_id is not None:
            # A retired/revised template invalidates its ephemeral binding, even
            # if the action was already proposed before the review change.
            active = {op.transition_id:op.model_dump_json() for op in operators}
            return tuple(bound.model_copy(deep=True) for original,bound in self._catalog_bindings
                         if active.get(original.transition_id)==original.model_dump_json())
        # Wire/template operators contain abstract slot/target semantics, not
        # standalone executable actions. Only the reviewed task-bound path may
        # expose them. Generic learning/goal resolution cannot bypass binding.
        return tuple(op for op in operators if not op.transition_id.startswith("wire_")
                     and not any(isinstance(v,str) and v.startswith("$slot.")
                                 for v in op.action.arguments.values())
                     and not any(isinstance(c.value,str) and c.value.startswith("$slot.")
                                 for c in (*op.preconditions,*op.expected_effects,*op.predicted_effects)))

    def begin_input(self) -> int:
        return self.controller.begin_input()

    def submit_intent(self, payload: Mapping[str, Any], *, input_epoch: int,
                      sanitized_semantics: Mapping[str, Any] | None = None,
                      approved_for_model: bool = False,
                      resolved_delta: GoalDelta | None = None) -> IntentDecision:
        """D may supply a trusted resolved delta OR invoke the shared model.
        A raw instruction never goes directly to dispatch.
        """
        event = parse_intent_update(payload)
        if self._dynamic_binding is not None and event.update_type not in {"cancel", "pause", "resume"}:
            return IntentDecision(status="stale_or_invalid")
        snapshot = self.controller.snapshot()
        if (snapshot.status != "grounding_intent" or event.task_id != snapshot.task_id or
            event.base_intent_revision != snapshot.intent_revision or
            input_epoch != snapshot.input_epoch):
            return IntentDecision(status="stale_or_invalid")
        if event.update_type in {"cancel", "pause", "resume"}:
            if resolved_delta is not None:
                return IntentDecision(status="stale_or_invalid")
        elif resolved_delta is None:
            if sanitized_semantics is None or self._brain._generate_json is None:
                return IntentDecision(status="clarify", question="مطلوب تحديد الهدف قبل التنفيذ.")
            result = ground_intent(
                event, sanitized_payload=sanitized_semantics, current_goals=snapshot.goals,
                operators=self._active_operators(),
                application=self._application, scope_id=self._scope_id,
                generate_json=self._brain._generate_json, approved_for_model=approved_for_model,
            )
            latest = self.controller.snapshot()
            if latest.input_epoch != input_epoch or latest.status != "grounding_intent":
                return IntentDecision(status="stale_or_invalid")
            if result.status == "needs_clarification":
                return IntentDecision(status="clarify", question=result.question)
            resolved_delta = result.delta
        accepted = self.controller.apply_intent(event, input_epoch=input_epoch,
                                                 resolution=resolved_delta)
        return IntentDecision(status="accepted" if accepted else "stale_or_invalid")

    def submit_dynamic_intent(self, payload: Mapping[str, Any], *, input_epoch: int,
                              skill_id: str, version: int, digest: str,
                              slots: Mapping[str, str],
                              capability_authority: CapabilityAuthority,
                              slot_authority: TypedSlotAuthority, read_array=None, observe_array=None) -> IntentDecision:
        """Trusted host-only internal entry until the team approves dynamic wire.

        D authenticates and resolves the intent and owns slot lifecycle. A
        supplies the current capability authority. A change stays on the same
        reviewed Skill release; a different skill/version needs a new task.
        No new grant arises from a B candidate, an alias or skill status alone.
        """
        try:
            event = parse_intent_update(payload)
        except (ValueError, TypeError, KeyError):
            return IntentDecision(status="stale_or_invalid")
        with self._settlement_lock:
            snap = self.controller.snapshot()
            if (snap.status != "grounding_intent" or event.task_id != snap.task_id
                    or event.base_intent_revision != snap.intent_revision
                    or input_epoch != snap.input_epoch or self._catalog_skill_id is not None
                    or event.update_type not in {"new_task", "modify"}):
                return IntentDecision(status="stale_or_invalid")
            old = self._dynamic_binding
            if event.update_type == "new_task":
                if old is not None or snap.goals:
                    return IntentDecision(status="stale_or_invalid")
            else:
                if old is None or (skill_id, version, digest) != (
                        old.record.template.skill_id, old.record.template.version, old.record.digest):
                    return IntentDecision(status="stale_or_invalid")
                previous = dict(old.slots)
                if dict(slots) == previous or any(v != previous.get(k) and v in self._dynamic_used_slots
                                                  for k, v in slots.items()):
                    return IntentDecision(status="stale_or_invalid")
            try:
                binding = bind_dynamic(self._brain.dynamic_skills, task_id=snap.task_id,
                    application=self._application, scope_id=self._scope_id,
                    skill_id=skill_id, version=version, digest=digest, slots=slots,
                    capability_authority=capability_authority, slot_authority=slot_authority,
                    read_array=read_array, observe_array=observe_array)
                if old and any(previous.get(name) == ref and (name, ref, digest_) not in old.arrays
                               for name, ref, digest_ in binding.arrays):
                    return IntentDecision(status="stale_or_invalid")
            except (ValueError, KeyError, TypeError, PermissionError, sqlite3.Error):
                return IntentDecision(status="clarify", question="Skill or parameters not authorized.")
            def commit():
                self._dynamic_binding = binding
                self._dynamic_used_slots.update(v for _, v in binding.slots)
            accepted = self.controller.apply_intent(event, input_epoch=input_epoch,
                resolution=binding.goal, on_accept=commit)
            return IntentDecision(status="accepted" if accepted else "stale_or_invalid")

    def observation_token(self) -> int:
        return self.controller.observation_token()

    def observe(self, observation: Mapping[str, Any], *, grounded_facts: Iterable[EvidenceFact],
                capture_token: int):
        world = build_world_state(observation, scope_id=self._scope_id,
                                  grounded_facts=grounded_facts)
        binding = self._dynamic_binding
        if binding is not None:
            world = binding.checked_world(world)
        self.controller.observe(world, capture_token=capture_token)

    def next_action(self) -> ActionLease | None:
        with self._settlement_lock:
            return self.controller.next_action()

    def dispatch(self, lease: ActionLease, *, start_authorized: Callable[[ActionLease], bool]) -> bool:
        with self._settlement_lock:
            binding = self._dynamic_binding
            if binding is not None:
                started = self.controller.dispatch(lease, start_authorized=lambda item: binding.start(
                    self._brain.dynamic_skills, lambda: start_authorized(item)))
                if started:
                    self._dynamic_flight = binding
                return started
            return self.controller.dispatch(lease, start_authorized=start_authorized)

    def finish_action(self, *, action_id: str, intent_revision: int, plan_revision: int,
                      status: Literal["completed", "failed", "cancelled"],
                      after: WorldState, approved_for_learning_storage: bool = False,
                      learnable_facts: frozenset[str] = frozenset(),
                      context_facts: frozenset[str] = frozenset()) -> Settlement:
        """Settle the runtime first; learning failures cannot replay the action."""
        with self._settlement_lock:
            flight = self.controller.in_flight_evidence()
            if self._dynamic_flight is not None:
                after = self._dynamic_flight.checked_world(after)
            outcome = self.controller.finish_action(action_id=action_id, intent_revision=intent_revision,
                                                    plan_revision=plan_revision, status=status, after=after)
            self._dynamic_flight = None
            if (self._dynamic_binding is not None or self._catalog_skill_id is not None or not approved_for_learning_storage or not learnable_facts or status != "completed"
                or flight is None):
                return Settlement(outcome=outcome, learning="not_recorded")
            lease, before = flight
            if (lease.action_id, lease.intent_revision, lease.plan_revision) != (action_id, intent_revision, plan_revision):
                return Settlement(outcome=outcome, learning="not_recorded")
            try:
                experience = make_experience(before, lease.transition.action, after, action_id=action_id,
                                             learnable_facts=learnable_facts, context_facts=context_facts)
                if experience is None:
                    return Settlement(outcome=outcome, learning="not_recorded")
                with self._brain._store() as db:
                    summary = db.record_experience(experience, approved_for_storage=True)
                return Settlement(outcome=outcome, learning="recorded", evidence=summary)
            except (ValueError, sqlite3.Error):
                # Don't expose possibly sensitive values or make the caller retry execution.
                return Settlement(outcome=outcome, learning="storage_error")

    def snapshot(self):
        return self.controller.snapshot()

    def stop(self):
        self.controller.emergency_stop()

    def _close_for_release(self):
        self.stop()
        with self._settlement_lock:
            if self.snapshot().in_flight_action_id:
                raise RuntimeError("settle the in-flight action before freeing the window")
