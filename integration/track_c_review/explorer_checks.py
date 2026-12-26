"""Software-only A port + D SupervisedContract + real C EventHost. No native backend."""
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic, sleep
import unittest
from uuid import uuid4

import test_explorer as a
from skyglide.explorer import ExplorerAdapter
from skyglide.explorer_runtime_port import ExplorerRuntimePort
from test_explorer_runtime_port import Sandbox
from supervised_v04 import SupervisedContract
from intelligence import Catalog, RuntimeDriver, SkyGlideBrain
from intelligence.event_host import EventHost
from intelligence.explorer_session import (ExplorerContract,
                                           ExplorerSkillProfile, ExplorerWireSession, CREATE, FIND)
from intelligence.wire_v03 import stamp
from review_checks import A, C, CONTRACT, setup_sources


def wait(fn):
    end = monotonic() + 4
    while monotonic() < end:
        value = fn()
        if value:
            return value
        sleep(.005)
    raise AssertionError("host timeout")


class ExplorerIntegration(unittest.TestCase):
    def setup_lab(self, skill=CREATE, *, fixture=True):
        self.demo, profiles = setup_sources()
        self.lab = TemporaryDirectory()
        self.addCleanup(self.lab.cleanup)
        base = Path(self.lab.name).resolve()
        self.root = base / "lab"
        self.root.mkdir()
        self.backend = a.ExplorerBackend(self.root)
        cap = profiles[skill]
        self.adapter = ExplorerAdapter(self.backend, self.root, cap.scope_id, skill,
                                       session_id="session_001", settle_timeout=.15)
        self.contract = ExplorerContract(self.demo.v)
        self.test_contract = SupervisedContract(CONTRACT, A, session_id="session_001",
            task_id="task_001", window_id="win_001", scope_ref="scope_001",
            skill_id=skill, supervised_test=True)
        self.messages = []
        self.verified_slots = []
        original = self.test_contract.verify_settlement
        def verify(*args, current_slot_ref):
            self.verified_slots.append(current_slot_ref)
            return original(*args, current_slot_ref=current_slot_ref)
        self.test_contract.verify_settlement = verify
        # The ordinary draft remains closed for this same fixture.
        plan = self.contract.plans[skill]
        message = dict(self.demo.message("Skill"), skill_id=skill, application="files",
                       steps=plan["steps"], preconditions=plan["preconditions"],
                       expected_effects=plan["expected_effects"],
                       parameters=[dict(name=cap.parameter, type="string", required=True)])
        message["evidence"]["frame_indices"] = list(range(len(plan["steps"])))
        with self.assertRaises(ValueError):
            ExplorerSkillProfile(self.contract, message, capability=cap)
        self.contract = ExplorerContract(self.test_contract)
        profile = ExplorerSkillProfile(self.contract, message, capability=cap)
        self.port = ExplorerRuntimePort(self.adapter, "task_001", "win_001", "scope_001",
                                        contract=self.test_contract, check_approval=lambda a, d: d == self.grant)
        self.addCleanup(self.port.close)
        capture, poll = self.port.capture, self.port.poll_result
        def capture_real():
            obs = capture()
            self.messages.append(obs)
            return obs
        def poll_real():
            pair = poll()
            if pair:
                self.messages.extend(pair)
            return pair
        self.port.capture, self.port.poll_result = capture_real, poll_real
        brain = SkyGlideBrain(base / "brain.db")
        profile.register(brain, storage_authorized=True, reviewer="fixture", review_refs=("synthetic",),
                         review_authority=lambda digest, *_: digest == profile.digest)
        task = brain.create_task(task_id="task_001", application="files", scope_id=cap.scope_id, window_id="win_001")
        self.slots = {"slot_001": "المجلد ١" if skill == CREATE else "خطة ١.txt", "slot_002": "المجلد ٢"}
        self.session = ExplorerWireSession(
            supervised_test=fixture,
            task=task, contract=self.contract, catalog=Catalog(C / "evaluation/track_c/fixtures/intent_catalog.v1.json"),
            profile=profile, session_id="session_001", window_id="win_001", scope_ref="scope_001",
            slot_authority=lambda s,t,v: v in self.slots, evidence_slot_authority=lambda s,t,v: v in self.slots,
            approval_authority=lambda d,a: d == self.grant, local_read=self.adapter.observe,
            bind_intent=lambda i,p,v: self.port.set_intent(i,p,v,self.slots[v]),
            trusted_observation=lambda msg: msg in self.messages)
        self.host = EventHost(RuntimeDriver(self.session, self.port, stop_runtime=self.port.stop),
                              poll_interval=.01)
        self.addCleanup(self.host.close)
        self.grant = None
        self.skill, self.param = skill, cap.parameter
        self.assertEqual(self.intent("slot_001"), "accepted_fixture" if fixture else "adapter_pending")

    def intent(self, slot):
        epoch = self.host.begin_input()
        rev = self.session.snapshot().intent_revision
        msg = dict(self.demo.message("IntentUpdate"), skill_id=self.skill, references=None, intent_id="intent_"+uuid4().hex,
                   timestamp=stamp(datetime.now(timezone.utc)), update_type="modify" if rev else "new",
                   base_intent_revision=rev, parameters={self.param: slot})
        return self.host.submit_intent(msg, input_epoch=epoch).decision.status

    def pending(self, operation):
        msg = wait(lambda: self.host.view().approval_proposal)
        self.assertEqual(msg["op"], operation)
        return msg

    def checked_state(self):
        state = self.session.state()
        observation = next(m for m in self.messages
                           if m["message_type"] == "Observation"
                           and m["observation_id"] == state["last_observation_id"])
        self.assertTrue(self.demo.v.review_state_evidence(
            state, observation, expected_scope_ref="scope_001"))
        return state

    def approve(self, operation):
        action = self.pending(operation)
        self.grant = Sandbox.approval(action)
        view = self.host.view()
        self.assertTrue(self.demo.v.review_approval_identity(action, self.grant,
            current_intent_revision=view.intent_revision, current_plan_revision=view.plan_revision))
        self.assertTrue(self.host.approve(self.grant))

    def test_real_catalog_keeps_pending_gate(self):
        self.setup_lab(fixture=False)
        self.assertEqual(self.backend.native_calls, [])

    def test_revision_and_distinct_approvals(self):
        self.setup_lab()
        self.host.start()
        self.approve("choose_new_folder")
        self.approve("fill_folder_name")
        old = self.pending("confirm_folder_name")
        self.assertEqual(self.intent("slot_002"), "accepted_fixture")
        self.assertFalse(self.host.approve(Sandbox.approval(old)))
        self.approve("fill_folder_name")
        self.approve("confirm_folder_name")
        wait(lambda: self.host.view().status == "succeeded")
        state = self.checked_state()
        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["explorer_evidence"]["observed_name_ref"], "slot_002")
        self.assertEqual(self.verified_slots[-1], "slot_002")
        self.assertEqual(self.verified_slots[1], "slot_001")
        self.assertEqual([p.name for p in self.root.iterdir()], [self.slots["slot_002"]])
        self.assertEqual(self.backend.native_calls.count("choose_new_folder"), 1)
        self.host.stop()
        self.assertEqual(self.checked_state()["status"], "completed")

    def test_stop_partial_between_actions(self):
        self.setup_lab()
        self.host.start()
        self.approve("choose_new_folder")
        self.pending("fill_folder_name")
        self.host.stop()
        self.assertEqual(self.checked_state()["status"], "partial_creation")
        self.assertEqual(len(list(self.root.iterdir())), 1)

    def test_stop_before_commit(self):
        self.setup_lab()
        self.host.start()
        self.pending("choose_new_folder")
        entered, resume = Event(), Event()
        self.backend.before_commit = lambda: (entered.set(), resume.wait(3))
        self.approve("choose_new_folder")
        try:
            self.assertTrue(entered.wait(2))
            stopped = Event()
            original = self.adapter.stop
            self.adapter.stop = lambda: (original(), stopped.set())
            thread = Thread(target=self.host.stop)
            thread.start()
            self.assertTrue(stopped.wait(1))
        finally:
            resume.set()
        thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_stop_during_create_keeps_exact_result(self):
        self.setup_lab()
        self.host.start()
        self.pending("choose_new_folder")
        entered, resume = Event(), Event()
        self.backend.after_commit = lambda: (entered.set(), resume.wait(3))
        self.approve("choose_new_folder")
        try:
            self.assertTrue(entered.wait(2))
            self.assertTrue(self.host.stop().requires_reconciliation)
        finally:
            resume.set()
        wait(lambda: not self.host.view().requires_reconciliation)
        state = self.checked_state()
        self.assertEqual(state["status"], "partial_creation")
        result = next(m for m in self.messages if m.get("status") == "partial_creation"
                      and m["message_type"] == "ActionResult")
        self.assertEqual(state["explorer_evidence"], result["explorer_evidence"])
        self.assertEqual(self.backend.native_calls, ["open_new_menu", "choose_new_folder"])

    def test_correction_during_creation_does_not_create_twice(self):
        self.setup_lab()
        self.host.start()
        self.pending("choose_new_folder")
        entered, resume = Event(), Event()
        self.backend.after_commit = lambda: (entered.set(), resume.wait(3))
        self.approve("choose_new_folder")
        try:
            self.assertTrue(entered.wait(2))
            self.assertEqual(self.intent("slot_002"), "accepted_fixture")
        finally:
            resume.set()
        self.approve("fill_folder_name")
        self.approve("confirm_folder_name")
        wait(lambda: self.host.view().status == "succeeded")
        self.assertEqual(self.verified_slots[-1], "slot_002")
        self.assertEqual(self.verified_slots[1], "slot_001")
        self.assertEqual([p.name for p in self.root.iterdir()], [self.slots["slot_002"]])
        self.assertEqual(self.backend.native_calls.count("choose_new_folder"), 1)

    def test_late_rename_settles_original_slot_without_completing_new_goal(self):
        self.setup_lab()
        self.host.start()
        self.approve("choose_new_folder")
        self.approve("fill_folder_name")
        self.pending("confirm_folder_name")
        entered, resume = Event(), Event()
        self.backend.after_commit = lambda: (entered.set(), resume.wait(3))
        self.approve("confirm_folder_name")
        try:
            self.assertTrue(entered.wait(2))
            self.assertEqual(self.intent("slot_002"), "accepted_fixture")
        finally:
            resume.set()
        wait(lambda: self.host.view().status in {"no_plan", "needs_review"})
        self.assertFalse(self.host.view().requires_reconciliation)
        self.assertEqual(self.verified_slots[-1], "slot_001")
        self.assertEqual(self.session.state()["status"], "blocked")
        self.assertEqual([p.name for p in self.root.iterdir()], [self.slots["slot_001"]])
        self.assertEqual(self.backend.native_calls.count("choose_new_folder"), 1)

    def test_evidence_identity_cannot_drift_across_observations(self):
        self.setup_lab()
        self.host.start()
        self.approve("choose_new_folder")
        self.pending("fill_folder_name")
        for field, value in (("artifact_ref", "artifact_077"), ("observed_parent_ref", "dir_077"),
                             ("scope_ref", "scope_077"), ("observation_id", "obs_077")):
            msg = self.port.capture()
            msg["explorer_evidence"][field] = value
            self.messages.append(msg)
            with self.assertRaises(ValueError):
                self.session._decode(msg)

    def test_exact_search_skips_enter(self):
        self.setup_lab(FIND)
        wanted = self.root / self.slots["slot_001"]
        wanted.touch()
        self.backend.results = (wanted,)
        self.host.start()
        wait(lambda: self.host.view().status == "succeeded")
        self.assertEqual(self.checked_state()["total_steps"], 2)
        self.assertEqual(self.backend.native_calls, ["focus_search", "type_filename"])

    def test_optional_search_needs_approval_and_independent_result(self):
        self.setup_lab(FIND)
        wanted = self.root / self.slots["slot_001"]
        wanted.touch()
        self.backend.results = ()
        self.host.start()
        self.pending("submit_search")
        self.backend.after_commit = lambda: setattr(self.backend, "results", (wanted,))
        self.approve("submit_search")
        wait(lambda: self.host.view().status == "succeeded")
        self.assertEqual(self.checked_state()["total_steps"], 3)
        self.assertEqual(self.backend.native_calls.count("submit_search"), 1)

    def test_duplicate_blocks_creation(self):
        self.setup_lab()
        (self.root / self.slots["slot_001"]).mkdir()
        self.host.start()
        wait(lambda: self.host.view().status == "no_plan")
        self.assertEqual(self.backend.native_calls, [])

    def test_ambiguous_no_enter(self):
        self.setup_lab(FIND)
        hits = []
        for i in ("a", "b"):
            (self.root / i).mkdir()
            path = self.root / i / self.slots["slot_001"]
            path.touch()
            hits.append(path)
        self.backend.results = tuple(hits)
        self.host.start()
        wait(lambda: self.host.view().status == "no_plan")
        self.assertEqual(self.backend.native_calls, ["focus_search", "type_filename"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
