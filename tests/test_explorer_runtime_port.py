"""Validate the Explorer RuntimePort with a disposable, simulated desktop."""

from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from uuid import uuid4
import json
import os

import pytest

from skyglide.explorer import ExplorerAdapter
from skyglide.explorer_runtime_port import ExplorerRuntimePort
from skyglide.runtime import ACTION_IDENTITY, Refused
from test_explorer import ExplorerBackend


_DRAFT_DIR = os.environ.get("SKYGLIDE_D_DRAFT_DIR")
_C_BASE = os.environ.get("SKYGLIDE_C_BASE")


class TestContract:
    __test__ = False

    def __init__(self, review=None):
        self.review = review
        self.messages = []

    def validate(self, message):
        if self.review is not None:
            self.review.review_shape_only(message)
        self.messages.append(deepcopy(message))
        return message


@pytest.fixture
def draft(monkeypatch):
    if not (_DRAFT_DIR and _C_BASE):
        return None
    monkeypatch.syspath_prepend(_DRAFT_DIR)
    from validator_v04_draft import DraftValidator

    return DraftValidator(_C_BASE, Path(__file__).resolve().parents[1])


class Sandbox:
    def __init__(self, root, draft, skill="files.create_folder", value="Test folder", *, check=None):
        self.backend = ExplorerBackend(root)
        adapter = ExplorerAdapter(self.backend, root, "lab", skill, session_id="session_001", settle_timeout=0.15)
        self.now = datetime.now(timezone.utc).replace(microsecond=0)
        self.port = ExplorerRuntimePort(adapter, "task_001", "win_001", "scope_001",
                                        contract=TestContract(draft), clock=lambda: self.now,
                                        check_approval=check or (lambda action, approval: True))
        self.port.set_intent(1, 1, "slot_001", value)
        self.skill = skill

    def proposal(self, obs, index, *, rev=1, plan=1, slot="slot_001"):
        if self.skill == "files.create_folder":
            step = (
                ("open_new_menu", "files_new_menu", "click", None, "menu_visible", False),
                ("choose_new_folder", "files_new_folder", "click", None, "explorer_folder_created", True),
                ("fill_folder_name", "files_folder_name", "type_text", "folder_name", "name_entered", True),
                ("confirm_folder_name", "files_folder_name", "press_key", None, "folder_exact_name", True),
            )[index]
        else:
            step = (
                ("focus_search", "search_input", "click", None, "element_is_focused", False),
                ("type_filename", "search_input", "type_text", "filename", "query_entered", False),
                ("submit_search", "search_input", "press_key", None, "document_found", True),
            )[index]
        op, control, kind, param, effect, approved = step
        timestamp = "%Y-%m-%dT%H:%M:%SZ"
        return dict(
            schema_version="0.4", session_id=obs["session_id"], message_type="Action",
            timestamp=self.now.strftime(timestamp), task_id="task_001",
            intent_revision=rev, plan_revision=plan, action_id=f"act_{uuid4().hex}",
            observation_id=obs["observation_id"], skill_id=self.skill, skill_version=1,
            step_index=index, window_id=obs["window_id"], op=op, action_type=kind,
            target_element_id=next(el["element_id"] for el in obs["elements"] if el["control_id"] == control),
            parameters={param: slot} if param else {}, key="Enter" if kind == "press_key" else None,
            expected_effect=effect, requires_approval=approved, approval_id=f"approval_{uuid4().hex}" if approved else None,
            expires_at=(self.now + timedelta(seconds=20)).strftime(timestamp),
        )

    @staticmethod
    def approval(action):
        return dict(
            {key: action[key] for key in (
                "schema_version", "session_id", "task_id", "timestamp", "action_id", "observation_id",
                "approval_id", "intent_revision", "plan_revision",
            )}, message_type="ApprovalDecision", decision="approved",
        )

    def execute(self, obs, index, **kwargs):
        action = self.proposal(obs, index, **kwargs)
        assert self.port.authorize_and_start(action, self.approval(action) if action["requires_approval"] else None)
        result, after = settle(self.port)
        assert result["status"] == "success", (result, after)
        assert result["observation_before"] == obs["observation_id"]
        assert result["observation_after"] == after["observation_id"]
        return after


def settle(port):
    deadline = monotonic() + 3
    while monotonic() < deadline:
        value = port.poll_result()
        if value is not None:
            assert port.poll_result() is None
            return value
        sleep(0.01)
    pytest.fail("Explorer action did not settle")


def test_native_mutations_require_bound_approval_and_preserve_identity_through_rename(tmp_path, draft):
    lab = Sandbox(tmp_path, draft)
    with closing(lab.port) as port:
        obs = lab.execute(port.capture(), 0)
        old = lab.proposal(obs, 1)
        assert not port.authorize_and_start(old, None)
        assert not port.authorize_and_start(old, dict(lab.approval(old), action_id="act_ffff"))
        assert not list(tmp_path.iterdir())
        partial = lab.execute(obs, 1)
        assert partial["explorer_evidence"]["stage"] == "created_pending_name"
        filled = lab.execute(partial, 2)
        old_rename = lab.proposal(filled, 3)
        port.set_intent(2, 2, "slot_002", "مجلد المراجعة")
        assert not port.authorize_and_start(old_rename, lab.approval(old_rename))
        with pytest.raises(Refused, match="slot_binding_changed"):
            port.set_intent(3, 3, "slot_002", "Different")
        filled = lab.execute(port.capture(), 2, rev=2, plan=2, slot="slot_002")
        final = lab.execute(filled, 3, rev=2, plan=2, slot="slot_002")
        evidence = final["explorer_evidence"]
        assert evidence["stage"] == "folder_final"
        assert evidence["artifact_ref"] == partial["explorer_evidence"]["artifact_ref"]
        assert evidence["observed_name_ref"] == "slot_002"
        assert [item.name for item in tmp_path.iterdir()] == ["مجلد المراجعة"]
        assert str(tmp_path) not in json.dumps(final)
        assert "مجلد المراجعة" not in json.dumps(final, ensure_ascii=False)


def test_stop_reports_partial_creation_for_exact_inflight_action(tmp_path, draft):
    lab = Sandbox(tmp_path, draft)
    pause = Event()
    with closing(lab.port) as port:
        obs = lab.execute(port.capture(), 0)
        action = lab.proposal(obs, 1)
        lab.backend.after_commit = lambda: pause.wait(2)
        try:
            assert port.authorize_and_start(action, lab.approval(action))
            identity = {key: action[key] for key in ACTION_IDENTITY}
            assert not port.request_cancel(dict(identity, action_id="act_ffff"))
            assert port.request_cancel(identity)
        finally:
            pause.set()
        result, after = settle(port)
        assert result["status"] == "partial_creation"
        assert result["explorer_evidence"] == after["explorer_evidence"]
        assert result["observation_after"] == after["observation_id"]
        assert (tmp_path / "New folder").is_dir()


def test_type_filename_completes_search_without_enter(tmp_path, draft):
    name = "exact-notes.txt"
    lab = Sandbox(tmp_path, draft, "files.find_file", name)
    (tmp_path / name).touch()
    with closing(lab.port) as port:
        obs = lab.execute(port.capture(), 0)
        lab.backend.after_commit = lambda: setattr(lab.backend, "results", (tmp_path / name,))
        found = lab.execute(obs, 1)
        assert {"predicate": "document_found", "arguments": {"filename": "slot_001"}} in found["facts"]
        assert found["explorer_evidence"]["stage"] == "search_verified"
        assert name not in json.dumps(found)
        # A previously issued optional Enter can settle locally as a no-op.
        done = lab.execute(found, 2)
        assert done["explorer_evidence"]["artifact_ref"] == found["explorer_evidence"]["artifact_ref"]
        assert lab.backend.native_calls == ["focus_search", "type_filename"]


def test_execution_refuses_expired_replayed_or_untrusted_actions(tmp_path, draft):
    lab = Sandbox(tmp_path, draft, check=lambda action, approval: False)
    with closing(lab.port) as port:
        obs = port.capture()
        opening = lab.proposal(obs, 0)
        assert port.authorize_and_start(opening, None)
        _, after = settle(port)
        assert not port.authorize_and_start(opening, None)
        action = lab.proposal(after, 1)
        assert not port.authorize_and_start(action, lab.approval(action))
        assert lab.backend.native_calls == ["open_new_menu"]
        port.stop()
        assert not port.authorize_and_start(action, lab.approval(action))


def test_expiry_rechecked_at_native_dispatch(tmp_path, draft):
    lab = Sandbox(tmp_path, draft)
    with closing(lab.port) as port:
        obs = lab.execute(port.capture(), 0)
        action = lab.proposal(obs, 1)
        lab.backend.before_commit = lambda: setattr(lab, "now", lab.now + timedelta(seconds=25))
        assert not port.authorize_and_start(action, lab.approval(action))
        assert not list(tmp_path.iterdir())


def test_stop_can_interrupt_the_port_before_native_commit(tmp_path, draft):
    lab = Sandbox(tmp_path, draft)
    ready, resume = Event(), Event()
    with closing(lab.port) as port, ThreadPoolExecutor(max_workers=1) as host:
        obs = lab.execute(port.capture(), 0)
        action = lab.proposal(obs, 1)

        def before_commit():
            ready.set()
            assert resume.wait(3)

        lab.backend.before_commit = before_commit
        future = host.submit(port.authorize_and_start, action, lab.approval(action))
        try:
            assert ready.wait(2)
            port.stop()
        finally:
            resume.set()
        assert future.result(timeout=2) is False
        assert port.poll_result() is None
        assert not list(tmp_path.iterdir())


def test_rechecks_target_against_observation(tmp_path, draft):
    lab = Sandbox(tmp_path, draft)
    with closing(lab.port) as port:
        obs = lab.execute(port.capture(), 0)
        action = lab.proposal(obs, 1)
        lab.backend.menu = False
        assert not port.authorize_and_start(action, lab.approval(action))
        assert not list(tmp_path.iterdir())


def test_track_d_executable_draft_keeps_files_blocked(tmp_path, draft):
    if draft is None:
        pytest.skip("Set SKYGLIDE_D_DRAFT_DIR and SKYGLIDE_C_BASE to verify the pinned review draft")
    lab = Sandbox(tmp_path, draft)
    with closing(lab.port) as port:
        obs = port.capture()
        action = lab.proposal(obs, 0)
    adapter = ExplorerAdapter(lab.backend, tmp_path, "lab", lab.skill, session_id="session_001")
    with closing(ExplorerRuntimePort(adapter, "task_001", "win_001", "scope_001", contract=draft,
                                     check_approval=lambda action, approval: True)) as port:
        port.set_intent(1, 1, "slot_001", "Test folder")
        with pytest.raises(ValueError, match="draft_schema_mismatch"):
            port.capture()
        assert not port.authorize_and_start(action, None)
        assert lab.backend.native_calls == []
