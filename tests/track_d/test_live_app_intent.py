import unittest

from track_d.intent_bridge import TaskSlots
from track_d.live_app_server import TASKS, TASKS_LOCK, accept_proposal


class LiveAppIntentTest(unittest.TestCase):
    def setUp(self):
        with TASKS_LOCK:
            TASKS["test_interaction"] = TaskSlots("test_interaction", "task_bookmark_folder", "bookmarks.create_folder")

    def tearDown(self):
        with TASKS_LOCK:
            TASKS.pop("test_interaction", None)

    def test_new_modify_cancel(self):
        sid = "bookmarks.create_folder"
        first = accept_proposal("test_interaction", {"update_type": "new", "skill_id": sid, "folder_name": "دراستي_4250"})
        self.assertEqual(first["parameters"], {"folder_name": "slot_001"})
        second = accept_proposal("test_interaction", {"update_type": "modify", "skill_id": sid, "folder_name": "مصادري_4250"})
        self.assertEqual(second["parameters"], {"folder_name": "slot_002"})
        self.assertEqual(second["base_intent_revision"], 1)
        last = accept_proposal("test_interaction", {"update_type": "cancel", "skill_id": sid, "folder_name": ""})
        self.assertEqual(last["parameters"], {})
        self.assertTrue(TASKS["test_interaction"].closed)

    def test_wrong_skill_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unsupported_skill"):
            accept_proposal("test_interaction", {"update_type": "new", "skill_id": "files.delete", "folder_name": "X"}, user_text="احذف X")

    def test_rename_without_new_name_is_rejected(self):
        sid = "bookmarks.create_folder"
        accept_proposal("test_interaction", {"update_type": "new", "skill_id": sid, "folder_name": "مصادري"}, user_text="سوي مجلد مفضلة اسمه مصادري")
        with self.assertRaisesRegex(ValueError, "missing_new_name"):
            accept_proposal("test_interaction", {"update_type": "modify", "skill_id": sid, "folder_name": "مصادري"}, user_text="عدل اسمه")
        self.assertEqual(TASKS["test_interaction"].revision, 1)

    def test_unrelated_write_does_not_rename_folder(self):
        sid = "bookmarks.create_folder"
        accept_proposal("test_interaction", {"update_type": "new", "skill_id": sid, "folder_name": "مصادري"}, user_text="سوي مجلد مفضلة اسمه مصادري")
        with self.assertRaisesRegex(ValueError, "unsupported_task"):
            accept_proposal("test_interaction", {"update_type": "modify", "skill_id": sid, "folder_name": "السلام"}, user_text="أكتب في المجلد السلام")

    def test_instruction_words_are_not_folder_names(self):
        sid = "bookmarks.create_folder"
        accept_proposal("test_interaction", {"update_type": "new", "skill_id": sid, "folder_name": "مصادري"}, user_text="سوي مجلد مفضلة اسمه مصادري")
        with self.assertRaisesRegex(ValueError, "missing_new_name"):
            accept_proposal("test_interaction", {"update_type": "modify", "skill_id": sid, "folder_name": "اسمه"}, user_text="عدل اسمه")

    def test_explicit_same_name_preserves_slot(self):
        sid = "bookmarks.create_folder"
        first = accept_proposal("test_interaction", {"update_type": "new", "skill_id": sid, "folder_name": "مصادري"})
        same = accept_proposal("test_interaction", {"update_type": "modify", "skill_id": sid, "folder_name": "مصادري"}, user_text="سميه مصادري")
        self.assertEqual(same["parameters"], first["parameters"])


if __name__ == "__main__":
    unittest.main()
