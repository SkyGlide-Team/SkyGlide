from dataclasses import replace
from datetime import datetime, timedelta, timezone
from threading import Event, Thread
from time import monotonic, sleep
import unittest

from skyglide.runtime import ACTION_IDENTITY, BookmarkView, Control, FOLDER_STEPS, FolderRuntime, Refused
from skyglide.runtime_port import RuntimePort


class MockBookmarks:
    def __init__(self):
        self.controls = {"organize": self.control(1)}
        self.names = ()
        self.effects = []
        self.before_commit = lambda: None
        self.save_name = True
        self.after_save = lambda: None

    @staticmethod
    def control(identity, value=None):
        return Control((identity,), (0, 0, 80, 30), value=value)

    def read(self):
        return BookmarkView((800, 600), self.controls.copy(), True, self.names)

    def perform(self, before, control_id, text, approved, commit):
        self.before_commit()
        commit()
        self.effects.append(control_id)
        if control_id == "organize":
            self.controls["add_folder"] = self.control(2)
        elif control_id == "add_folder":
            del self.controls["add_folder"]
            self.controls.update(name_input=self.control(3, ""), save=self.control(4))
        elif control_id == "name_input":
            self.controls[control_id] = replace(self.controls[control_id], value=text)
        else:
            if self.save_name:
                self.names += (self.controls["name_input"].value,)
            del self.controls["name_input"]
            del self.controls["save"]
            self.after_save()


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 23, tzinfo=timezone.utc)
        self.backend = MockBookmarks()
        self.runtime = FolderRuntime(
            self.backend, "session_001", "win_001", "task_001", lambda: self.now,
        )
        self.revision = 1
        self.slot = "slot_001"
        self.name = "مجلد تجريبي"
        self.runtime.set_intent(1, 1, self.slot, self.name)
        self.view = self.runtime.observe()
        self.serial = 0

    def action(self, index):
        self.serial += 1
        step = FOLDER_STEPS[index]
        target = next(e for e in self.view["elements"] if e["control_id"] == step["control_id"])
        return {
            "schema_version": "0.3", "message_type": "Action", "session_id": "session_001",
            "timestamp": self.now.strftime("%Y-%m-%dT%H:%M:%SZ"), "task_id": "task_001",
            "intent_revision": self.revision, "plan_revision": self.revision,
            "action_id": f"act_{self.serial:03x}", "observation_id": self.view["observation_id"],
            "skill_id": "bookmarks.create_folder", "skill_version": 1, "step_index": index,
            "window_id": "win_001", "target_element_id": target["element_id"],
            "op": step["op"], "action_type": step["action_type"], "key": step["key"],
            "parameters": {step["parameter"]: self.slot} if step["parameter"] else {},
            "expected_effect": step["expected_effect"], "requires_approval": index == 3,
            "approval_id": f"approval_{self.serial:03x}" if index == 3 else None,
            "expires_at": (self.now + timedelta(seconds=20)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }

    def approval(self, action, decision="approved"):
        approval = {key: action[key] for key in (
            "schema_version", "session_id", "timestamp", "task_id", "action_id", "observation_id",
            "approval_id", "intent_revision", "plan_revision",
        )}
        return dict(approval, message_type="ApprovalDecision", decision=decision)

    def perform_success(self, index):
        action = self.action(index)
        approval = self.approval(action) if index == 3 else None
        self.runtime.release(action, approval)
        self.view, result = self.runtime.execute(action)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["observation_after"], self.view["observation_id"])
        self.assertNotIn(self.name, str(self.view))
        return self.view["facts"][0]["predicate"]

    def test_port_uses_fresh_moved_target_and_returns_result_first(self):
        self.backend.controls["organize"] = replace(
            self.backend.controls["organize"], box=(40, 50, 120, 80),
        )
        port = RuntimePort(self.runtime)
        self.addCleanup(port.close)
        self.view = port.capture()
        self.assertEqual(self.view["elements"][0]["bbox"], [40, 50, 120, 80])
        action = self.action(0)
        self.assertTrue(port.authorize_and_start(action, None))
        self.assertFalse(port.authorize_and_start(action, None))
        deadline = monotonic() + 2
        settled = port.poll_result()
        while settled is None and monotonic() < deadline:
            sleep(0.01)
            settled = port.poll_result()
        self.assertIsNotNone(settled)
        result, after = settled
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["observation_after"], after["observation_id"])
        self.assertFalse(port.request_cancel({key: action[key] for key in ACTION_IDENTITY}))
        self.assertIsNone(port.poll_result())

    def test_port_cancel_targets_only_the_uncommitted_action(self):
        port = RuntimePort(self.runtime)
        self.addCleanup(port.close)
        action = self.action(0)
        identity = {key: action[key] for key in ACTION_IDENTITY}
        entered, proceed = Event(), Event()
        started = []

        def before_commit():
            entered.set()
            proceed.wait(2)

        self.backend.before_commit = before_commit
        caller = Thread(target=lambda: started.append(port.authorize_and_start(action, None)))
        caller.start()
        try:
            self.assertTrue(entered.wait(2))
            self.assertFalse(port.request_cancel({**identity, "action_id": "act_999"}))
            self.assertTrue(port.request_cancel(identity))
        finally:
            proceed.set()
            caller.join(2)
        self.assertEqual(started, [False])
        self.assertEqual(self.backend.effects, [])
        self.assertFalse(port.request_cancel(identity))
        self.assertIsNone(port.poll_result())

    def test_correction_releases_new_save_and_verifies_exact_name(self):
        self.assertEqual(self.perform_success(0), "menu_visible")
        self.assertEqual(self.perform_success(1), "folder_dialog_visible")
        self.assertEqual(self.perform_success(2), "name_entered")
        old_save = self.action(3)
        self.runtime.release(old_save, self.approval(old_save))
        self.name, self.slot, self.revision = "الاسم المصحح", "slot_002", 2
        self.runtime.set_intent(2, 2, self.slot, self.name)
        self.assertEqual(self.runtime.execute(old_save)[1]["status"], "cancelled")
        self.view = self.runtime.observe()
        self.assertEqual(self.perform_success(2), "name_entered")
        new_save = self.action(3)
        with self.assertRaisesRegex(Refused, "policy_denied"):
            self.runtime.release(new_save, self.approval(old_save))
        self.assertEqual(self.backend.names, ())
        self.assertEqual(self.perform_success(3), "folder_exact_name")
        self.assertEqual(self.backend.names, (self.name,))
        self.assertEqual(self.backend.effects.count("save"), 1)

    def test_disappeared_target(self):
        action = self.action(0)
        self.runtime.release(action)
        self.backend.controls.clear()
        self.assertEqual(self.runtime.execute(action)[1]["error_code"], "target_missing")
        self.assertEqual(self.backend.effects, [])

    def test_cancel_at_commit(self):
        action = self.action(0)
        self.runtime.release(action)
        self.backend.before_commit = self.runtime.cancel
        self.assertEqual(self.runtime.execute(action)[1]["status"], "cancelled")
        self.assertEqual(self.backend.effects, [])

    def test_cancel_save_at_commit(self):
        for index in range(3):
            self.perform_success(index)
        action = self.action(3)
        self.runtime.release(action, self.approval(action))
        self.backend.before_commit = self.runtime.cancel
        self.assertEqual(self.runtime.execute(action)[1]["status"], "cancelled")
        self.assertEqual(self.backend.names, ())
        self.assertNotIn("save", self.backend.effects)

    def test_approval_denial(self):
        for index in range(3):
            self.perform_success(index)
        action = self.action(3)
        with self.assertRaisesRegex(Refused, "policy_denied"):
            self.runtime.release(action, self.approval(action, "denied"))
        self.assertEqual(self.runtime.execute(action)[1]["status"], "blocked")
        self.assertNotIn("save", self.backend.effects)

    def test_expired_release(self):
        action = self.action(0)
        self.runtime.release(action)
        self.now += timedelta(seconds=20)
        self.assertEqual(self.runtime.execute(action)[1]["error_code"], "timeout")
        self.assertEqual(self.backend.effects, [])

    def test_adapter_error_after_save_commit_is_unverified(self):
        for index in range(3):
            self.perform_success(index)
        action = self.action(3)

        def lose_window():
            raise Refused("target_missing")

        self.backend.after_save = lose_window
        self.runtime.release(action, self.approval(action))
        self.assertEqual(self.runtime.execute(action)[1]["error_code"], "unverified")
        self.assertEqual(self.runtime.execute(action)[1]["status"], "blocked")
        self.assertEqual(self.backend.names, (self.name,))
        self.assertEqual(self.backend.effects.count("save"), 1)

    def test_unverified_save_is_not_retried(self):
        for index in range(3):
            self.perform_success(index)
        action = self.action(3)
        self.backend.save_name = False
        self.runtime.release(action, self.approval(action))
        self.assertEqual(self.runtime.execute(action)[1]["error_code"], "unverified")
        self.assertEqual(self.runtime.execute(action)[1]["status"], "blocked")
        self.assertEqual(self.backend.effects.count("save"), 1)
