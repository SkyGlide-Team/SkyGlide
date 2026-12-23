import unittest

from track_d.intent_bridge import TaskSlots


class IntentBridgeTest(unittest.TestCase):
    def test_new_modify_cancel_preserves_literal_and_revokes_old_slot(self):
        slots = TaskSlots("session_demo", "task_demo", "bookmarks.create_folder")
        first = slots.update(update_type="new", parameters={"folder_name": "دراستي_4250"})
        self.assertEqual(first["parameters"], {"folder_name": "slot_001"})
        self.assertEqual(slots.resolve("slot_001"), "دراستي_4250")
        self.assertEqual(first["base_intent_revision"], 0)

        changed = slots.update(update_type="modify", parameters={"folder_name": "مصادري_4250"})
        self.assertEqual(changed["parameters"], {"folder_name": "slot_002"})
        self.assertEqual(changed["base_intent_revision"], 1)
        self.assertFalse(slots.owns("session_demo", "task_demo", "slot_001"))
        self.assertEqual(slots.resolve("slot_002"), "مصادري_4250")

        cancelled = slots.update(update_type="cancel", parameters={})
        self.assertEqual(cancelled["parameters"], {})
        self.assertEqual(cancelled["base_intent_revision"], 2)
        self.assertFalse(slots.owns("session_demo", "task_demo", "slot_002"))
        with self.assertRaisesRegex(ValueError, "task_closed"):
            slots.resolve("slot_002")

    def test_cancel_with_values_is_rejected(self):
        slots = TaskSlots("session_demo", "task_demo", "bookmarks.create_folder")
        slots.update(update_type="new", parameters={"folder_name": "دراستي_4250"})
        with self.assertRaisesRegex(ValueError, "cancel_must_have_no_values"):
            slots.update(update_type="cancel", parameters={"folder_name": "مصادري_4250"})


if __name__ == "__main__":
    unittest.main()
