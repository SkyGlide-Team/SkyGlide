import json
import tempfile
import unittest
from pathlib import Path
from intelligence import (Catalog, CatalogSession, Condition, GoalDelta, SkyGlideBrain,
                          validate_update, build_world_state, EvidenceFact)
from evaluation.track_c.catalog_cases import build_cases
from evaluation.track_c.eval_catalog_qwen import score

CATALOG_PATH=Path(__file__).resolve().parents[2]/"evaluation/track_c/fixtures/intent_catalog.v1.json"
CATALOG=Catalog(CATALOG_PATH)
EXAMPLES=json.loads(CATALOG_PATH.read_text())["intent_update_examples"]


class CatalogTests(unittest.TestCase):
    def test_actual_examples(self):
        for kind,payload in EXAMPLES.items():
            event,verdict=validate_update(CATALOG,payload)
            self.assertEqual(event.update_type,kind)
            self.assertEqual(verdict.code,"cancel" if kind=="cancel" else "fixture_only")
            self.assertIs(verdict.live_execution,False)

    def test_reject_raw_data_and_unknown_fields(self):
        raw={**EXAMPLES["new"],"parameters":{"folder_name":"private folder"}}
        with self.assertRaises(ValueError):
            validate_update(CATALOG,raw)
        with self.assertRaises(ValueError):
            validate_update(CATALOG,{**EXAMPLES["new"],"raw_input":"secret"})
        with self.assertRaises(ValueError):
            validate_update(CATALOG,{**EXAMPLES["new"],"references":{"text":"secret"}})

    def test_policy_and_missing_fields(self):
        p=EXAMPLES["new"]
        for skill,params,code,confirm in (
            ("files.delete",{"filename":"slot_1"},"blocked",False),
            ("gmail.send",{"recipient":"slot_1"},"adapter_pending",True),
            ("excel.create_sheet",{"sheet_name":"slot_1"},"adapter_pending",False),
        ):
            _,verdict=validate_update(CATALOG,{**p,"skill_id":skill,"parameters":params})
            self.assertEqual(verdict.code,code)
            self.assertEqual(verdict.requires_confirmation,confirm)
        with self.assertRaises(ValueError):
            validate_update(CATALOG,{**p,"parameters":{}})
        with self.assertRaises(ValueError):
            validate_update(CATALOG,{**EXAMPLES["cancel"],"parameters":{"folder_name":"slot_1"}})

    def test_all_curated_cases_score_ground_truth(self):
        cases=build_cases()
        self.assertEqual(len(cases),122)
        covered={x["expected"]["skill_id"] for x in cases if x["id"].startswith("catalog")}
        self.assertEqual(covered,{s.skill_id for s in CATALOG.skills})
        for case in cases:
            with self.subTest(case=case["id"]):
                row=score(CATALOG,case,json.dumps(case["expected"],ensure_ascii=False),mode="catalog")
                self.assertTrue(row["correct"])


# Explicit software-test fixture, NOT an extracted or approved product skill.
SKILL={"skill_id":"bookmarks.create_folder","skill_version":1,"application":"browser",
       "parameters":[],"evidence_refs":["fixture-evidence"],
       "steps":[{"step_id":"create","action":"type_text","target":"new_folder_name",
                 "arguments":{"text":"$slot.folder_name"},
                 "preconditions":[{"fact":"folder_dialog.open","value":True}],
                 "expected_effects":[{"fact":"folder.created_name","value":"$slot.folder_name"}]}]}

def observation(n,slot=None):
    obs={"observation_id":f"obs_{n}","timestamp_ms":n*100,"application":"browser",
         "window_id":"w1","sanitized":True,"elements":[{"element_id":"e1"}]}
    facts={"folder_dialog.open":True}
    if slot:
        facts["folder.created_name"]=slot
    grounded=[EvidenceFact(key=k,value=v,observation_id=obs["observation_id"],element_ids=("e1",))
              for k,v in facts.items()]
    return obs,grounded

class SessionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"world.db"
        self.brain=SkyGlideBrain(self.path)
        self.task=self.brain.create_task(task_id="task_001",application="browser",scope_id="fixture",
                                         window_id="w1")
    def tearDown(self):
        self.temp.cleanup()

    def bridge(self, *, fixture=True, slots=True):
        return CatalogSession(self.task,catalog=CATALOG,session_id="session_001",fixture_runtime=fixture,
            slot_authority=lambda session,task,slot: slots and slot in ("slot_001","slot_002"),
            resolve_binding=lambda event,ops: GoalDelta(upserts=(
                Condition(fact="folder.created_name",value="$slot.folder_name"),)))

    def approve_fixture(self):
        for op in self.brain.import_skill(SKILL,scope_id="fixture",approved_for_storage=True):
            self.brain.review_knowledge(op.transition_id,reviewer="unit-test",approve=True,
                                        evidence_refs=op.evidence_refs,expected_revision=1)

    def send(self,bridge,kind):
        epoch=bridge.begin_input()
        return bridge.submit(EXAMPLES[kind],input_epoch=epoch)

    def capture(self,bridge,n):
        obs,facts=observation(n)
        bridge.observe(obs,grounded_facts=facts,capture_token=bridge.observation_token())

    def test_catalog_alone_cannot_execute(self):
        bridge=self.bridge()
        self.assertEqual(self.send(bridge,"new").status,"binding_missing")
        self.assertIsNone(bridge.next_action())

    def test_live_and_unowned_slots_blocked(self):
        self.approve_fixture()
        bridge=self.bridge(fixture=False)
        self.assertEqual(self.send(bridge,"new").status,"live_disabled")
        self.assertIsNone(bridge.next_action())
        bridge=self.bridge(slots=False)
        self.assertEqual(self.send(bridge,"new").status,"slot_unverified")

    def test_actual_modify_updates_ephemeral_binding_and_invalidates_old_proposal(self):
        self.approve_fixture()
        bridge=self.bridge()
        self.assertEqual(self.send(bridge,"new").status,"accepted_fixture")
        self.capture(bridge,1)
        old=bridge.next_action()
        self.assertEqual(old.transition.action.arguments["text"],"slot_001")
        self.assertEqual(self.send(bridge,"modify").status,"accepted_fixture")
        self.assertFalse(bridge.dispatch_fixture(old,start_authorized_fixture=lambda _:True))
        self.capture(bridge,2)
        new=bridge.next_action()
        self.assertEqual(new.transition.action.arguments["text"],"slot_002")
        self.assertTrue(bridge.dispatch_fixture(new,start_authorized_fixture=lambda _:True))
        obs,facts=observation(3,"slot_002")
        after=build_world_state(obs,scope_id="fixture",grounded_facts=facts)
        result=bridge.finish_action(action_id=new.action_id,intent_revision=new.intent_revision,
                                   plan_revision=new.plan_revision,status="completed",after=after,
                                   approved_for_learning_storage=True,learnable_facts=frozenset({"folder.created_name"}))
        self.assertEqual(result.outcome,"verified")
        self.assertEqual(result.learning,"not_recorded")
        self.assertEqual(bridge.snapshot().status,"succeeded")
        self.assertNotIn(b"slot_002",self.path.read_bytes())

    def test_retired_reviewed_template_invalidates_proposal(self):
        self.approve_fixture()
        bridge=self.bridge()
        self.send(bridge,"new"); self.capture(bridge,1)
        pending=bridge.next_action()
        op=self.brain.approved_operators("browser","fixture")[0]
        self.brain.review_knowledge(op.transition_id,reviewer="unit-test",approve=False,
                                    evidence_refs=op.evidence_refs,expected_revision=2)
        self.assertFalse(bridge.dispatch_fixture(pending,start_authorized_fixture=lambda _:True))

    def test_cancel_stops_pending(self):
        self.approve_fixture()
        bridge=self.bridge()
        self.send(bridge,"new"); self.capture(bridge,1)
        pending=bridge.next_action()
        self.assertEqual(self.send(bridge,"cancel").status,"cancelled")
        self.assertFalse(bridge.dispatch_fixture(pending,start_authorized_fixture=lambda _:True))

if __name__=="__main__":
    unittest.main()
