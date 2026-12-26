"""Runtime-facing C integration using the single TaskBrain scheduler.

This is a *sandbox* v0.3 profile, since D's received catalog disables live
execution. A's actual desktop adapter and authenticated policy/slot service
are dependencies. No dynamic model output or JSON Action is itself authority.
"""
from __future__ import annotations
from copy import deepcopy
import sqlite3
from datetime import datetime, timedelta, timezone
from threading import RLock
from uuid import uuid4

from .catalog_session import CatalogSession, CatalogDecision
from .logic import holds_all
from .models import Condition
from .wire_v03 import WireContract, SkillProfile, decode_observation, utc, stamp


class WireSession:
    """One task, one approved skill version, one approved window.

    The runtime must share the short, synchronous authorization+start gate.
    Returns a proposal for UI rendering, never an independently queued command.
    A can report a completed action even after cancellation/input revision: the
    old side effect must be reconciled, not replayed or hidden.
    """
    wire_version = "0.3"
    catalog_session = CatalogSession

    def __init__(self, task, *, contract: WireContract, catalog, profile: SkillProfile,
                 session_id: str, window_id: str, trusted_observation, slot_authority,
                 evidence_slot_authority, approval_authority, reference_authority=None,
                 clock=lambda:datetime.now(timezone.utc), max_age_s=20, control_context=None):
        if not 0 < max_age_s <= 30:
            raise ValueError("invalid observation freshness limit")
        if not isinstance(profile, SkillProfile) or profile.wire_version != self.wire_version:
            raise ValueError("wire session and skill version mismatch")
        if (task._application,task._scope_id)!=(profile.application,profile.scope_id):
            raise ValueError("profile and task scope mismatch")
        self._task, self.contract, self.profile=task,contract,profile
        self.session_id,self.window_id=session_id,window_id
        self._clock,self._max_age=clock,max_age_s
        self._control_context = control_context
        self._trusted_observation,self._slot_authority=trusted_observation,slot_authority
        self._evidence_slot_authority=evidence_slot_authority
        self._approval_authority,self._reference_authority=approval_authority,reference_authority
        self._lock=RLock()
        self._last,self._world,self._targets=None,None,{}
        self._reference_stale = False
        self._clock_ms=-1
        self._pending=None       # (internal ActionLease, wire proposal)
        self._inflight=None      # exact dispatched pair, even after input/cancel
        self._approval=None
        self._intent=None
        self._denied=False
        self._last_verified_indices=set()
        self._used_slots=set()
        self._template_inflight=None
        self.learning_error=False
        self._session=self.catalog_session(task,catalog=catalog,session_id=session_id,
            fixture_runtime=True,slot_authority=slot_authority,
            resolve_binding=self._resolve_profile,
            reference_authority=self._check_reference,skill_version=profile.version)

    @staticmethod
    def review_explorer_evidence(profile, **context):
        """Offline draft comparison only. Never settles a v0.3 action."""
        from .explorer_review import check_evidence
        return check_evidence(profile, **context)

    def _resolve_profile(self,event,ops):
        expected={t.transition_id for t in self.profile.operators}
        if not self.profile.current() or event.skill_id!=self.profile.skill_id or {t.transition_id for t in ops}!=expected:
            return None
        return self.profile.goal

    @property
    def history(self):
        return self._task.history

    @property
    def task_id(self):
        return self._task.snapshot().task_id

    def _now(self):
        t=self._clock()
        if t.tzinfo is None:
            raise ValueError("clock requires timezone")
        return t.astimezone(timezone.utc)

    def _check_reference(self,event):
        ref=event.references
        if ref is None:
            return True
        if self._reference_stale or self._last is None or ref.observation_id!=self._last["observation_id"]:
            return False
        if not self._fresh(self._last):
            return False
        if ref.element_id is None:
            return True
        # Presence alone does not resolve a user's deictic meaning. D must
        # attest the referenced element and semantic intent before accepting.
        controls = {step["control_id"] for step in self.profile.steps}
        return (any(cid in controls and eid == ref.element_id for cid, eid in self._targets.items())
                and self._reference_authority is not None
                and self._reference_authority(event, deepcopy(self._last)) is True)

    def _fresh(self,msg):
        # The wire format is second precision; future-stamped frames are refused.
        age=(self._now()-utc(msg["timestamp"])).total_seconds()
        return 0<=age<self._max_age

    def _decode(self,raw,*,settlement=False):
        data=self.contract.validate(raw,"Observation")
        if not self._fresh(data):
            raise ValueError("stale observation")
        physical=int(utc(data["timestamp"]).timestamp()*1000)
        if self._last is not None and utc(data["timestamp"])<utc(self._last["timestamp"]):
            raise ValueError("observation time reversal")
        # v0.3 timestamp resolution is one second. Keep a strict logical
        # ordering for same-second observations, but use physical timestamps
        # for freshness/expiration. Never stretch time into another second.
        logical=max(physical,self._clock_ms+1)
        if logical>=physical+1000:
            raise ValueError("observation sequence exceeds wire resolution")
        world,targets=decode_observation(self.contract,data,profile=self.profile,
             session_id=self.session_id,window_id=self.window_id,
             trusted_observation=self._trusted_observation,
             slot_authority=lambda ref:self._evidence_slot_authority(self.session_id,self.task_id,ref),
             logical_timestamp_ms=logical, control_context=self._control_context)
        return data,world,targets

    def _remember(self,data,world,targets):
        self._reference_stale = False
        self._clock_ms=world.timestamp_ms
        self._last,self._world,self._targets=data,world,targets

    def begin_input(self):
        # Close the scheduler immediately before ASR/model resolution. Old
        # display proposals are cleared, but an already started action remains.
        epoch=self._session.begin_input()
        with self._lock:
            self._pending=self._approval=None
        return epoch

    def submit_intent(self,payload,*,input_epoch):
        with self._lock:
            event=self.contract.validate(payload,"IntentUpdate")
            if event["skill_id"]!=self.profile.skill_id:
                raise ValueError("changing skill/application requires a separate task")
            if not self._fresh(event):
                raise ValueError("stale input resolution")
            old=self._intent
            # All parameters are complete (not a patch). Previously abandoned
            # handles cannot reappear across later revisions as fresh values.
            if old and event["update_type"]=="modify" and event["parameters"]==old["parameters"]:
                return CatalogDecision(status="invalid",skill_id=event["skill_id"])
            if old and event["update_type"]=="modify" and any(
                value!=old["parameters"].get(key) and value in self._used_slots
                for key,value in event["parameters"].items()):
                return CatalogDecision(status="invalid",skill_id=event["skill_id"])
            verdict=self._session.submit(event,input_epoch=input_epoch)
            if verdict.status in {"accepted_fixture","cancelled"}:
                if verdict.status != "cancelled":
                    self._intent=event
                self._used_slots.update(event["parameters"].values())
                self._pending=self._approval=None
                self._last_verified_indices.clear()
            return verdict

    def invalidate_observation(self):
        with self._lock:
            self._reference_stale = True
            if not self._task.controller.invalidate_observation():
                return False
            self._pending = self._approval = None
            self._targets = {}
            return True

    def capture_token(self):
        return self._session.observation_token()

    def observe(self,raw,*,capture_token):
        with self._lock:
            data,world,targets=self._decode(raw)
            self._task.controller.observe(world,capture_token=capture_token)
            self._remember(data,world,targets)
            self._pending=self._approval=None

    def propose(self):
        with self._lock:
            if self._denied or self._last is None or not self._fresh(self._last):
                return None
        # Search does not hold our UI lock. The existing controller checks
        # generations after search; a simultaneous input invalidates it.
        lease=self._session.next_action()
        if lease is None:
            return None
        with self._lock:
            snap=self._task.snapshot()
            if (self._last is None or lease.observation_id!=self._last["observation_id"] or
                    snap.pending_action_id!=lease.action_id or not self._fresh(self._last)):
                return None
            if self._pending and self._pending[0].action_id==lease.action_id:
                return deepcopy(self._pending[1]) if self._unexpired(self._pending[1]) else None
            i=self.profile.step_index(lease.transition.action)
            step=self.profile.steps[i]
            target=self._targets.get(step["control_id"])
            if target is None:
                return None
            parameters={step["parameter"]:lease.transition.action.arguments[step["parameter"]]} if step["parameter"] else {}
            requires=self.profile.requires_approval(i)
            now=self._now()
            expiry=min(now+timedelta(seconds=20),utc(self._last["timestamp"])+timedelta(seconds=self._max_age))
            if expiry<=now or stamp(expiry)<=stamp(now):
                return None
            msg=dict(schema_version=self.wire_version,message_type="Action",session_id=self.session_id,
                timestamp=stamp(now),task_id=self.task_id,intent_revision=lease.intent_revision,
                plan_revision=lease.plan_revision,action_id="act_"+lease.action_id.replace("-",""),
                observation_id=lease.observation_id,skill_id=self.profile.skill_id,skill_version=self.profile.version,
                step_index=i,window_id=self.window_id,target_element_id=target,op=step["op"],
                action_type=step["action_type"],parameters=parameters,key=step["key"],
                expected_effect=step["expected_effect"],requires_approval=requires,
                approval_id="approval_"+uuid4().hex if requires else None,expires_at=stamp(expiry))
            self._pending=lease,self.contract.validate(msg,"Action")
            self._approval=None
            return deepcopy(msg)

    def _unexpired(self,msg):
        return self._last is not None and self._fresh(self._last) and self._now()<utc(msg["expires_at"])

    def current_approval(self, proposal):
        """Read-only display check, including expiry while the worker sleeps."""
        with self._lock:
            return (self._pending is not None and self._approval is None
                    and proposal == self._pending[1] and proposal["requires_approval"]
                    and self._unexpired(proposal)
                    and self._task.snapshot().pending_action_id == self._pending[0].action_id)

    def approve(self,decision):
        """D supplies independently authenticated consent for precisely one proposal."""
        with self._lock:
            decision=self.contract.validate(decision,"ApprovalDecision")
            if self._pending is None or self._approval is not None:
                return False
            lease,msg=self._pending
            fields=("session_id","task_id","intent_revision","plan_revision","action_id",
                    "observation_id","approval_id")
            if (not msg["requires_approval"] or not self._unexpired(msg) or
                not all(decision[k]==msg[k] for k in fields) or
                not self._fresh(decision) or utc(decision["timestamp"])<utc(msg["timestamp"]) or
                self._task.snapshot().pending_action_id!=lease.action_id or
                not self._approval_authority(decision,msg)):
                return False
            if decision["decision"]=="denied":
                self._denied=True
                self._task.stop()
                self._pending=self._approval=None
                return True
            self._approval=deepcopy(decision)
            return True

    def dispatch(self,proposal,*,authorize_and_start):
        """A's trusted runtime must: re-resolve target and slots, recheck
        window, current screen/input, privacy and policy, and start exactly
        one action immediately under this gate. Do NOT enqueue and execute
        later. True means started; False means definitely not started.
        """
        with self._lock:
            if self._pending is None or self._inflight is not None:
                return False
            lease,msg=self._pending
            if (proposal!=msg or not self._unexpired(msg) or
                    (msg["requires_approval"] and self._approval is None) or
                    not all(self._slot_authority(self.session_id,self.task_id,ref)
                            for ref in self._intent["parameters"].values())):
                return False
            refused_release = False
            def start(_lease):
                nonlocal refused_release
                if not self._unexpired(msg):
                    return False
                # A owns permissions and physical click atomicity.
                refused_release = True
                def release():
                    nonlocal refused_release
                    refused_release = False
                    return authorize_and_start(deepcopy(msg), deepcopy(self._approval))
                return self.profile.start_if_current(release)
            # Retain identity before callback: a thrown error is ambiguous and
            # must be reconciled with an actual fresh observation, not retried.
            self._inflight=self._pending
            originals=[original for original,bound in self._task._catalog_bindings
                       if bound.transition_id==lease.transition.transition_id]
            self._template_inflight=originals[0] if len(originals)==1 else None
            try:
                started=self._session.dispatch_fixture(lease,start_authorized_fixture=start)
            except Exception:
                if self._task.snapshot().in_flight_action_id is None:
                    self._inflight=self._template_inflight=None
                self._pending=self._approval=None
                raise
            self._pending=self._approval=None
            if not started:
                self._inflight=self._template_inflight=None
                if refused_release:
                    self.stop()
            return started

    def _result_status(self, result, after, action):
        return {"success":"completed","failed":"failed","blocked":"failed",
                "cancelled":"cancelled"}[result["status"]]

    def settle(self,result,after,*,learning_storage_authorized=False):
        """Link exact action and independently attested post-state. A failed
        run also needs a fresh observation for reconciliation; v0.3 permits
        null observation_after in failure, but never in reported success.
        """
        with self._lock:
            r=self.contract.validate(result,"ActionResult")
            if not self._inflight:
                raise ValueError("no running action to reconcile")
            lease,msg=self._inflight
            fields=("session_id","task_id","intent_revision","plan_revision","action_id")
            if any(r[k]!=msg[k] for k in fields) or r["observation_before"]!=msg["observation_id"]:
                raise ValueError("result identity or revision mismatch")
            data,world,targets=self._decode(after,settlement=True)
            if (utc(data["timestamp"])<utc(msg["timestamp"]) or
                utc(r["timestamp"])<utc(data["timestamp"]) or
                utc(r["timestamp"])>self._now() or
                (r["observation_after"] is not None and r["observation_after"]!=data["observation_id"]) or
                (r["status"]=="success" and r["observation_after"]!=data["observation_id"])):
                raise ValueError("result observation or ordering mismatch")
            outcome=self._session.finish_action(action_id=lease.action_id,
                 intent_revision=lease.intent_revision,plan_revision=lease.plan_revision,
                 status=self._result_status(r, data, msg),
                 after=world)
            self._inflight=None
            self._remember(data,world,targets)
            if outcome.outcome=="verified" and lease.intent_revision==self._task.snapshot().intent_revision:
                self._last_verified_indices.add(msg["step_index"])
            # Store only template-level feedback (no bound task slots).
            if learning_storage_authorized and r["status"]=="success" and outcome.outcome in {"verified","mismatch"}:
                try:
                    self._record_feedback(lease,outcome.outcome)
                except (ValueError, OSError, sqlite3.Error):
                    # Action has settled; never ask caller to retry execution.
                    self.learning_error=True
            self._template_inflight=None
            return outcome

    def _record_feedback(self,lease,outcome):
        original=self._template_inflight
        if original is not None:
            with self._task._brain._store() as db:
                db.record_rule_feedback(original.transition_id,original.revision,
                                        lease.action_id,outcome,approved_for_storage=True)

    def _task_state(self, message):
        return self.contract.validate(message, "TaskState")

    def state(self):
        """Wire status for D. Detailed internal status is available via snapshot.
        completed_steps counts currently satisfied/verified logical stages, not
        number of clicks. The v0.3 success status requires all logical stages.
        """
        with self._lock:
            if self._intent is None or self._last is None:
                return None
            snap=self._task.snapshot()
            pending=self._pending[1] if self._pending else None
            status={"succeeded":"completed","cancelled":"cancelled","no_plan":"blocked",
                    "budget_exhausted":"blocked","needs_review":"blocked"}.get(snap.status,"executing")
            if self._denied:
                status="blocked"
            elif pending and pending["requires_approval"] and self._approval is None and self._unexpired(pending):
                status="awaiting_approval"
            total=len(self.profile.steps)
            return self._task_state(dict(schema_version=self.wire_version,message_type="TaskState",
                session_id=self.session_id,timestamp=stamp(self._now()),task_id=self.task_id,
                intent_revision=snap.intent_revision,plan_revision=snap.plan_revision,status=status,
                skill_id=self.profile.skill_id,skill_version=self.profile.version,
                parameters=self._intent["parameters"],active_app=self.profile.application,
                completed_steps=total if status=="completed" else len(self._last_verified_indices),
                total_steps=total,success_conditions=self.profile._message["expected_effects"],
                pending_approval=pending["approval_id"] if status=="awaiting_approval" else None,
                last_observation_id=self._last["observation_id"]))

    def snapshot(self):
        return self._task.snapshot()

    def in_flight_identity(self):
        """Minimal wire identity for a trusted host cancellation hook.

        A may have settled by the time the request arrives: its hook must
        match this exact action and never cancel a different task/action.
        No raw values, slots, or screen data leave this method.
        """
        with self._lock:
            if self._inflight is None:
                return None
            msg=self._inflight[1]
            return {key:msg[key] for key in ("session_id","task_id","window_id",
                        "action_id","intent_revision","plan_revision")}

    def stop(self):
        self._task.stop()
        with self._lock:
            self._pending=self._approval=None
