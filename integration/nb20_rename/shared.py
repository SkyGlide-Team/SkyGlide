"""Opt-in local rename integration using C EventHost and D LocalControl.

The shared v0.3 and supervised Explorer v0.4 skill schemas do not authorize
rename. This isolated profile uses D's existing intent/approval envelopes and
C's host and runtime interfaces with a task-specific validation boundary.
"""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event, RLock
from types import SimpleNamespace
from uuid import uuid4
import re

from intelligence.catalog_contract import IntentUpdateV03
from intelligence.catalog_session import CatalogDecision
from intelligence.event_host import EventHost
from intelligence.runtime_driver import RuntimeDriver
from intelligence.wire_v03 import stamp, utc
from track_d.intent_bridge import TaskSlots
from track_d.live_bridge import EventHostPort, LiveBridge
from track_d.local_control import APPROVAL_IDENTITY, LocalControl

from skyglide.bookmarks_rename import rename_source
from skyglide.runtime import ACTION_IDENTITY, Refused


SKILL = "bookmarks.rename_folder"
PARAMETERS = ("folder_name", "new_folder_name")
COMMAND = re.compile(r'غير اسم مجلد المفضلة "([^"]+)" إلى "([^"]+)"')


def now():
    return datetime.now(timezone.utc)


def ref(prefix):
    return f"{prefix}_{uuid4().hex}"


class RenameRuntimePort:
    """Resolve approved D slots locally and perform one A rename."""

    def __init__(self, backend, profile_file, slots):
        self.backend, self.path, self.slots = backend, Path(profile_file), slots
        if not self.path.is_absolute() or self.path.name != "Bookmarks":
            raise ValueError("expected_host_bound_bookmarks_file")
        self.parameters = None
        self.observation = None
        self.scope = None
        self.cancelled = Event()
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="skyglide-rename")
        self.flight = None

    def capture(self):
        self.observation = self.scope = None
        try:
            names = tuple(self.slots.resolve(self.parameters[key]) for key in PARAMETERS)
            # Verify the approved native window is present before proposing.
            if not self.backend.read().bar_selected:
                raise Refused("policy_denied")
            root, folder = rename_source(self.path, *names)
            self.scope = root["guid"], folder["guid"]
        except (Refused, KeyError, TypeError, ValueError):
            self.scope = None
        self.observation = {"observation_id": ref("obs"), "target_element_id": ref("el"),
                            "rename_available": self.scope is not None}
        return dict(self.observation)

    def authorize_and_start(self, action, approval):
        fields = ("observation_id", "target_element_id")
        if (self.cancelled.is_set() or self.flight is not None or self.scope is None
                or action["parameters"] != self.parameters or self.observation is None
                or any(action[key] != self.observation[key] for key in fields)
                or approval is None or approval.get("decision") != "approved"
                or any(action[key] != approval.get(key) for key in APPROVAL_IDENTITY)
                or now() >= utc(action["expires_at"])):
            return False
        try:
            names = tuple(self.slots.resolve(action["parameters"][key]) for key in PARAMETERS)
        except (KeyError, ValueError):
            return False
        scope = self.scope
        started = Event()

        def expired():
            return (self.cancelled.is_set() or self.slots.closed
                    or self.slots.revision != action["intent_revision"]
                    or now() >= utc(action["expires_at"]))

        def matches(request):
            return (not expired() and (request.old_name, request.new_name) == names
                    and request.window_id == self.backend._window_id
                    and (request.parent_guid, request.folder_guid) == scope)

        def run():
            started.set()
            try:
                self.backend.rename_folder(self.path, *names, approve=matches,
                                           cancelled=expired, expected_scope=scope)
                return "verified"
            except Refused as exc:
                # Save may have started if verification failed. Never retry here.
                return str(exc)
            except Exception:
                return "rename_unverified"

        self.flight = action, self.worker.submit(run)
        started.wait()
        return True

    def poll_result(self):
        if self.flight is None or not self.flight[1].done():
            return None
        action, future = self.flight
        self.flight = None
        outcome = future.result()
        return ({"action_id": action["action_id"], "outcome": outcome},
                {"observation_id": ref("obs"), "verified": outcome == "verified"})

    def request_cancel(self, identity):
        if not self.flight or any(self.flight[0][key] != identity[key] for key in ACTION_IDENTITY):
            return False
        self.cancelled.set()
        return True


class RenameSession:
    """One local reviewed test profile with one semantic rename operation."""

    def __init__(self, port, session_id, task_id, window_id):
        self.port = port
        self.session_id, self.task_id, self.window_id = session_id, task_id, window_id
        self.lock = RLock()
        self.epoch = self.revision = self.plan = 0
        self.status = "idle"
        self.pending = self.decision = self.in_flight = None
        self.observation = None
        self.outcome = None

    @property
    def reconciliation_required(self):
        with self.lock:
            return self.outcome == "rename_unverified"

    def snapshot(self):
        with self.lock:
            return SimpleNamespace(status=self.status, intent_revision=self.revision,
                                   input_epoch=self.epoch, plan_revision=self.plan,
                                   in_flight_action_id=self.in_flight and self.in_flight["action_id"])

    def begin_input(self):
        with self.lock:
            if self.in_flight or self.status in {"cancelled", "succeeded", "blocked"}:
                raise ValueError("rename_task_closed")
            self.epoch += 1
            self.plan += 1
            self.pending = self.decision = None
            self.status = "grounding_intent"
            return self.epoch

    def submit_intent(self, payload, *, input_epoch):
        event = IntentUpdateV03.model_validate(payload)
        with self.lock:
            if (self.status != "grounding_intent" or input_epoch != self.epoch
                    or event.base_intent_revision != self.revision):
                return CatalogDecision(status="stale", skill_id=SKILL)
            if ((event.session_id, event.task_id, event.skill_id) !=
                    (self.session_id, self.task_id, SKILL)
                    or event.update_type != ("modify" if self.revision else "new")
                    or set(event.parameters) != set(PARAMETERS) or event.references is not None
                    or len(set(event.parameters.values())) != 2
                    or not all(self.port.slots.owns(self.session_id, self.task_id, slot)
                               for slot in event.parameters.values())):
                return CatalogDecision(status="invalid", skill_id=SKILL)
            self.revision += 1
            self.port.parameters = dict(event.parameters)
            self.status = "binding_slots"
            return CatalogDecision(status="accepted_fixture", skill_id=SKILL)

    def slots_bound(self, epoch):
        with self.lock:
            if (self.status != "binding_slots" or epoch != self.epoch
                    or self.port.slots.revision != self.revision or self.port.slots.closed):
                return False
            self.status = "awaiting_observation"
            return True

    def capture_token(self):
        with self.lock:
            return self.epoch, self.plan

    def observe(self, observation, *, capture_token):
        with self.lock:
            if (capture_token != self.capture_token() or self.status != "awaiting_observation"
                    or observation != self.port.observation):
                raise ValueError("stale_rename_observation")
            self.observation = observation
            self.status = "ready" if observation["rename_available"] else "no_plan"

    def invalidate_observation(self):
        with self.lock:
            if self.in_flight or self.status not in {"ready", "action_pending", "no_plan"}:
                return False
            self.plan += 1
            self.pending = self.decision = None
            self.status = "awaiting_observation"
            return True

    def propose(self):
        with self.lock:
            if self.status != "ready" or self.pending is not None:
                return deepcopy(self.pending) if self.pending and self._fresh() else None
            issued = now()
            self.pending = dict(
                schema_version="0.3", message_type="Action", session_id=self.session_id,
                task_id=self.task_id, window_id=self.window_id, skill_id=SKILL, op="save",
                action_id=ref("act"), approval_id=ref("approval"), requires_approval=True,
                intent_revision=self.revision, plan_revision=self.plan, timestamp=stamp(issued),
                expires_at=stamp(issued + timedelta(seconds=20)),
                observation_id=self.observation["observation_id"],
                target_element_id=self.observation["target_element_id"],
                parameters=dict(self.port.parameters),
            )
            self.status = "action_pending"
            return deepcopy(self.pending)

    def _fresh(self):
        return self.status == "action_pending" and now() < utc(self.pending["expires_at"])

    def current_approval(self, proposal):
        with self.lock:
            return (self.pending == proposal and self.pending is not None and self._fresh()
                    and self.decision is None)

    def approve(self, decision):
        with self.lock:
            action = self.pending
            if (action is None or not self.current_approval(action)
                    or set(decision) != set(APPROVAL_IDENTITY) | {"message_type", "schema_version",
                                                               "timestamp", "decision"}
                    or decision["message_type"] != "ApprovalDecision"
                    or decision["schema_version"] != action["schema_version"]
                    or decision["decision"] not in {"approved", "denied"}
                    or any(action[key] != decision[key] for key in APPROVAL_IDENTITY)
                    or not utc(action["timestamp"]) <= utc(decision["timestamp"]) <= now()):
                return False
            if decision["decision"] == "denied":
                self.pending = None
                self.status = "blocked"
                self.outcome = "denied"
            else:
                self.decision = deepcopy(decision)
            return True

    def dispatch(self, action, *, authorize_and_start):
        with self.lock:
            if self.pending != action or self.decision is None or not self._fresh():
                return False
            if not authorize_and_start(action, self.decision):
                return False
            self.in_flight = deepcopy(action)
            self.pending = self.decision = None
            self.status = "in_flight"
            return True

    def settle(self, result, after, *, learning_storage_authorized=False):
        with self.lock:
            if self.in_flight is None or result["action_id"] != self.in_flight["action_id"]:
                raise ValueError("wrong_rename_settlement")
            self.in_flight = None
            self.outcome = result["outcome"]
            if self.status != "cancelled":
                self.status = "succeeded" if after["verified"] else "blocked"
            return SimpleNamespace(outcome="verified" if after["verified"] else "unverified")

    def stop(self):
        with self.lock:
            if self.status != "cancelled":
                self.epoch += 1
                self.revision += 1
                self.plan += 1
                self.status = "cancelled"
            self.pending = self.decision = None

    def in_flight_identity(self):
        with self.lock:
            return {key: self.in_flight[key] for key in ACTION_IDENTITY} if self.in_flight else None


class RenameLocalControl(LocalControl):
    """Enable the same D approval UI contract for this single scoped op."""

    def __init__(self, bridge, session):
        super().__init__(bridge)
        self.session = session

    def status(self):
        state = super().status()
        if self.session.reconciliation_required:
            state["requires_reconciliation"] = True
        approval = state["approval"]
        slots = self.bridge.slots
        if approval and approval["skill_id"] == slots.skill_id == SKILL and approval["op"] == "save":
            approval["new_folder_name"] = slots.current_value("new_folder_name")
            approval["can_approve"] = bool(
                approval["folder_name"] and approval["new_folder_name"]
                and approval["intent_revision"] == state["intent_revision"] == slots.revision
            )
        return state


class RenameWorkflow:
    """Trusted local composition. The caller owns authentication and the HWND/profile pair."""

    def __init__(self, backend, profile_file):
        self.slots = TaskSlots(ref("session"), ref("task"), SKILL)
        self.port = RenameRuntimePort(backend, profile_file, self.slots)
        self.session = RenameSession(self.port, self.slots.session_id, self.slots.task_id, ref("win"))
        driver = RuntimeDriver(self.session, self.port, stop_runtime=self.port.cancelled.set)
        self.host = EventHost(driver)
        self.bridge = LiveBridge(EventHostPort(self.host), session_id=self.slots.session_id,
                                 task_id=self.slots.task_id, slots=self.slots)
        self.control = RenameLocalControl(self.bridge, self.session)

    def submit_text(self, text):
        epoch = self.bridge.input_started()
        match = COMMAND.fullmatch(text.strip())
        if match is None or any(not name.strip() or len(name) > 512
                                or any(ord(ch) < 32 for ch in name) for name in match.groups()):
            return "clarify"
        old, new = match.groups()
        if old == new:
            return "clarify"
        receipt = self.bridge.submit_proposal(
            update_type="modify" if self.slots.revision else "new", source="text", epoch=epoch,
            parameters=dict(zip(PARAMETERS, (old, new))),
        )
        if receipt["status"] == "submitted" and self.session.slots_bound(epoch):
            self.host.notify_runtime_result()
            return "submitted"
        return "rejected"


@contextmanager
def supervised_rename(backend, profile_file):
    workflow = RenameWorkflow(backend, profile_file)
    workflow.host.start()
    try:
        yield workflow
    finally:
        workflow.slots.close()
        closed = workflow.host.close(timeout=10)
        workflow.port.worker.shutdown(wait=True)
        if not closed:
            raise RuntimeError("rename_host_requires_reconciliation")
