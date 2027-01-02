import unittest
from pathlib import Path

from track_d.intent_bridge import TaskSlots
from track_d.local_control import stop_message
from track_d.live_app_server import validate_spoken_request
from evaluation.track_d.validate_independent_dataset import normalized, load_prior


class BoundaryTests(unittest.TestCase):
    def test_stop_during_pending_intent_never_restores_slot(self):
        slots = TaskSlots("session_abc","task_abc","bookmarks.create_folder")
        message = slots.prepare(update_type="new", parameters={"folder_name":"دراستي_4250"})
        slots.close()
        self.assertFalse(slots.commit(message, accepted=True))
        self.assertFalse(slots.owns("session_abc","task_abc","slot_001"))

    def test_caller_cannot_mutate_prepared_identity(self):
        slots = TaskSlots("session_abc","task_abc","bookmarks.create_folder")
        message = slots.prepare(update_type="new", parameters={"folder_name":"دراستي_4250"})
        message["parameters"]["folder_name"] = "slot_999"
        self.assertFalse(slots.owns("session_abc","task_abc","slot_999"))
        with self.assertRaisesRegex(ValueError, "unknown_proposal"):
            slots.commit(message, accepted=True)

    def test_negative_cancel_is_not_a_cancel(self):
        with self.assertRaisesRegex(ValueError, "cancel_not_spoken"):
            validate_spoken_request({"update_type":"cancel", "folder_name":""}, "لا توقف")
        validate_spoken_request({"update_type":"modify", "folder_name":"وقف"}, "سميه وقف")

    def test_partial_literal_is_not_accepted(self):
        with self.assertRaisesRegex(ValueError, "name_not_spoken"):
            validate_spoken_request({"update_type":"new", "folder_name":"دراستي"}, "سوي مجلد بالمفضلة اسمه دراستي - 4250")

    def test_stop_message_does_not_equate_gate_with_effect(self):
        self.assertEqual(stop_message(gate_closed=True, reconciliation=False, verified_before=True, faulted=False),
                         "تم الحفظ قبل الإيقاف")
        self.assertNotEqual(stop_message(gate_closed=True, reconciliation=True, verified_before=True, faulted=False),
                            "تم الحفظ قبل الإيقاف")
        self.assertNotEqual(stop_message(gate_closed=True, reconciliation=False, verified_before=False, faulted=False),
                            "تم الحفظ قبل الإيقاف")

    def test_prior_dataset_reader_real_sources(self):
        base = Path(__file__).resolve().parents[2] / "evaluation" / "track_d"
        self.assertEqual(len(load_prior(base / "commands_v2.json")), 100)
        self.assertEqual(len(load_prior(base / "interaction_cases.json")), 6)
        self.assertEqual(normalized("أنشئ مجلدًا"), normalized("أنشئ مجلدا."))
