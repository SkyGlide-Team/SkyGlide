"""NB16 audit against pinned NB15, A manifests, D supervised operations and C intake."""
from hashlib import sha256
import json
import os
from pathlib import Path
import unittest
from zipfile import ZipFile

from skyglide.explorer import OPERATIONS
from supervised_v04 import SupervisedContract
from track_d.intent_bridge import TaskSlots
from intelligence.candidate_review import _verify_recording
from intelligence.explorer_review import ExplorerProfile
from intelligence.dynamic_skill_adapter import compile_research_candidate
from decision_policy import score
from review_checks import A, CONTRACT, EVIDENCE, MANIFEST, PINS

ROOT = Path(os.environ["SKYGLIDE_RESEARCH"])


def digest(data):
    return sha256(data).hexdigest()


class Alignment(unittest.TestCase):
    def archive(self, key):
        name, = [n for n in PINS["research"] if key in n]
        self.assertEqual(digest((ROOT/name).read_bytes()), PINS["research"][name])
        z = self.enterContext(ZipFile(ROOT/name))
        self.assertEqual(len(z.namelist()),len(set(z.namelist())))
        if "SHA256SUMS.txt" in z.namelist():
            sums = dict(line.split(None,1)[::-1] for line in z.read("SHA256SUMS.txt").decode().splitlines() if line)
            self.assertEqual(sums,{k:digest(z.read(k)) for k in z.namelist() if k!="SHA256SUMS.txt"})
        return z

    def test_scoring(self):
        cat = {"files.find_file":{"filename":"string"}}
        ready = ("ready","files.find_file",{"filename":"أمل.txt"})
        ambiguous = ("clarify","unknown",{})
        unsupported = ("unknown","unknown",{})
        missing = ("clarify","files.find_file",{})
        result = score([("جد أمل.txt",ready,ready),("folder",ambiguous,ready),
                        ("find",missing,None),("draw",unsupported,unsupported)],cat)
        self.assertEqual(result["invalid"],2)
        self.assertEqual(result["exact"],.5)
        self.assertEqual(result["false_ready_rate"],1/3)
        self.assertEqual(result["ready_precision"],.5)

    def test_prefreeze(self):
        p, replay = self.archive("NB15_Prefreeze"), self.archive("NB17")
        lock = json.loads(Path(__file__).with_name("decision_lock.json").read_bytes())
        snapshot = json.loads(p.read("freeze_candidate.json"))
        for k in ("generation","files","model_id","model_revision","decision_values_proposed","output_columns_proposed"):
            self.assertEqual(snapshot[k],lock[k])
        self.assertFalse(lock["held_out_authorized"])
        self.assertEqual(lock["predictor"],"v4")
        for name,h in lock["files"].items():
            self.assertEqual(h,digest(p.read(name)))
        self.assertEqual(179,len(set(json.loads(p.read("known_development_hashes.json"))["hashes"])))
        results = json.loads(replay.read("replay_summary.json"))
        self.assertFalse(results["fresh_model_inference"] or results["heldout_inputs_seen"])
        self.assertEqual((results["fully_recomputed_rows"],results["carried_forward_truncated_pass_flags"]),(9,1))
        for name,h in results["source_hashes"].items():
            if name in p.namelist():
                self.assertEqual(h,digest(p.read(name)))

    def test_alignment(self):
        z = self.archive("NB16")
        raw = self.archive("Recovered_Memory").read("nb14_8_canonical_skill_registry_recovered.json")
        self.assertEqual(json.loads(z.read("candidate_registry.json"))["source_registry_sha256"],digest(raw))
        prior = {x["skill_id"]:x for x in json.loads(raw)}
        catalog = {x["skill_id"]:x["required_parameters"] for x in
                   json.loads(self.archive("NB15_Prefreeze").read("catalog.json"))}
        index = json.loads(z.read("evidence_index.json"))
        self.assertEqual(index["source_archive_sha256"],PINS["research"]["SkyGlide-Five-Recording-Evidence.zip"])
        self.assertEqual(set(catalog),set(prior))
        self.assertEqual(len(index["records"]),5)
        self.assertEqual({r["skill_id"] for r in index["records"]},set(catalog))
        self.assertEqual(sum(len(r["linked_frames"]) for r in index["records"]),69)
        self.assertEqual(sum(len(r["all_original_frame_timestamps"]) for r in index["records"]),1068)
        for record in index["records"]:
            skill = record["skill_id"]
            with self.subTest(skill=skill):
                wrapper = json.loads(z.read(f"candidates/{skill}.json"))
                source, alignment = wrapper["source"],wrapper["runtime_alignment"]
                self.assertEqual((wrapper["skill_id"],wrapper["version"],wrapper["review_status"]),
                                 (skill,2,"pending_team_approval"))
                self.assertIs(wrapper["execution_allowed"],False)
                self.assertEqual(source["original_payload"],prior[skill]["payload"])
                self.assertEqual(source["demonstrator"],"computer_use_agent")
                self.assertIsNone(source["session_id"])
                for key in ("demonstration_id","demonstrator","original_step_frame_ids","verification_frame_ids"):
                    self.assertEqual(source[key],record[key])
                links = {x["frame_index"] for x in record["linked_frames"]}
                self.assertTrue(set(source["original_step_frame_ids"]+source["verification_frame_ids"]) <= links)
                for group in ("linked_frames","all_original_frame_timestamps"):
                    _verify_recording(skill,dict(record,frame_manifest_sha256=record["original_frame_manifest_sha256"],
                                                 linked_frames=record[group]),EVIDENCE)
                self.assertEqual(alignment["source_commit"],PINS["refs"]["review/3"])
                for key in ("preconditions","steps","expected_effects","verification_conditions"):
                    self.assertTrue(alignment[key])
                self.assertTrue(all(s["evidence_type"]=="runtime_documentation_not_new_video_observation"
                                    for s in alignment["steps"]))
                self.assertEqual(wrapper["parameters"],{k:dict(type=t,required=True) for k,t in catalog[skill].items()})
                self.assertTrue(all(t=="string" for t in catalog[skill].values()))
                slots = TaskSlots("session_001","task_001",skill)
                for i,text in enumerate(("أرشيف صيف ٢٠٣٢", "Aurora 2033")):
                    values = {k:(f"https://example.invalid/{i}" if k=="url" else
                                 text+".txt" if k=="filename" else text) for k in catalog[skill]}
                    refs = slots.update(update_type="modify" if i else "new",parameters=values)["parameters"]
                    self.assertEqual({k:slots.resolve(v) for k,v in refs.items()},values)
                    self.assertTrue(set(refs.values()).isdisjoint(values.values()))
                slots.close()
                if skill.startswith("files."):
                    validator = SupervisedContract(CONTRACT,A,session_id="session_001",task_id="task_001",
                        window_id="win_001",scope_ref="scope_001",skill_id=skill,supervised_test=True)
                    cap = ExplorerProfile.from_sources(skill,manifest=MANIFEST,operations=OPERATIONS,draft=validator.schema)
                    self.assertEqual(alignment["scope"]["alias"],cap.scope_id)
                    for step,operation in zip(alignment["steps"],cap.steps,strict=True):
                        self.assertEqual((step["operation"],step["semantic_target"],step["role_or_action"]),
                                         (operation.op,operation.target,OPERATIONS[operation.op].role))
                        if operation.optional:
                            self.assertIn("OPTIONAL",step["condition"])
                # A versioned review addendum is never a compiler input.
                with self.assertRaises(ValueError):
                    compile_research_candidate(wrapper,frame_hashes=(),meaning=None,capabilities=None)


if __name__=="__main__":
    unittest.main(verbosity=2)
