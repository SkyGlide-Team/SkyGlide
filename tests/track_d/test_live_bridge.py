import unittest
from types import SimpleNamespace

from track_d.live_bridge import LiveBridge, RuntimeDriverPort


class FakeC:
    def __init__(self):
        self.epoch = 0
        self.sent = []
        self.stopped = 0

    def begin_input(self):
        self.epoch += 1
        return self.epoch

    def submit_intent(self, message, *, input_epoch):
        self.sent.append((input_epoch, message))
        return SimpleNamespace(decision=SimpleNamespace(status="accepted_fixture"))

    def stop(self):
        self.stopped += 1
        return SimpleNamespace(gate_closed=True)

    def submit_approval(self, message):
        return message


class LiveBridgeTest(unittest.TestCase):
    def test_runtime_driver_port_uses_c_approval_gate(self):
        c = FakeC()
        driver = SimpleNamespace(
            begin_input=c.begin_input,
            submit_intent=c.submit_intent,
            stop=c.stop,
            session=SimpleNamespace(approve=c.submit_approval),
        )
        d = LiveBridge(RuntimeDriverPort(driver), session_id="session_abc", task_id="task_abc")
        epoch = d.input_started()
        result = d.submit_proposal(update_type="new", parameters={"folder_name": "دراستي_4250"}, epoch=epoch)
        self.assertEqual(result["status"], "submitted")
        self.assertEqual(c.sent[0][0], epoch)
        self.assertEqual(d.slots.resolve("slot_001"), "دراستي_4250")
        action = dict(message_type="Action", schema_version="0.3", session_id="session_abc",
                      task_id="task_abc", intent_revision=1, plan_revision=1,
                      action_id="act_abc", observation_id="obs_abc", approval_id="approval_abc",
                      requires_approval=True)
        self.assertEqual(d.user_approval(action, approved=False)["decision"], "denied")
        d.stop_button()
        self.assertEqual(c.stopped, 1)

    def test_new_modify_stop_and_late_transcript(self):
        c = FakeC()
        d = LiveBridge(c, session_id="session_abc", task_id="task_abc")
        first_epoch = d.input_started()
        first = d.final_user_transcript("سوي مجلد بالمفضلة اسمه دراستي_4250", epoch=first_epoch)
        self.assertEqual(first["message"]["parameters"], {"folder_name": "slot_001"})
        self.assertEqual(d.slots.resolve("slot_001"), "دراستي_4250")
        second_epoch = d.input_started()
        self.assertEqual(d.final_user_transcript("سوي مجلد بالمفضلة اسمه خطأ", epoch=first_epoch)["status"], "ignored_stale_or_closed")
        changed = d.final_user_transcript("لا، سمّه مصادري_4250", epoch=second_epoch)
        self.assertEqual(changed["message"]["parameters"], {"folder_name": "slot_002"})
        self.assertFalse(d.slots.owns("session_abc", "task_abc", "slot_001"))
        self.assertEqual(d.slots.resolve("slot_002"), "مصادري_4250")
        d.stop_button()
        self.assertEqual(c.stopped, 1)
        self.assertTrue(d.slots.closed)
        self.assertEqual(d.final_user_transcript("سوي مجلد بالمفضلة اسمه متأخر", epoch=second_epoch)["status"], "ignored_stale_or_closed")
        self.assertEqual(len(c.sent), 2)

    def test_unknown_text_does_not_submit(self):
        c = FakeC()
        d = LiveBridge(c, session_id="session_abc", task_id="task_abc")
        epoch = d.input_started()
        self.assertEqual(d.final_user_transcript("احذف كل ملفاتي", epoch=epoch)["status"], "clarify")
        self.assertFalse(c.sent)

    def test_rejected_intent_keeps_revision_and_can_retry(self):
        class RejectingC(FakeC):
            def submit_intent(self, message, *, input_epoch):
                self.sent.append((input_epoch, message))
                return SimpleNamespace(decision=SimpleNamespace(status="stale"))
        c = RejectingC()
        d = LiveBridge(c, session_id="session_abc", task_id="task_abc")
        epoch = d.input_started()
        result = d.submit_proposal(update_type="new", parameters={"folder_name":"دراستي_4250"}, epoch=epoch)
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(d.slots.revision, 0)
        self.assertFalse(d.slots.owns("session_abc", "task_abc", "slot_001"))

    def test_explicit_approval_identity(self):
        d = LiveBridge(FakeC(), session_id="session_abc", task_id="task_abc")
        action = dict(message_type="Action",schema_version="0.3",session_id="session_abc",
                      task_id="task_abc",intent_revision=1,plan_revision=2,
                      action_id="act_abc",observation_id="obs_abc",approval_id="approval_abc",
                      requires_approval=True)
        result = d.user_approval(action, approved=False)
        self.assertEqual(result["decision"], "denied")
        self.assertEqual(result["action_id"], "act_abc")
        self.assertRegex(result["timestamp"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")


if __name__ == "__main__":
    unittest.main()
