"""Track A Explorer implementation of C's RuntimePort, using the v0.4 wire shape."""

from concurrent.futures import Future, ThreadPoolExecutor
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from re import fullmatch
from threading import Event, Lock
from time import monotonic
from typing import Callable, Protocol
from uuid import uuid4

from .explorer import Box, ExplorerAdapter, ExplorerApproval, ExplorerResult, ExplorerSnapshot, OPERATIONS
from .runtime import ACTION_IDENTITY, Refused
from .skyglide_contracts import PLANS, utc


_CREATE = "files.create_folder"
_FIND = "files.find_file"
_CREATED = "explorer_folder_created"
_APPROVAL_IDENTITY = tuple(key for key in ACTION_IDENTITY if key != "window_id") + (
    "approval_id", "observation_id",
)
_CREATE_STEPS = (
    ("open_new_menu", "click", None, None, "menu_visible", False),
    ("choose_new_folder", "click", None, None, _CREATED, True),
    ("fill_folder_name", "type_text", "folder_name", None, "name_entered", True),
    ("confirm_folder_name", "press_key", None, "Enter", "folder_exact_name", True),
)
_SEARCH_STEPS = tuple(
    (step["op"], step["action_type"], step["parameter"], step["key"], step["expected_effect"],
     step["op"] == "submit_search")
    for step in PLANS[_FIND]["steps"]
)
_ROLES = {operation.target: operation.role for operation in OPERATIONS.values()}


class ExecutableContract(Protocol):
    def validate(self, message: dict) -> dict:
        """Raise when a message is invalid or its capability is blocked."""


@dataclass(frozen=True)
class _Captured:
    message: dict
    targets: dict[str, tuple[str, tuple[tuple[int, ...], Box]]]
    revision: int


@dataclass(frozen=True)
class _Run:
    action: dict
    slot_ref: str
    future: Future[tuple[ExplorerResult, int]]


def _ref(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


def _check_ref(value: str, prefix: str):
    if not isinstance(value, str) or not fullmatch(f"{prefix}_[0-9a-f]{{3,32}}", value):
        raise ValueError(f"invalid_{prefix}_reference")


class ExplorerRuntimePort:
    """Bridge one approved Explorer task to the runtime driver.

    Only the trusted local host binds the literal and checks the origin of an
    approval. The configured contract's executable validator is authoritative.
    """

    def __init__(self, adapter: ExplorerAdapter, task_id: str, window_id: str, scope_ref: str, *,
                 contract: ExecutableContract, check_approval: Callable[[dict, dict], bool],
                 skill_version: int = 1, clock=lambda: datetime.now(timezone.utc)):
        for value, prefix in ((adapter.session_id, "session"), (task_id, "task"),
                              (window_id, "win"), (scope_ref, "scope")):
            _check_ref(value, prefix)
        self._adapter = adapter
        self._task_id, self._window_id, self._scope_ref = task_id, window_id, scope_ref
        self._skill_version = skill_version
        self._contract, self._check_approval, self._clock = contract, check_approval, clock
        self._lock = Lock()
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="explorer-action")
        self._latest: _Captured | None = None
        self._run: _Run | None = None
        self._intent, self._plan, self._slot = 0, 0, None
        self._closed = False
        self._stopped = False
        self._used = set()
        self._slot_values = {}
        self._refs = {}
        self._size = None

    def set_intent(self, intent_revision: int, plan_revision: int, slot_ref: str, value: str):
        """Bind the current local slot after the host accepts a new intent revision."""
        _check_ref(slot_ref, "slot")
        with self._lock:
            if self._closed or self._stopped or intent_revision <= self._intent or plan_revision < max(1, self._plan):
                raise Refused("stale_intent")
            if self._slot_values.get(slot_ref, value) != value:
                raise Refused("slot_binding_changed")
            self._adapter.set_intent(intent_revision, slot_ref, value)
            self._slot_values[slot_ref] = value
            self._intent, self._plan, self._slot = intent_revision, plan_revision, slot_ref
            self._latest = None

    def capture(self) -> dict:
        with self._lock:
            if self._closed or self._run is not None or self._slot is None:
                raise Refused("capture_not_ready")
        snapshot = self._adapter.capture()
        with self._lock:
            if self._closed or self._run is not None or snapshot.observed.revision != self._intent:
                raise Refused("capture_invalidated")
            self._latest = self._observation(snapshot)
            return deepcopy(self._latest.message)

    def authorize_and_start(self, action: dict, approval: dict | None) -> bool:
        action, approval = deepcopy(action), deepcopy(approval)
        with self._lock:
            if self._closed or self._stopped or self._run is not None:
                return False
            try:
                local, target = self._authorize(action, approval)
            except (Refused, ValueError, KeyError, TypeError):
                return False
            decided, started = Event(), Event()

            def on_commit():
                started.set()
                decided.set()

            def execute():
                started_at = monotonic()
                try:
                    result = self._adapter.execute(
                        local, ExplorerApproval(local, True) if approval is not None else None,
                        grounded_target=target, before_commit=lambda: self._check_expiry(action),
                        on_commit=on_commit,
                    )
                    elapsed = min(300000, round((monotonic() - started_at) * 1000))
                    return result, elapsed
                finally:
                    decided.set()

            self._used.add(action["action_id"])
            self._plan = action["plan_revision"]
            run = _Run(action, local.slot_ref, self._worker.submit(execute))
            self._run = run
        decided.wait()
        if started.is_set():
            return True
        # A search can settle independently while the optional Enter proposal
        # is pending. Publish that evidence without sending a redundant key.
        try:
            result, _ = run.future.result()
        except BaseException:
            with self._lock:
                self._run = None
            raise
        if not result.effect_verified:
            with self._lock:
                self._run = None
        return result.effect_verified

    def _authorize(self, action, approval):
        self._validate(action, "Action")
        latest = self._latest
        if (latest is None or latest.revision != self._intent
                or action["intent_revision"] != self._intent or action["plan_revision"] < self._plan
                or action["observation_id"] != latest.message["observation_id"]
                or action["window_id"] != self._window_id or action["task_id"] != self._task_id
                or action["skill_id"] != self._adapter.skill or action["skill_version"] != self._skill_version
                or action["action_id"] in self._used):
            raise Refused("stale_or_out_of_scope_action")
        steps = _CREATE_STEPS if self._adapter.skill == _CREATE else _SEARCH_STEPS
        index = action["step_index"]
        if not 0 <= index < len(steps):
            raise Refused("unsupported_step")
        op, kind, param, key, effect, required = steps[index]
        params = {param: self._slot} if param else {}
        if (action["op"], action["action_type"], action["parameters"], action["key"],
                action["expected_effect"], action["requires_approval"]) != (op, kind, params, key, effect, required):
            raise Refused("unsupported_step")
        target, grounding = latest.targets[OPERATIONS[op].target]
        if target != action["target_element_id"]:
            raise Refused("target_missing")
        now = self._check_expiry(action)
        frame_time = utc(latest.message["timestamp"])
        if not frame_time <= utc(action["timestamp"]) <= now or (now - frame_time).total_seconds() > 30:
            raise Refused("stale_observation")
        if required:
            self._validate(approval, "ApprovalDecision")
            if (approval["decision"] != "approved"
                    or any(approval.get(field) != action[field] for field in _APPROVAL_IDENTITY)
                    or not utc(action["timestamp"]) <= utc(approval["timestamp"]) <= now
                    or self._check_approval(deepcopy(action), deepcopy(approval)) is not True):
                raise Refused("invalid_approval")
        elif approval is not None or action["approval_id"] is not None:
            raise Refused("unexpected_approval")
        return self._adapter.propose(op), grounding

    def _check_expiry(self, action):
        now = self._clock()
        if now >= utc(action["expires_at"]):
            raise Refused("expired_action")
        return now

    def _validate(self, message, kind):
        if (not isinstance(message, dict) or message.get("message_type") != kind
                or message.get("schema_version") != "0.4"
                or message.get("session_id") != self._adapter.session_id):
            raise Refused("wrong_wire_message")
        candidate = deepcopy(message)
        if self._contract.validate(candidate) != message:
            raise Refused("contract_rejected_message")

    def _header(self, kind):
        return {"schema_version": "0.4", "session_id": self._adapter.session_id, "message_type": kind,
                "timestamp": self._clock().strftime("%Y-%m-%dT%H:%M:%SZ")}

    def _reference(self, kind, key):
        return self._refs.setdefault((kind, key), _ref(kind))

    def _observation(self, snapshot: ExplorerSnapshot) -> _Captured:
        observed = snapshot.observed
        size = snapshot.size or self._size
        if size is None or not all(0 < edge <= 32768 for edge in size):
            raise Refused("approved_window_size_unavailable")
        self._size = size
        obs_id = _ref("obs")
        facts = {}
        if "files_new_folder" in snapshot.targets:
            facts["menu_visible"] = {}
        if observed.name_entered:
            facts["name_entered"] = {"folder_name": snapshot.slot_ref}
        if observed.search_focused:
            facts["element_is_focused"] = {}
        if observed.search_query_entered:
            facts["query_entered"] = {"filename": snapshot.slot_ref}
        proof = snapshot.proof
        evidence = None
        if proof is not None:
            evidence = {
                "stage": proof.stage, "scope_ref": self._scope_ref,
                "artifact_ref": self._reference("artifact", proof.identity),
                "observed_name_ref": proof.name_slot or self._reference("slot", (proof.identity, proof.path.name)),
                "observed_parent_ref": self._reference("dir", proof.path.parent),
                "observation_id": obs_id, "independent_match_count": 1,
            }
            if proof.stage == "created_pending_name":
                facts[_CREATED] = {}
            elif proof.stage == "folder_final":
                facts["folder_exact_name"] = {"folder_name": proof.name_slot}
            else:
                facts["document_found"] = {"filename": proof.name_slot}
        targets = {key: (_ref("el"), grounding) for key, grounding in snapshot.targets.items()}
        width, height = size
        message = {
            **self._header("Observation"), "observation_id": obs_id, "active_app": "files",
            "window_id": self._window_id, "screenshot_ref": None,
            "screen_size": {"width": width, "height": height}, "capture_scope": "approved_window",
            "conditions": ["app_is_open"] if snapshot.scoped_view else [],
            "facts": [dict(predicate=key, arguments=value) for key, value in facts.items()],
            "elements": [dict(element_id=element, control_id=key, role=_ROLES[key],
                              bbox=list(grounding[1]), enabled=True, confidence=1.0)
                         for key, (element, grounding) in targets.items()],
        }
        if evidence is not None:
            message["explorer_evidence"] = evidence
        self._validate(message, "Observation")
        return _Captured(message, targets, observed.revision)

    def poll_result(self) -> tuple[dict, dict] | None:
        with self._lock:
            run = self._run
            if run is None or not run.future.done():
                return None
            result, elapsed = run.future.result()
            if not (result.dispatched or result.effect_verified):
                return None
            if result.snapshot is None:
                raise Refused("missing_settlement_evidence")
            after = self._observation(result.snapshot)
            message = self._result(run, result, after.message, elapsed)
            self._validate(message, "ActionResult")
            self._latest = after if after.revision == self._intent else None
            self._run = None
            return message, deepcopy(after.message)

    def _result(self, run, result, after, elapsed):
        action = run.action
        evidence = after.get("explorer_evidence")
        observed = result.observed
        expected = action["expected_effect"]
        matching_fact = any(
            fact["predicate"] == expected and all(value == run.slot_ref for value in fact["arguments"].values())
            for fact in after["facts"]
        )
        stopped = self._stopped or observed.stopped
        interrupted = stopped or self._intent != action["intent_revision"]
        if interrupted and evidence and evidence["stage"] == "created_pending_name":
            status, error = "partial_creation", "cancelled" if stopped else "unverified"
        elif matching_fact:
            status, error = "success", None
        else:
            # A started action with uncertain evidence remains unverified even
            # after STOP. The fresh Observation accompanies the wire result.
            status, error = "failed", "unverified"
        message = {
            **self._header("ActionResult"), **{key: action[key] for key in
                                              ("task_id", "action_id", "intent_revision", "plan_revision")},
            "status": status, "error_code": error, "observation_before": action["observation_id"],
            "observation_after": after["observation_id"] if status != "failed" else None,
            "execution_time_ms": elapsed,
        }
        if status == "partial_creation":
            message["explorer_evidence"] = deepcopy(evidence)
        return message

    def request_cancel(self, identity: dict) -> bool:
        with self._lock:
            run = self._run
            if run is None or run.future.done() or any(identity.get(key) != run.action[key] for key in ACTION_IDENTITY):
                return False
            self._stopped = True
            self._adapter.stop()
            return True

    def stop(self):
        """Trusted STOP binding for a task, including between native actions."""
        with self._lock:
            self._stopped = True
            self._adapter.stop()

    def close(self):
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._adapter.stop()
        self._worker.shutdown(wait=True)
        self._adapter.close()
