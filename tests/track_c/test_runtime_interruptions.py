"""Contract/interrupt race tests. Stateful fixture only, not live desktop evidence."""
import unittest
from copy import deepcopy
from threading import Event, Thread

from intelligence import RuntimeDriver
from intelligence.wire_v03 import stamp
from test_wire_integration import Harness


class LocalPort:
    """Independent stateful A substitute; explicit cancel/settlement timing."""
    def __init__(self,h):
        self.h=h
        self.pending=None
        self.cancellations=[]
        self.cancel_ack=True
        self.settle_ready=False

    def capture(self):
        return self.h.env.observe()

    def authorize_and_start(self,action,approval):
        started=self.h.env.start(action,approval)
        if started:self.pending=deepcopy(action)
        return started

    def request_cancel(self,identity):
        self.cancellations.append(dict(identity))
        if isinstance(self.cancel_ack,Exception):raise self.cancel_ack
        return bool(self.pending and identity["action_id"]==self.pending["action_id"]
                    and self.cancel_ack)

    def poll_result(self):
        if not self.pending or not self.settle_ready:return None
        m=self.pending;self.pending=None;self.h.clock.tick()
        after=self.h.env.observe()
        result={k:m[k] for k in ("schema_version","session_id","task_id",
                                 "intent_revision","plan_revision","action_id")}
        result.update(message_type="ActionResult",timestamp=stamp(self.h.clock()),
                      status="success",observation_before=m["observation_id"],
                      observation_after=after["observation_id"],
                      execution_time_ms=1000,error_code=None)
        return result,after


class InterruptTests(unittest.TestCase):
    def make(self,start="dialog"):
        h=Harness(start=start);self.addCleanup(h.close)
        self.assertEqual(h.intent().status,"accepted_fixture")
        p=LocalPort(h)
        return h,p,RuntimeDriver(h.session,p)

    def message(self,h,kind,params,ident="intent_ca10"):
        return dict(h.initial,session_id="session_001",task_id="task_001",
                    timestamp=stamp(h.clock()),intent_id=ident,
                    base_intent_revision=h.session.snapshot().intent_revision,
                    update_type=kind,parameters=params,references=None)

    def test_settlement_timeout_keeps_identity_until_late_effect(self):
        h,p,_ = self.make()
        now = [0.0]
        driver = RuntimeDriver(h.session, p, settlement_timeout_s=2, clock=lambda: now[0])
        driver.tick()
        self.assertEqual(driver.tick().status, "in_flight")
        now[0] = 2
        self.assertEqual(driver.tick().status, "settlement_overdue")
        self.assertEqual(h.session.snapshot().status, "cancelled")
        self.assertEqual(driver.tick().status, "waiting_runtime")
        self.assertIsNotNone(h.session.in_flight_identity())
        self.assertEqual(len(p.cancellations), 1)
        p.settle_ready = True
        late = driver.tick()
        self.assertEqual((late.status, late.outcome), ("cancelled", "verified"))
        self.assertIsNone(h.session.in_flight_identity())
        self.assertEqual(h.env.history, ["fill_name"])

    def test_direct_stop_invalidates_approved_unstarted_action(self):
        h,p,d=self.make()
        h.env.name="slot_001"
        self.assertEqual(d.tick().status,"ready")
        a=d.tick().proposal
        self.assertEqual(a["op"],"save")
        self.assertTrue(h.session.approve(h.decision(a)))
        r=d.stop()
        self.assertTrue(r.gate_closed)
        self.assertEqual(r.runtime_request,"not_needed")
        self.assertFalse(r.requires_reconciliation)
        self.assertFalse(h.session.dispatch(a,authorize_and_start=p.authorize_and_start))
        self.assertEqual(d.tick().status,"cancelled")
        self.assertEqual(h.env.artifacts,[])
        self.assertEqual(p.cancellations,[])

    def test_stop_after_commit_does_not_claim_rollback(self):
        h,p,d=self.make()
        h.env.name="slot_001"
        d.tick();a=d.tick().proposal
        h.session.approve(h.decision(a))
        self.assertEqual(d.tick().status,"in_flight")
        r=d.stop()
        self.assertEqual(r.action_id,a["action_id"])
        self.assertEqual(r.runtime_request,"accepted")
        self.assertTrue(r.requires_reconciliation)
        self.assertEqual(set(p.cancellations[0]),{"session_id","task_id","window_id",
                                                 "action_id","intent_revision","plan_revision"})
        self.assertEqual(d.stop().runtime_request,"already_requested")
        self.assertEqual(len(p.cancellations),1)
        self.assertEqual(d.tick().status,"waiting_runtime")
        p.settle_ready=True
        settled=d.tick()
        self.assertEqual((settled.status,settled.outcome),("cancelled","verified"))
        # The save really happened before interruption: preserve its evidence.
        self.assertEqual(h.env.artifacts,[("المشاريع",None)])
        self.assertEqual(d.stop().runtime_request,"not_needed")
        self.assertEqual(h.env.history,["save"])

    def test_late_semantic_modify_cannot_reopen_hard_stop(self):
        h,p,d=self.make()
        d.tick()
        e=d.begin_input()
        msg=self.message(h,"modify",{"folder_name":"slot_002"})
        d.stop()
        receipt=d.submit_intent(msg,input_epoch=e)
        self.assertNotEqual(receipt.decision.status,"accepted_fixture")
        self.assertEqual(d.tick().status,"cancelled")
        self.assertEqual(h.env.history,[])

    def test_semantic_cancel_requests_runtime(self):
        h,p,d=self.make()
        d.tick();started=d.tick()
        self.assertEqual(started.status,"in_flight")
        epoch=d.begin_input()
        msg=self.message(h,"cancel",{},ident="intent_ca11")
        outcome=d.submit_intent(msg,input_epoch=epoch)
        self.assertEqual(outcome.decision.status,"cancelled")
        self.assertEqual(outcome.stop.action_id,started.proposal["action_id"])
        self.assertTrue(outcome.stop.requires_reconciliation)
        self.assertEqual(d.tick().status,"waiting_runtime")
        p.settle_ready=True
        self.assertEqual(d.tick().status,"cancelled")
        self.assertEqual(h.env.history,["fill_name"])

    def test_cancel_hook_missing_refused_or_uncertain_never_retries_action(self):
        for answer,expected in [(None,"unsupported"),(False,"refused"),
                                (RuntimeError("transport"),"uncertain")]:
            with self.subTest(expected=expected):
                h,p,d=self.make()
                d.tick();d.tick()
                if answer is None:p.request_cancel=None
                else:p.cancel_ack=answer
                receipt=d.stop()
                self.assertEqual(receipt.runtime_request,expected)
                self.assertTrue(receipt.requires_reconciliation)
                self.assertEqual(d.tick().status,"waiting_runtime")
                p.settle_ready=True
                self.assertEqual(d.tick().status,"cancelled")
                self.assertEqual(h.env.history,["fill_name"])

    def test_input_during_stream_capture_invalidates_frame(self):
        h,p,d=self.make()
        capture=p.capture
        epochs=[]
        def race():
            frame=capture()
            epochs.append(d.begin_input())
            return frame
        p.capture=race
        self.assertEqual(d.tick().status,"capture_invalidated")
        self.assertEqual(d.tick().status,"grounding_intent")
        p.capture=capture
        msg=self.message(h,"modify",{"folder_name":"slot_002"},ident="intent_ca12")
        self.assertEqual(d.submit_intent(msg,input_epoch=epochs[0]).decision.status,"accepted_fixture")
        self.assertEqual(d.tick().status,"ready")
        self.assertEqual(d.tick().proposal["parameters"],{"folder_name":"slot_002"})

    def test_newer_input_epoch_wins_before_dispatch(self):
        h,p,d=self.make();d.tick()
        first=d.begin_input()
        a=self.message(h,"modify",{"folder_name":"slot_002"},ident="intent_ca13")
        second=d.begin_input()
        b=self.message(h,"modify",{"folder_name":"slot_005"},ident="intent_ca14")
        self.assertNotEqual(d.submit_intent(a,input_epoch=first).decision.status,"accepted_fixture")
        self.assertEqual(d.tick().status,"grounding_intent")
        self.assertEqual(d.submit_intent(b,input_epoch=second).decision.status,"accepted_fixture")
        d.tick()
        self.assertEqual(d.tick().proposal["parameters"],{"folder_name":"slot_005"})
        self.assertEqual(h.env.name,"slot_005")

    def test_expired_proposal_requests_fresh_frame_and_fresh_approval(self):
        h,p,d=self.make();h.env.name="slot_001"
        d.tick();a=d.tick().proposal;h.session.approve(h.decision(a))
        h.clock.tick(21)
        self.assertEqual(d.tick().status,"observation_refresh_required")
        self.assertEqual(h.env.artifacts,[])
        self.assertEqual(d.refresh().status,"ready")
        b=d.tick().proposal
        self.assertNotEqual(a["action_id"],b["action_id"])
        self.assertNotEqual(a["approval_id"],b["approval_id"])
        self.assertFalse(h.session.approve(h.decision(a)))
        self.assertEqual(h.env.artifacts,[])
        h.session.approve(h.decision(b))
        self.assertEqual(d.tick().status,"in_flight")

    def test_concurrent_start_and_stop_settle_exactly_one_action(self):
        h,p,d=self.make();d.tick()
        entered,release,stop_entered=Event(),Event(),Event()
        start=p.authorize_and_start
        errors=[];ticks=[];receipts=[]
        def short_start(action,approval):
            entered.set()
            if not release.wait(2):raise RuntimeError("test timed out")
            return start(action,approval)
        p.authorize_and_start=short_start
        def run_tick():
            try:ticks.append(d.tick())
            except Exception as e:errors.append(e)
        def run_stop():
            stop_entered.set()
            try:receipts.append(d.stop())
            except Exception as e:errors.append(e)
        worker=Thread(target=run_tick);stopper=Thread(target=run_stop)
        worker.start()
        try:
            self.assertTrue(entered.wait(2))
            stopper.start();self.assertTrue(stop_entered.wait(2))
        finally:
            release.set()
            worker.join(3)
            if stopper.ident is not None:stopper.join(3)
        self.assertFalse(worker.is_alive() or stopper.is_alive())
        self.assertEqual(errors,[])
        self.assertEqual(ticks[0].status,"in_flight")
        self.assertEqual(receipts[0].action_id,ticks[0].proposal["action_id"])
        self.assertEqual(len(p.cancellations),1)
        self.assertEqual(d.tick().status,"waiting_runtime")
        p.settle_ready=True
        self.assertEqual(d.tick().status,"cancelled")
        self.assertEqual(h.env.history,["fill_name"])

    def test_unchanged_and_abandoned_revisions_return_invalid_and_stay_gated(self):
        h,p,d=self.make()
        d.tick()
        epoch=d.begin_input()
        msg=self.message(h,"modify",{"folder_name":"slot_001"},ident="intent_ca15")
        receipt=d.submit_intent(msg,input_epoch=epoch)
        self.assertEqual(receipt.decision.status,"invalid")
        self.assertEqual(d.tick().status,"grounding_intent")
        epoch=d.begin_input()
        msg=self.message(h,"modify",{"folder_name":"slot_002"},ident="intent_ca16")
        self.assertEqual(d.submit_intent(msg,input_epoch=epoch).decision.status,"accepted_fixture")
        epoch=d.begin_input()
        msg=self.message(h,"modify",{"folder_name":"slot_001"},ident="intent_ca17")
        self.assertEqual(d.submit_intent(msg,input_epoch=epoch).decision.status,"invalid")
        self.assertEqual(d.tick().status,"grounding_intent")
        self.assertEqual(h.env.history,[])

    def test_invalid_capture_closes_gate(self):
        h,p,d=self.make()
        p.capture=lambda:{"bad":"json"}
        with self.assertRaises(ValueError):d.tick()
        self.assertEqual(d.tick().status,"cancelled")
        self.assertEqual(h.env.history,[])


if __name__=="__main__":unittest.main()
