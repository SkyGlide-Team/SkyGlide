"""Task C integration with the team's actual slot-only v0.3 contract.

No catalog entry is converted into a fabricated skill. A reviewed skill
binding must be supplied by the real B/runtime integration.
"""
from collections.abc import Callable, Mapping
from threading import Lock
from typing import Any, Literal
from .catalog_contract import Catalog, IntentUpdateV03, validate_update
from .intent_adapter import GoalDelta
from .models import InternalModel
from .slot_binding import bind_reviewed_skill

# The slot authority verifies ownership/validity without exposing slot value.
SlotAuthority = Callable[[str,str,str],bool]  # session_id, task_id, slot_ref
# Trusted B/C adapter. Returns reviewed success predicate templates, not
# raw values. It receives opaque handles and scoped approved operators.
BindingResolver = Callable[[IntentUpdateV03,tuple],GoalDelta | None]


class CatalogDecision(InternalModel):
    status: Literal["accepted_fixture","cancelled","invalid","stale","blocked",
                    "adapter_pending","confirmation_required","live_disabled",
                    "slot_unverified","binding_missing"]
    skill_id: str | None = None


class CatalogSession:
    """Wrap a TaskBrain; on failure the existing input gate stays closed.

    This catalog is explicitly fixture-only. Use a sandbox adapter, not the
    live desktop. For a production catalog a separate reviewed policy and
    runtime integration are required. No raw value, raw speech or raw text is
    supplied to C by this adapter.
    """
    def __init__(self, task, *, catalog: Catalog, session_id: str,
                 fixture_runtime: bool, slot_authority: SlotAuthority,
                 resolve_binding: BindingResolver,
                 reference_authority: Callable[[IntentUpdateV03],bool] | None = None,
                 skill_version: int | None = None):
        self._task = task
        self._catalog = catalog
        self._session_id = session_id
        self._fixture_runtime = fixture_runtime
        self._slot_authority = slot_authority
        self._resolve_binding = resolve_binding
        self._reference_authority = reference_authority
        self._skill_version = skill_version
        self._skill_id: str | None = None
        self._lock = Lock()

    def begin_input(self):
        return self._task.begin_input()

    def _validate_update(self, payload):
        return validate_update(self._catalog, payload)

    def submit(self, payload: Mapping[str,Any], *, input_epoch: int) -> CatalogDecision:
        # Serialize binding decisions, but input onset/stop can invalidate them
        # while the resolver runs. The task's revision check is the final gate.
        with self._lock:
            try:
                event, verdict = self._validate_update(payload)
            except (ValueError,TypeError,KeyError):
                return CatalogDecision(status="invalid")
            snap = self._task.snapshot()
            if (snap.status!="grounding_intent" or event.session_id!=self._session_id
                or event.task_id!=snap.task_id or event.base_intent_revision!=snap.intent_revision
                or input_epoch!=snap.input_epoch):
                return CatalogDecision(status="stale",skill_id=event.skill_id)
            if event.references is not None and (self._reference_authority is None or
                                                 not self._reference_authority(event)):
                return CatalogDecision(status="invalid",skill_id=event.skill_id)
            if event.update_type=="cancel":
                if self._skill_id and event.skill_id!=self._skill_id:
                    return CatalogDecision(status="invalid",skill_id=event.skill_id)
                result = self._task.submit_intent(event.event().model_dump(),input_epoch=input_epoch)
                if result.status=="accepted":
                    self._skill_id=None
                    self._task._catalog_bindings=()
                    return CatalogDecision(status="cancelled",skill_id=event.skill_id)
                return CatalogDecision(status="stale",skill_id=event.skill_id)
            if verdict.code in {"blocked","adapter_pending","confirmation_required"}:
                return CatalogDecision(status=verdict.code,skill_id=event.skill_id)
            if not self._fixture_runtime:
                return CatalogDecision(status="live_disabled",skill_id=event.skill_id)
            skill = self._catalog[event.skill_id]
            if (skill.application!=self._task._application
                or (event.update_type=="new" and self._skill_id is not None)
                or (event.update_type=="modify" and event.skill_id!=self._skill_id)):
                return CatalogDecision(status="invalid",skill_id=event.skill_id)
            if not all(self._slot_authority(event.session_id,event.task_id,slot)
                       for slot in event.parameters.values()):
                return CatalogDecision(status="slot_unverified",skill_id=event.skill_id)
            # Bind only approved, scoped operators derived from this exact skill.
            # No arbitrary fallback to another application's/skill's actions.
            operators = tuple(op for op in self._task._brain.approved_operators(
                self._task._application,self._task._scope_id) if op.source_skill_id==event.skill_id and
                (self._skill_version is None or op.source_skill_version==self._skill_version))
            if not operators:
                return CatalogDecision(status="binding_missing",skill_id=event.skill_id)
            goal_template = self._resolve_binding(event,operators)
            if goal_template is None:
                return CatalogDecision(status="binding_missing",skill_id=event.skill_id)
            try:
                goal_delta, bound = bind_reviewed_skill(goal_template,operators,event.parameters,
                                                       skill_id=event.skill_id)
            except ValueError:
                return CatalogDecision(status="binding_missing",skill_id=event.skill_id)
            # Pin the planner to this reviewed skill. It cannot select a
            # different skill just because it predicts the same goal.
            self._task._catalog_skill_id=event.skill_id
            self._task._catalog_bindings=bound
            result = self._task.submit_intent(event.event().model_dump(),input_epoch=input_epoch,
                                              resolved_delta=goal_delta)
            if result.status!="accepted":
                return CatalogDecision(status="stale",skill_id=event.skill_id)
            self._skill_id=event.skill_id
            return CatalogDecision(status="accepted_fixture",skill_id=event.skill_id)

    def snapshot(self):
        return self._task.snapshot()

    def observation_token(self):
        return self._task.observation_token()

    def observe(self, observation, *, grounded_facts, capture_token):
        self._task.observe(observation,grounded_facts=grounded_facts,capture_token=capture_token)

    def next_action(self):
        return self._task.next_action() if self._fixture_runtime else None

    def dispatch_fixture(self, lease, *, start_authorized_fixture):
        if not self._fixture_runtime or self._skill_id is None:
            return False
        return self._task.dispatch(lease,start_authorized=start_authorized_fixture)

    def finish_action(self, **kwargs):
        # Do not persist task-specific opaque handles as reusable knowledge.
        kwargs["approved_for_learning_storage"]=False
        return self._task.finish_action(**kwargs)

    def stop(self):
        self._task.stop()
