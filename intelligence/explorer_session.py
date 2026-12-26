"""Track C binding for A's ExplorerRuntimePort. D's validator remains authoritative.

D supplies the executable validator for supervised tests only.
The ordinary draft and production catalog remain closed.
"""
from copy import deepcopy
from typing import Literal

from .catalog_contract import IntentUpdateV03, classify_update
from .catalog_session import CatalogSession
from .explorer_review import CREATE, FIND
from .models import ActionTemplate, Condition, Effect, EvidenceFact, Transition
from .wire_session import WireSession
from .wire_v03 import SkillProfile, control_key, fact_key, fingerprint, _args, _effects


class ExplorerContract:
    def __init__(self, validator):
        self.validator = validator
        schema = getattr(validator, "schema", validator.draft)
        self.roles = schema["x-control-roles"]
        self.plans = schema["x-operation-plans"]

    def validate(self, message, kind):
        data = deepcopy(message)
        if data["schema_version"] != "0.4" or data["message_type"] != kind:
            raise ValueError("wrong Explorer message")
        if self.validator.validate(data) != message:
            raise ValueError("unvalidated Explorer message")
        return data


class _Intent(IntentUpdateV03):
    schema_version: Literal["0.4"]


class ExplorerCatalogSession(CatalogSession):
    def _validate_update(self, payload):
        return classify_update(self._catalog, _Intent.model_validate(payload))


class _SupervisedCatalog(ExplorerCatalogSession):
    """D's isolated test scope supplies a port for these two pending entries."""
    def _validate_update(self, payload):
        event, verdict = super()._validate_update(payload)
        if event.skill_id in {CREATE, FIND} and verdict.code == "adapter_pending":
            verdict = verdict.model_copy(update={"code": "fixture_only"})
        return event, verdict


class ExplorerSkillProfile(SkillProfile):
    wire_version = "0.4"
    supported = {"files": {CREATE, FIND}}

    def __init__(self, contract, skill, *, capability):
        self.capability = capability
        super().__init__(contract, skill, scope_id=capability.scope_id)

    def requires_approval(self, step_index):
        return self.capability.steps[step_index].requires_approval

    def _compile(self, contract):
        plan = contract.plans[self.skill_id]
        if (self.capability.skill_id != self.skill_id or self.parameters != (self.capability.parameter,)
                or self.steps != plan["steps"] or self._message["expected_effects"] != plan["expected_effects"]
                or self._message["preconditions"] != plan["preconditions"]):
            raise ValueError("Explorer capability mismatch")
        operators = []
        previous = ()
        for index, step in enumerate(self.steps):
            cap = self.capability.steps[index]
            if (step["op"], step["control_id"], step["expected_effect"]) != (cap.op, cap.target, cap.wire_effect):
                raise ValueError("Explorer step mismatch")
            pre = [Condition(fact=control_key(cap.target), value=True),
                   Condition(fact=fact_key("app_is_open"), value=True)]
            pre.extend(Condition(fact=e.fact, value=e.value) for e in previous)
            if cap.op in {"open_new_menu", "choose_new_folder"}:
                pre.append(Condition(fact="files.can_create", value=True))
            if cap.op == "confirm_folder_name":
                pre.append(Condition(fact=fact_key("explorer_folder_created"), value=True))
            if cap.op == "type_filename":
                pre.append(Condition(fact="files.can_type", value=True))
            if cap.optional:
                pre.append(Condition(fact="files.can_submit", value=True))
            effect = cap.wire_effect
            previous = _effects(effect, _args(effect, self.skill_id))
            predicted = []
            if index + 1 < len(self.steps):
                target = self.steps[index+1]["control_id"]
                predicted.append(Effect(fact=control_key(target), value=True))
            if cap.op == "type_filename":
                predicted.append(Effect(fact="files.can_submit", value=True))
            param = step["parameter"]
            args = {param: "$slot." + param} if param else {}
            if step["key"]:
                args["key"] = step["key"]
            frame = self._message["evidence"]["frame_indices"][index]
            operators.append(Transition(
                transition_id="wire_" + fingerprint([self.digest, self.scope_id, index]),
                application="files", scope_id=self.scope_id, source_skill_id=self.skill_id,
                source_skill_version=self.version,
                action=ActionTemplate(type=step["action_type"], target=cap.target, arguments=args),
                preconditions=tuple(pre), expected_effects=previous, predicted_effects=tuple(predicted),
                invalidates=("files.can_create",) if cap.op == "choose_new_folder" else (),
                evidence_refs=(f'{self._message["evidence"]["demonstration_id"]}/frame/{frame}',)))
        return tuple(operators)


class ExplorerWireSession(WireSession):
    """Same scheduler, proposal, consent and settlement gates as v0.3.

    local_read is host-owned and must supply an independent, current A read.
    bind_intent resolves the opaque slot outside C and calls A.set_intent.
    """
    wire_version = "0.4"
    catalog_session = ExplorerCatalogSession

    def __init__(self, task, *, scope_ref, local_read, bind_intent, supervised_test=False, **kwargs):
        self._supervised = None
        self._flight_slot = None
        if supervised_test is True:
            from supervised_v04 import SupervisedContract
            validator = kwargs["contract"].validator
            if (not isinstance(validator, SupervisedContract) or
                    (validator.session_id, validator.task_id, validator.window_id,
                     validator.scope_ref, validator.skill_id) !=
                    (kwargs["session_id"], task.snapshot().task_id, kwargs["window_id"],
                     scope_ref, kwargs["profile"].skill_id)):
                raise ValueError("wrong supervised contract or scope")
            self.catalog_session = _SupervisedCatalog
            self._supervised = validator
        super().__init__(task, **kwargs)
        self._scope_ref = scope_ref
        self._read = local_read
        self._bind = bind_intent
        self._artifact = None
        self._submitted = False
        self._created = False

    def submit_intent(self, payload, *, input_epoch):
        with self._lock:
            verdict = super().submit_intent(payload, input_epoch=input_epoch)
            if verdict.status == "accepted_fixture":
                snap = self.snapshot()
                try:
                    self._bind(snap.intent_revision, snap.plan_revision, self._slot())
                except Exception:
                    self.stop()
                    raise
                self._submitted = False
            return verdict

    def _slot(self):
        return self._intent["parameters"][self.profile.capability.parameter]

    def _decode(self, raw, *, settlement=False):
        data, world, targets = super()._decode(raw, settlement=settlement)
        cap = self.profile.capability
        local = self._read()
        binding = dict(revision=self._intent["base_intent_revision"] + 1, slot=self._slot())
        outcome = cap.assess(local, **binding)
        ev = data.get("explorer_evidence")
        goals = {"explorer_folder_created": "created_pending_name",
                 "folder_exact_name": "folder_final", "document_found": "search_verified"}
        facts = [f for f in data["facts"] if f["predicate"] in goals]
        if ev is not None:
            if (ev["scope_ref"] != self._scope_ref or ev["observation_id"] != data["observation_id"]
                    or type(ev["independent_match_count"]) is not int or ev["independent_match_count"] != 1
                    or len(facts) != 1 or goals[facts[0]["predicate"]] != ev["stage"]):
                raise ValueError("unlinked Explorer evidence")
            identity = ev["artifact_ref"], ev["observed_parent_ref"]
            if cap.skill_id == CREATE and self._artifact and identity != self._artifact:
                raise ValueError("Explorer artifact or parent changed")
            stage = "created_pending_name" if outcome == "partial_creation" else outcome
            # A rename can commit after an input change. Accept proof of
            # the old effect for reconciliation only. The old slot in the
            # world cannot satisfy the new goal or justify another create.
            prior = (ev["stage"] == "folder_final" and self._artifact == identity
                     and local.folder_state == "renamed" and local.artifact_present is True
                     and local.new_directory_count == 1 and local.folder_exact_count == 0
                     and not local.duplicate_name and local.artifact_slot_ref in self._used_slots
                     and local.artifact_slot_ref == ev["observed_name_ref"] != self._slot()
                     and facts[0]["arguments"] == {"folder_name": local.artifact_slot_ref})
            if prior:
                return data, world, targets
            if stage != ev["stage"]:
                raise ValueError("unconfirmed Explorer stage")
            if stage != "created_pending_name" and (
                    ev["observed_name_ref"] != self._slot() or facts[0]["arguments"] != self._intent["parameters"]):
                raise ValueError("wrong final Explorer slot")
        elif facts or self._artifact or outcome in {"folder_final", "partial_creation", "search_verified"}:
            raise ValueError("missing Explorer proof")
        if cap.skill_id == CREATE and not self._created and outcome == "unverified" and local.in_directory:
            world.facts["files.can_create"] = EvidenceFact(
                key="files.can_create", value=True, observation_id=world.observation_id)
        if cap.skill_id == FIND and local.search_query_entered is False and not local.stopped:
            world.facts["files.can_type"] = EvidenceFact(
                key="files.can_type", value=True, observation_id=world.observation_id)
        if cap.skill_id == FIND and cap.optional_submission(local, **binding, already_submitted=self._submitted):
            world.facts["files.can_submit"] = EvidenceFact(
                key="files.can_submit", value=True, observation_id=world.observation_id)
        return data, world, targets

    def _remember(self, data, world, targets):
        super()._remember(data, world, targets)
        ev = data.get("explorer_evidence")
        if self.profile.skill_id == CREATE and ev:
            self._artifact = ev["artifact_ref"], ev["observed_parent_ref"]
            self._created = True

    def _result_status(self, result, after, action):
        if self._supervised is not None:
            if not self._flight_slot or self._supervised.verify_settlement(
                    action, result, after, current_slot_ref=self._flight_slot) is not True:
                raise ValueError("D rejected Explorer settlement")
        if result["status"] == "partial_creation":
            ev = after.get("explorer_evidence")
            if (action["op"] not in {"choose_new_folder", "fill_folder_name", "confirm_folder_name"}
                    or not ev or ev["stage"] != "created_pending_name"
                    or result.get("explorer_evidence") != ev
                    or result["observation_after"] != after["observation_id"]):
                raise ValueError("unlinked partial creation")
            # The first mutation can be independently verified even after
            # correction. Settle that operator alone. The revision gate then
            # demands a fresh capture and distinct approvals for the rename.
            if (action["op"] == "choose_new_folder"
                    and result["error_code"] == "unverified"
                    and action["intent_revision"] < self._intent["base_intent_revision"] + 1):
                return "completed"
            return "cancelled"
        return super()._result_status(result, after, action)

    def dispatch(self, proposal, *, authorize_and_start):
        with self._lock:
            def start(action, decision):
                # Keep the original slot even if start throws or D later corrects it.
                self._flight_slot = self._slot()
                return authorize_and_start(action, decision)
            started = super().dispatch(proposal, authorize_and_start=start)
            if started:
                self._submitted |= proposal["op"] == "submit_search"
                self._created |= proposal["op"] == "choose_new_folder"
            return started

    def snapshot(self):
        snap = super().snapshot()
        if snap.status == "succeeded" and self._supervised:
            with self._lock:
                snap = super().snapshot()
                if snap.status == "succeeded" and self.state()["status"] != "completed":
                    raise ValueError("missing verified Explorer terminal state")
        return snap

    def _task_state(self, message):
        ev = self._last.get("explorer_evidence")
        if ev and ev["stage"] == "created_pending_name" and message["status"] in {"blocked", "cancelled"}:
            message.update(status="partial_creation", completed_steps=2 + int(
                self._world.known_values().get(fact_key("name_entered", "folder_name")) == self._slot()),
                pending_approval=None, explorer_evidence=ev)
        elif (ev and message["status"] in {"completed", "cancelled"}
              and ev["stage"] in {"folder_final", "search_verified"}
              and ev["observed_name_ref"] == self._slot()):
            n = 4 if self.profile.skill_id == CREATE else 2 + int(self._submitted)
            message.update(status="completed", completed_steps=n, total_steps=n,
                           pending_approval=None, explorer_evidence=ev)
        elif self._created and message["status"] == "cancelled":
            message["status"] = "blocked"
        state = super()._task_state(message)
        if self._supervised and state["status"] in {"completed", "partial_creation"}:
            if self._inflight or self._supervised.verify_state(state, self._last) is not True:
                raise ValueError("unsettled Explorer state")
        return state
