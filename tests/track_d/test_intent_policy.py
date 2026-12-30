import unittest

from track_d.intent_policy import apply_task_state


class IntentPolicyTest(unittest.TestCase):
    def test_first_request_cannot_modify_missing_task(self):
        raw = {"status": "resolved", "update_type": "modify",
               "skill_id": "bookmarks.create_folder",
               "parameters": {"folder_name": "دراستي_4250"}}
        checked = apply_task_state(raw, active_task=False)
        self.assertEqual(checked["update_type"], "new")
        self.assertEqual(raw["update_type"], "modify")
        self.assertEqual(checked["parameters"], raw["parameters"])

    def test_active_task_retains_modification(self):
        raw = {"status": "resolved", "update_type": "modify",
               "skill_id": "bookmarks.create_folder",
               "parameters": {"folder_name": "دراسة_4250"}}
        self.assertEqual(apply_task_state(raw, active_task=True), raw)

    def test_cancel_and_clarification_unchanged(self):
        for raw in (
            {"status": "resolved", "update_type": "cancel", "skill_id": None, "parameters": {}},
            {"status": "clarify", "update_type": None, "skill_id": None, "parameters": {}},
        ):
            self.assertEqual(apply_task_state(raw, active_task=False), raw)


if __name__ == "__main__":
    unittest.main()
