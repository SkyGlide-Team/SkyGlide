"""Threaded tests against real C contracts with a stateful software A port.
These are not desktop, ASR, VLM or hardware latency evidence.
"""
import unittest
from dataclasses import asdict
from threading import Event
from time import monotonic, sleep

from intelligence import RuntimeDriver
from intelligence.event_host import EventHost
from intelligence.rolling_context import RollingContext, EventKind
from intelligence.wire_v03 import stamp
from test_wire_integration import Harness
from test_runtime_interruptions import LocalPort


def wait_until(fn, timeout=3):
    end = monotonic() + timeout
    while monotonic() < end:
        value = fn()
        if value:
            return value
        sleep(.005)
    raise AssertionError("condition did not become true")


class EventHostTests(unittest.TestCase):
    def setup_host(self, stage="dialog"):
        h = Harness(start=stage)
        self.addCleanup(h.close)
        self.assertEqual(h.intent().status, "accepted_fixture")
        port = LocalPort(h)
        host = EventHost(RuntimeDriver(h.session, port), poll_interval=.01)
        def cleanup():
            port.settle_ready = True
            host.notify_runtime_result()
            self.assertTrue(host.close(timeout=3))
        self.addCleanup(cleanup)
        return h, port, host

    def change(self,h,host,slot="slot_002"):
        e = host.begin_input()
        msg = dict(h.initial, session_id="session_001", task_id="task_001",
                   timestamp=stamp(h.clock()), intent_id="intent_ca22",
                   base_intent_revision=h.session.snapshot().intent_revision,
                   update_type="modify", parameters={"folder_name":slot}, references=None)
        return host.submit_intent(msg,input_epoch=e)

    def approval(self,host):
        return wait_until(lambda: host.view().approval_proposal)

    def test_full_execution_with_revision_and_no_duplicate_commit(self):
        h,p,host=self.setup_host("bar")
        p.settle_ready=True
        host.start()
        old=self.approval(host)
        self.assertEqual(h.env.history,["open_organize","choose_add_folder","fill_name"])
        self.assertEqual(self.change(h,host).decision.status,"accepted_fixture")
        self.assertFalse(host.approve(h.decision(old)))
        new=wait_until(lambda: (a if (a:=host.view().approval_proposal) and a["action_id"]!=old["action_id"] else None))
        self.assertTrue(host.approve(h.decision(new)))
        wait_until(lambda: host.view().status=="succeeded")
        self.assertEqual(h.env.artifacts,[("المشروع الجديد",None)])
        self.assertEqual(h.env.history.count("save"),1)
        self.assertTrue(host.history.recall(kind=EventKind.EFFECT_VERIFIED))
        self.assertTrue(host.history.recall(kind=EventKind.INTENT_ACCEPTED,intent_revision=2))

    def test_stop_before_save_and_no_approval_spin(self):
        h,p,host=self.setup_host()
        h.env.name="slot_001"
        calls=[]
        propose=h.session.propose
        def counted():
            calls.append(1)
            return propose()
        h.session.propose=counted
        host.start()
        old=self.approval(host)
        count=len(calls)
        sleep(.10)
        self.assertEqual(len(calls),count)
        receipt=host.stop()
        self.assertFalse(receipt.requires_reconciliation)
        self.assertFalse(host.approve(h.decision(old)))
        self.assertEqual(h.env.artifacts,[])
        self.assertEqual(host.view().status,"cancelled")
        self.assertIsNone(host.view().approval_proposal)

    def test_stop_during_blocked_capture_does_not_wait_for_worker(self):
        h,p,host=self.setup_host()
        entered,release=Event(),Event()
        original=p.capture
        def slow_capture():
            result=original()
            entered.set()
            if not release.wait(2):raise RuntimeError("capture timeout")
            return result
        p.capture=slow_capture
        host.start()
        try:
            self.assertTrue(entered.wait(2))
            receipt=host.stop()
            self.assertTrue(receipt.gate_closed)
            self.assertFalse(receipt.requires_reconciliation)
            self.assertEqual(host.view().status,"cancelled")
            self.assertFalse(release.is_set())
        finally:
            release.set()
        self.assertTrue(host.close())
        self.assertEqual(h.env.history,[])

    def test_stop_during_blocked_planning_prevents_late_action(self):
        h,p,host=self.setup_host()
        entered,release=Event(),Event()
        original=h.session.propose
        def slow_propose():
            proposal=original()
            entered.set()
            if not release.wait(2):raise RuntimeError("plan timeout")
            return proposal
        h.session.propose=slow_propose
        host.start()
        try:
            self.assertTrue(entered.wait(2))
            self.assertTrue(host.stop().gate_closed)
            self.assertFalse(release.is_set())
        finally:
            release.set()
        self.assertTrue(host.close())
        self.assertEqual(h.env.history,[])

    def test_refresh_invalidates_proposal_before_planner_returns(self):
        h,p,host=self.setup_host()
        entered,release=Event(),Event()
        original=h.session.propose
        def slow():
            proposal=original()
            entered.set()
            release.wait(2)
            return proposal
        h.session.propose=slow
        host.start()
        try:
            self.assertTrue(entered.wait(2))
            h.env.hide.update(("save","name_input"))
            host.request_refresh()
            self.assertIsNone(h.session.snapshot().pending_action_id)
        finally:
            release.set()
        wait_until(lambda: host.view().status=="no_plan")
        self.assertEqual(h.env.history,[])

    def test_close_waits_for_actual_result_not_cancellation_ack(self):
        h,p,host=self.setup_host()
        h.env.name="slot_001"
        host.start()
        action=self.approval(host)
        self.assertTrue(host.approve(h.decision(action)))
        wait_until(lambda: host.view().requires_reconciliation)
        self.assertFalse(host.close(timeout=.05))
        self.assertTrue(host.view().requires_reconciliation)
        self.assertEqual(len(p.cancellations),1)
        p.settle_ready=True
        host.notify_runtime_result()
        self.assertTrue(host.close(timeout=2))
        self.assertEqual(h.env.artifacts,[("المشاريع",None)])
        self.assertFalse(host.view().requires_reconciliation)

    def test_expired_approval_is_hidden_even_without_a_wakeup(self):
        h,p,host=self.setup_host()
        h.env.name="slot_001"
        host.start()
        old=self.approval(host)
        h.clock.tick(21)
        self.assertIsNone(host.view().approval_proposal)
        self.assertFalse(host.approve(h.decision(old)))

    def test_late_effect_keeps_original_revision_in_task_memory(self):
        h,p,host=self.setup_host()
        host.start()
        wait_until(lambda: host.view().requires_reconciliation)
        self.assertEqual(self.change(h,host).decision.status, "accepted_fixture")
        p.settle_ready=True
        host.notify_runtime_result()
        self.approval(host)
        events=host.history.recall(kind=EventKind.EFFECT_VERIFIED)
        self.assertEqual([e.intent_revision for e in events], [1, 2])
        self.assertEqual(host.history.decision_context()["current_revision"], 2)

    def test_runtime_denial_no_retry(self):
        h,p,host=self.setup_host()
        calls=[]
        def refuse(*args):
            calls.append(1)
            return False
        p.authorize_and_start=refuse
        host.start()
        wait_until(lambda: host.view().status=="cancelled")
        self.assertEqual(calls,[1])
        self.assertEqual(h.env.history,[])

    def test_capture_error_closes_gate_and_exposes_fault_without_raw_message(self):
        h,p,host=self.setup_host()
        def fail():raise RuntimeError("sensitive text must not be retained")
        p.capture=fail
        host.start()
        wait_until(lambda: host.view().faulted)
        wait_until(lambda: host.history.recall(kind=EventKind.HOST_FAULT))
        self.assertEqual(host.view().status,"cancelled")
        self.assertNotIn("sensitive",str(host.history.recall()))
        self.assertEqual(h.env.history,[])

    def test_current_intent_recall_and_bounded_metadata(self):
        history=RollingContext(3)
        for i in range(5):
            history.append(EventKind.STATE_CHANGED,input_epoch=i,intent_revision=i//2,plan_revision=i)
        self.assertEqual([x.sequence for x in history.recall()],[3,4,5])
        self.assertEqual([x.sequence for x in history.recall(intent_revision=1)],[3,4])
        self.assertEqual(set(asdict(history.recall(limit=1)[0])),
                         {"sequence","elapsed_ns","kind","input_epoch","intent_revision","plan_revision"})
        with self.assertRaises(TypeError):
            history.append("raw password",input_epoch=0,intent_revision=0,plan_revision=0)
        history.clear()
        self.assertEqual(history.recall(),())
        self.assertEqual(history.append(EventKind.STOP,input_epoch=5,intent_revision=2,plan_revision=5).sequence,6)


if __name__=="__main__":unittest.main()
