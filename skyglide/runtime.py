"""Track A. Execute one locally released proposal and verify its effect."""

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from time import monotonic, sleep
from typing import Callable, Protocol
from uuid import uuid4

from .skyglide_contracts import PLANS, ROLES, utc, validate_message


FOLDER_SKILL = "bookmarks.create_folder"
FOLDER_STEPS = PLANS[FOLDER_SKILL]["steps"]
RESULT_STATUS = {"cancelled": "cancelled", "policy_denied": "blocked"}
ACTION_IDENTITY = (
    "session_id", "task_id", "window_id", "action_id", "intent_revision", "plan_revision",
)


class Refused(RuntimeError):
    """A safe contract error code for a runtime failure."""


@dataclass(frozen=True)
class Control:
    identity: tuple[int, ...]
    box: tuple[int, int, int, int]
    enabled: bool = True
    value: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class BookmarkView:
    size: tuple[int, int]
    controls: dict[str, Control]
    bar_selected: bool
    folder_names: tuple[str, ...] = field(default=(), repr=False)
    folder_menu_from_bar: bool = False


class BookmarkBackend(Protocol):
    def read(self) -> BookmarkView: ...

    def perform(self, before: BookmarkView, control_id: str, text: str | None,
                approved: bool, commit: Callable[[], None]) -> None: ...


class FolderRuntime:
    """One task in an approved window. Release and task updates stay in the local host."""

    def __init__(self, backend: BookmarkBackend, session_id: str, window_id: str, task_id: str,
                 clock=lambda: datetime.now(timezone.utc)):
        self.backend = backend
        self.session_id, self.window_id, self.task_id = session_id, window_id, task_id
        self.clock = clock
        self._desktop = Lock()
        self._state = Lock()
        self._revision = (0, 0)
        self._slot: tuple[str, str] | None = None
        self._closed = False
        self._used: set[str] = set()
        self._pending: tuple[dict, bool] | None = None
        self._latest: tuple[dict, BookmarkView] | None = None
        self._cancelled_action: str | None = None

    def set_intent(self, intent_revision: int, plan_revision: int, slot_ref: str, name: str):
        """Called by the local host after accepting an intent or replan."""
        with self._state:
            revision = (intent_revision, plan_revision)
            if (self._closed or revision == self._revision or min(revision) < 1
                    or any(new < old for new, old in zip(revision, self._revision))):
                raise ValueError("invalid_revision")
            if not name.strip() or any(ord(char) < 32 for char in name):
                raise ValueError("invalid_folder_name")
            if intent_revision == self._revision[0] and self._slot != (slot_ref, name):
                raise ValueError("slot_change_requires_intent_revision")
            self._revision, self._slot = revision, (slot_ref, name)
            self._pending = self._latest = None

    def cancel(self):
        """Barge-in or disconnect invalidates any action that has yet to commit."""
        with self._state:
            self._closed = True
            self._pending = self._latest = self._slot = None

    def cancel_action(self, identity: dict) -> bool:
        """Invalidate the exact release until its physical commit point."""
        with self._state:
            if self._pending is None:
                return False
            action, _ = self._pending
            if identity != {key: action[key] for key in ACTION_IDENTITY}:
                return False
            self._cancelled_action = action["action_id"]
            return True

    def reconcile(self) -> dict:
        """Read actual state after a failed action without reopening task authority."""
        with self._desktop:
            return self._observation(self.backend.read())

    def observe(self) -> dict:
        with self._desktop:
            with self._state:
                revision = self._revision
                slot = self._slot
            view = self.backend.read()
            observation = self._observation(view, slot=slot)
            with self._state:
                if self._closed or self._revision != revision:
                    raise Refused("cancelled")
                self._latest = observation, view
                self._pending = None
            return deepcopy(observation)

    def release(self, action: dict, approval: dict | None = None, *, advance_plan: bool = False):
        """Authorize one exact proposal from the trusted local host.

        Only pass an approval obtained directly from the user's local confirmation UI.
        """
        action = validate_message(deepcopy(action))
        with self._desktop, self._state:
            self._check(action, advance_plan=advance_plan)
            self._pending = None
            if action["requires_approval"]:
                self._check_approval(action, approval)
            self._revision = self._action_revision(action)
            self._pending = action, action["requires_approval"]

    def execute(self, action: dict, *, on_commit: Callable[[], None] | None = None
                ) -> tuple[dict | None, dict]:
        """Return an observation followed by a result. Never retry a side effect."""
        action = validate_message(deepcopy(action))
        if action["message_type"] != "Action":
            raise ValueError("expected_action")
        started = monotonic()
        with self._desktop:
            try:
                observation = self._execute(action, on_commit)
                error = None
            except Refused as exc:
                observation, error = None, str(exc)
            except Exception:
                observation, error = None, "adapter_error"
            finally:
                with self._state:
                    if self._pending is not None and self._pending[0] == action:
                        self._pending = None
        result = {key: action[key] for key in (
            "schema_version", "session_id", "task_id", "intent_revision", "plan_revision",
            "action_id",
        )}
        result.update(
            message_type="ActionResult",
            timestamp=observation["timestamp"] if observation else self._timestamp(),
            status=RESULT_STATUS.get(error, "failed" if error else "success"),
            observation_before=action["observation_id"],
            observation_after=observation["observation_id"] if observation else None,
            execution_time_ms=min(300_000, round((monotonic() - started) * 1000)),
            error_code=error,
        )
        return deepcopy(observation), validate_message(result)

    def _execute(self, action: dict, on_commit: Callable[[], None] | None) -> dict:
        with self._state:
            self._check(action)
            if self._pending is None or self._pending[0] != action:
                raise Refused("policy_denied")
            approved = self._pending[1]
            observation, issued_view = self._latest
            slot_ref, name = self._slot
        committed = False
        try:
            step = FOLDER_STEPS[action["step_index"]]
            control_id = step["control_id"]
            control = issued_view.controls.get(control_id)
            expected_id = next((el["element_id"] for el in observation["elements"]
                                if el["control_id"] == control_id), None)
            if control is None or not control.enabled or action["target_element_id"] != expected_id:
                raise Refused("target_missing")
            before = self.backend.read()
            if before.controls.get(control_id) != control:
                raise Refused("target_missing")
            self._check_stage(before, control_id, name)

            def commit():
                nonlocal committed
                with self._state:
                    self._check(action)
                    self._used.add(action["action_id"])
                    self._latest = self._pending = None
                    committed = True
                    if on_commit is not None:
                        on_commit()

            self.backend.perform(
                before, control_id, name if control_id == "name_input" else None, approved, commit,
            )
            if not committed:
                raise Refused("adapter_error")
            fresh, after = self._wait_for_effect(action, before, name, slot_ref, observation)
            with self._state:
                if self._closed or self._revision != self._action_revision(action):
                    raise Refused("cancelled")
                self._latest = fresh, after
            return fresh
        except Exception:
            if committed and action["op"] == "save":
                raise Refused("unverified") from None
            raise
        finally:
            with self._state:
                self._used.add(action["action_id"])
                self._pending = None
                if self._latest is not None and self._latest[0] is observation:
                    self._latest = None

    def _wait_for_effect(self, action, before, name, slot_ref, previous_observation):
        deadline = monotonic() + 1.5
        while True:
            with self._state:
                if self._closed or self._revision != self._action_revision(action):
                    raise Refused("cancelled")
            after = self.backend.read()
            self._check_time(action, previous_observation)
            fact = self._verify(action["expected_effect"], before, after, name, slot_ref)
            if fact is not None:
                return self._observation(after, fact, slot=(slot_ref, name)), after
            if monotonic() >= deadline:
                raise Refused("unverified")
            sleep(0.05)

    def _check(self, action: dict, *, advance_plan: bool = False):
        if (action["message_type"] != "Action" or action["session_id"] != self.session_id
                or action["task_id"] != self.task_id or action["window_id"] != self.window_id
                or action["skill_id"] != FOLDER_SKILL):
            raise Refused("policy_denied")
        intent, plan = self._action_revision(action)
        bound_intent, bound_plan = self._revision
        if (self._closed or intent != bound_intent or plan < bound_plan
                or (plan != bound_plan and not advance_plan)):
            raise Refused("cancelled")
        if action["action_id"] == self._cancelled_action:
            raise Refused("cancelled")
        if action["action_id"] in self._used:
            raise Refused("policy_denied")
        if self._latest is None or self._latest[0]["observation_id"] != action["observation_id"]:
            raise Refused("target_missing")
        self._check_time(action, self._latest[0])
        if self._slot is None:
            raise Refused("policy_denied")
        if action["op"] == "fill_name" and action["parameters"]["folder_name"] != self._slot[0]:
            raise Refused("policy_denied")

    def _check_time(self, action, observation):
        now = self.clock()
        if not utc(observation["timestamp"]) <= utc(action["timestamp"]) <= now:
            raise Refused("timeout")
        if (now >= utc(action["expires_at"])
                or (now - utc(observation["timestamp"])).total_seconds() > 30):
            raise Refused("timeout")

    def _check_approval(self, action: dict, approval: dict | None):
        fields = ("session_id", "task_id", "action_id", "observation_id", "approval_id",
                  "intent_revision", "plan_revision")
        if approval is None:
            raise Refused("policy_denied")
        approval = validate_message(deepcopy(approval))
        if (approval["message_type"] != "ApprovalDecision" or approval["decision"] != "approved"
                or any(approval[key] != action[key] for key in fields)
                or not utc(action["timestamp"]) <= utc(approval["timestamp"]) <= self.clock()):
            raise Refused("policy_denied")

    @staticmethod
    def _action_revision(action):
        return action["intent_revision"], action["plan_revision"]

    @staticmethod
    def _check_stage(view, control_id, name):
        controls = view.controls
        if control_id == "organize" and (not view.bar_selected or "add_folder" in controls):
            raise Refused("unverified")
        if control_id == "add_folder" and (
            not (view.bar_selected or view.folder_menu_from_bar)
            or "name_input" in controls or "save" in controls
        ):
            raise Refused("unverified")
        if control_id in {"name_input", "save"} and not {"name_input", "save"} <= controls.keys():
            raise Refused("target_missing")
        if control_id == "save" and (
            controls["name_input"].value != name or name in view.folder_names
        ):
            raise Refused("unverified")

    @staticmethod
    def _verify(effect, before, after, name, slot_ref):
        controls = after.controls
        dialog_open = {"name_input", "save"} <= controls.keys()
        checks = {
            "menu_visible": "add_folder" in controls and controls["add_folder"].enabled,
            "folder_dialog_visible": dialog_open,
            "name_entered": dialog_open and controls["name_input"].value == name,
            "folder_exact_name": (
                after.bar_selected and not ({"name_input", "save"} & controls.keys())
                and name not in before.folder_names and after.folder_names.count(name) == 1
            ),
        }
        if not checks[effect]:
            return None
        return {
            "predicate": effect,
            "arguments": {"folder_name": slot_ref}
            if effect in {"name_entered", "folder_exact_name"} else {},
        }

    def _timestamp(self):
        return self.clock().strftime("%Y-%m-%dT%H:%M:%SZ")

    def _observation(self, view, fact=None, *, slot=None):
        width, height = view.size
        facts = {fact["predicate"]: fact["arguments"]} if fact else {}
        controls = view.controls
        if "add_folder" in controls and controls["add_folder"].enabled:
            facts.setdefault("menu_visible", {})
        if {"name_input", "save"} <= controls.keys():
            facts.setdefault("folder_dialog_visible", {})
            if slot is not None and controls["name_input"].value == slot[1]:
                facts.setdefault("name_entered", {"folder_name": slot[0]})
        return validate_message({
            "schema_version": "0.3", "message_type": "Observation", "timestamp": self._timestamp(),
            "session_id": self.session_id, "observation_id": f"obs_{uuid4().hex}",
            "active_app": "browser", "window_id": self.window_id, "screenshot_ref": None,
            "screen_size": {"width": width, "height": height}, "capture_scope": "approved_window",
            "conditions": ["app_is_open"] + (["bookmarks_bar_selected"] if view.bar_selected else []),
            "facts": [{"predicate": predicate, "arguments": args}
                      for predicate, args in facts.items()],
            "elements": [
                {"element_id": f"el_{uuid4().hex}", "control_id": key, "role": ROLES[key],
                 "bbox": list(control.box), "enabled": control.enabled, "confidence": 1}
                for key, control in view.controls.items()
            ],
        })
