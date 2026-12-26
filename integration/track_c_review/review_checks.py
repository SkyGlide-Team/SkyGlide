"""Cross-track tests. Run through run_checks.py against isolated pinned trees."""
from dataclasses import replace
from copy import deepcopy
import json
from hashlib import sha256
import sqlite3
import os
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from skyglide.explorer import OPERATIONS, ExplorerAdapter, ExplorerObservation
import test_explorer as a_tests
import test_v04_draft as d_tests

from intelligence import SkillProfile, WireSession, WireContract
from intelligence.candidate_review import inspect_package, inspect_candidate
from intelligence.dynamic_skill_adapter import CapabilityProfile, canonical_digest, compile_research_candidate
from intelligence.explorer_review import CREATE, FIND

A = Path(os.environ["SKYGLIDE_A_ROOT"])
C = Path(os.environ["SKYGLIDE_C_ROOT"])
PACKAGES = Path(os.environ["SKYGLIDE_PACKAGES"])
PINS = json.loads(Path(__file__).with_name("pins.json").read_bytes())
EVIDENCE = A / "docs/track_a_evidence"
MANIFEST = json.loads((A / "docs/explorer_capabilities.json").read_bytes())
CASES = json.loads((EVIDENCE / "explorer_windows.json").read_bytes())["scenarios"]
CONTRACT = C / "integration/bc_handoff/SkyGlide_Contracts_v0.3.json"


def setup_sources():
    # Use D's own fixture builder for synthetic wire pairs. Keep those distinct
    # from A's actual Windows observations and their different slot namespace.
    d_tests.DraftTests.setUpClass()
    fixture = d_tests.DraftTests()
    draft = fixture.v.draft
    chrome = CapabilityProfile.model_validate_json((A / "docs/chrome_bookmarks_capabilities.json").read_bytes())
    profiles = {"bookmarks.add_bookmark": chrome, "bookmarks.search": chrome}
    for skill in (CREATE, FIND):
        profiles[skill] = SkillProfile.explorer_review(
            skill, manifest=MANIFEST, operations=OPERATIONS, draft=draft)
    return fixture, profiles


def replay(name, key=None):
    case = CASES[name]
    if case["passed"] is not True:
        raise ValueError("upstream scenario failed")
    data = case["evidence"]
    if key:
        data = data[key]
    return ExplorerObservation(**dict(data, controls=tuple(data["controls"])))


class Compatibility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture, cls.profiles = setup_sources()
        cls.validator = cls.fixture.v
        cls.draft = cls.validator.draft
        cls.folder, cls.search = cls.profiles[CREATE], cls.profiles[FIND]

    def test_recovered_memory_is_inert_and_matches_the_five_sources(self):
        research = Path(os.environ["SKYGLIDE_RESEARCH"])
        for name, digest in PINS["research"].items():
            self.assertEqual(sha256((research / name).read_bytes()).hexdigest(), digest)
        for name, pin in PINS["packages"].items():
            self.assertEqual(sha256((research / name).read_bytes()).hexdigest(), pin["sha256"])
        with ZipFile(research / "SkyGlide_TrackB_NB15_Recovered_Memory.zip") as archive:
            manifest = json.loads(archive.read("recovery_manifest.json"))
            for name, digest in manifest["files"].items():
                self.assertEqual(sha256(archive.read(name)).hexdigest(), digest)
            records = json.loads(archive.read("nb14_8_canonical_skill_registry_recovered.json"))
            db = sqlite3.connect(":memory:")
            self.addCleanup(db.close)
            db.deserialize(archive.read("skyglide_skill_memory_v3_recovered.sqlite"))
        db.execute("PRAGMA query_only=ON")
        self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
        stored = {}
        for skill, raw, digest in db.execute("SELECT skill_id,payload,sha256 FROM canonical_skill_candidates"):
            self.assertEqual(sha256(raw.encode()).hexdigest(), digest)
            stored[skill] = json.loads(raw)
        self.assertEqual(stored, {r["skill_id"]: r for r in records})
        self.assertEqual(set(stored), set(self.profiles) | {"bookmarks.create_folder"})
        for row in records:
            self.assertIs(row["execution_allowed"], False)
            self.assertIs(row["evidence"]["human_demonstration"], False)
            self.assertEqual(row["review_status"], "pending_team_approval")
        for pin in PINS["packages"].values():
            for skill, identity in pin["candidates"].items():
                self.assertEqual(canonical_digest(stored[skill]["payload"]), identity["payload_digest"])
                # JS recovery serialized whole-valued timing floats as integers.
                # Restore only those two fields on a copy, never change the source pin.
                evidence = deepcopy(stored[skill]["evidence"])
                for frame in evidence["recording_evidence"]["linked_frames"]:
                    for key in ("captured_elapsed_ms", "video_timestamp_sec"):
                        self.assertIn(type(frame[key]), (int, float))
                        frame[key] = float(frame[key])
                self.assertEqual(canonical_digest(evidence), identity["evidence_digest"])
        folder = stored["bookmarks.create_folder"]
        proof = folder["evidence"]
        frames = json.loads((EVIDENCE / (proof["demonstration_id"] + ".frames.json")).read_bytes())["frames"]
        for link in proof["linked_frames"]:
            self.assertEqual(frames[link["frame_index"]], link)
        with ZipFile(research / "SkyGlide_TrackB_Contract_v03_Handoff.zip") as handoff:
            candidate = json.loads(handoff.read("skills.json"))
        self.validator.validate(candidate)
        self.assertEqual(candidate["review_status"], "candidate")
        self.assertEqual(candidate["skill_id"], folder["skill_id"])
        with self.assertRaises(ValueError):
            SkillProfile(WireContract(CONTRACT), candidate, scope_id="chrome.english.bookmarks_bar")

    def test_packages(self):
        seen = set()
        for name, pin in PINS["packages"].items():
            path = PACKAGES / name
            reviews = inspect_package(path, package_pin=pin, evidence_dir=EVIDENCE,
                                      contract=self.draft, profiles=self.profiles)
            for item in reviews:
                seen.add(item.skill_id)
                self.assertFalse(item.execution_allowed)
                self.assertFalse(hasattr(item, "operators"))
                self.assertTrue(item.uncertainties and item.unmapped_steps and item.missing_goal_verifiers)
                with ZipFile(path) as archive:
                    payload = json.loads(archive.read(pin["candidates"][item.skill_id]["member"]))
                # The production compiler's gate stays closed on the unchanged input.
                with self.assertRaisesRegex(ValueError, "uncertainty"):
                    compile_research_candidate(payload, frame_hashes=item.frame_hashes,
                                               meaning=None, capabilities=self.profiles[item.skill_id])
                print(item.skill_id, "demo/contract steps", len(item.demonstrated),
                      len(item.required_operations), "unmapped demo indices", item.unmapped_steps,
                      "missing wire verification", item.missing_goal_verifiers, "inert")
        self.assertEqual(seen, set(self.profiles))

    def test_candidate_tampering(self):
        name, pin = next(iter(PINS["packages"].items()))
        skill, identity = next(iter(pin["candidates"].items()))
        with ZipFile(PACKAGES / name) as archive:
            member = identity["member"]
            payload = json.loads(archive.read(member))
            sidecar = json.loads(archive.read(member.replace(".candidate.", ".evidence.")))
        for change in ("approval", "frame", "manifest", "step", "verification", "human"):
            evidence = deepcopy(sidecar)
            recording = evidence["recording_evidence"]
            if change == "approval":
                evidence["execution_allowed"] = True
            elif change == "frame":
                recording["linked_frames"][1]["captured_elapsed_ms"] += 1
            elif change == "manifest":
                recording["frame_manifest_sha256"] = "0" * 64
            elif change == "step":
                evidence["original_step_frame_ids"][0] += 1
            elif change == "verification":
                evidence["verification_frame_ids"] = []
            else:
                evidence["human_demonstration"] = True
            # Check semantic rejection even when the sidecar digest is updated.
            for digest in (identity["evidence_digest"], canonical_digest(evidence)):
                with self.subTest(change=change, digest=digest), self.assertRaises(ValueError):
                    inspect_candidate(payload, evidence, skill_id=skill,
                                      pin=dict(identity, evidence_digest=digest), evidence_dir=EVIDENCE,
                                      contract=self.draft, profile=self.profiles[skill])

    def test_contract_gates_and_approvals(self):
        wire = WireContract(CONTRACT, expected_sha256=
                            "d0a8bebaa011394b46723b0aa2c1ef10feb678ea9afed8bc5416eb68077ce915")
        for profile in (self.folder, self.search):
            self.assertFalse(hasattr(profile, "register"))
            for i, step in enumerate(profile.steps):
                plan = self.draft["x-operation-plans"][profile.skill_id]["steps"][i]
                action = dict(self.fixture.message("Action"), skill_id=profile.skill_id,
                              step_index=i, requires_approval=step.requires_approval,
                              approval_id="approval_001" if step.requires_approval else None,
                              parameters={plan["parameter"]: "slot_001"} if plan["parameter"] else {},
                              **{k: plan[k] for k in ("op", "action_type", "key", "expected_effect")})
                self.validator.review_shape_only(action)
                with self.assertRaises(ValueError):
                    self.validator.validate(action)
                with self.assertRaises(ValueError):
                    wire.validate(action, "Action")
                if step.requires_approval:
                    with self.assertRaises(ValueError):
                        self.validator.review_shape_only(dict(action, requires_approval=False, approval_id=None))
        self.assertEqual([s.requires_approval for s in self.folder.steps], [False, True, True, True])
        self.assertEqual([s.optional for s in self.search.steps], [False, False, True])
        self.assertTrue(self.search.steps[-1].requires_approval)

    def test_manifest_drift(self):
        for key, value in (("target", "different"), ("role", "textbox"), ("requires_approval", False),
                           ("first_filesystem_mutation", False), ("expected_effect", "folder_exact_name")):
            manifest = deepcopy(MANIFEST)
            manifest["skills"][CREATE]["operations"][1][key] = value
            with self.assertRaises(ValueError):
                SkillProfile.explorer_review(CREATE, manifest=manifest, operations=OPERATIONS, draft=self.draft)

    def test_windows_replay(self):
        cases = {
            "corrected_folder_and_stop_after_rename": ("read_after_stop", "folder_final"),
            "duplicate_folder": (None, "duplicate"),
            "stop_before_create": (None, "cancelled"),
            "stop_after_create": (None, "partial_creation"),
            "unique_search_without_submit": ("observation", "search_verified"),
            "ambiguous_search_without_submit": ("observation", "ambiguous"),
            "optional_submit_stays_unverified_without_result": ("observation", "unverified"),
        }
        self.assertEqual(set(CASES), set(cases))
        for name, (key, expected) in cases.items():
            observed = replay(name, key)
            profile = self.search if key == "observation" else self.folder
            self.assertEqual(profile.assess(observed, revision=observed.revision, slot="test.slot.3"), expected)
        corrected = "corrected_folder_and_stop_after_rename"
        self.assertEqual(self.folder.assess(replay(corrected, "read_after_create"), revision=2,
                                           slot="test.slot.2"), "partial_creation")
        final = replay(corrected, "read_after_stop")
        self.assertEqual(self.folder.assess(final, revision=3, slot="test.slot.2"), "needs_reconciliation")

    def test_ambiguous_or_unknown_is_never_success(self):
        obs = replay("unique_search_without_submit", "observation")
        for change in (dict(search_query_entered=False), dict(disk_exact_count=None),
                       dict(search_exact_count=True), dict(search_exact_count=2), dict(search_result_count=0)):
            self.assertNotEqual(self.search.assess(replace(obs, **change), revision=1, slot="slot_001"),
                                "search_verified")
        before = replay("stop_before_create")
        self.assertEqual(self.folder.assess(replace(before, in_directory=False), revision=1,
                                            slot="slot_001"), "needs_reconciliation")
        partial = replay("stop_after_create")
        for change in (dict(folder_state="renamed"), dict(folder_state="unknown"),
                       dict(artifact_present=False), dict(new_directory_count=2)):
            self.assertEqual(self.folder.assess(replace(partial, **change), revision=1, slot="slot_001"),
                             "needs_reconciliation")
        self.assertEqual(self.folder.assess(replay("stop_before_create"), revision=1, slot="slot_001",
                                            mutation_attempted=True), "needs_reconciliation")

    def pair(self, *, find=False, final=False, n=2):
        state, obs = self.fixture.evidence_pair(find=find, final=final, n=n)
        observed = replay("unique_search_without_submit", "observation") if find else replay("stop_after_create")
        if final:
            # Explicit synthetic adaptation to the D fixture's slot/revision.
            observed = replace(replay("corrected_folder_and_stop_after_rename", "read_after_stop"),
                               revision=1, artifact_slot_ref="slot_001")
        return dict(profile=self.search if find else self.folder, validator=self.validator, state=state,
                    observation=obs, observed=observed, scope_ref="scope_001", session_id="session_001",
                    task_id="task_001", window_id="win_001", skill_version=1, intent_revision=1, plan_revision=1,
                    slot="slot_001", attests=lambda *_: True)

    def test_offline_d_pairs(self):
        for ctx, outcome in ((self.pair(), "partial_creation"), (self.pair(final=True), "folder_final"),
                             (self.pair(find=True), "search_verified"), (self.pair(find=True, n=3), "search_verified")):
            self.assertEqual(WireSession.review_explorer_evidence(**ctx), outcome)
            for message in ("state", "observation"):
                with self.assertRaises(ValueError):
                    self.validator.validate(ctx[message])
            with self.assertRaises(PermissionError):
                WireSession.review_explorer_evidence(**dict(ctx, attests=None))
            for change in (dict(intent_revision=2), dict(plan_revision=2), dict(slot="slot_fff"),
                           dict(skill_version=2), dict(window_id="win_002"), dict(scope_ref="scope_abc"), dict(task_id="task_002")):
                with self.assertRaises(ValueError):
                    WireSession.review_explorer_evidence(**dict(ctx, **change))

    def test_optional_search_is_bounded(self):
        def optional(obs, submitted=False):
            return self.search.optional_submission(obs, revision=1, slot="slot_001",
                                                   already_submitted=submitted)

        for name in ("unique_search_without_submit", "ambiguous_search_without_submit",
                     "optional_submit_stays_unverified_without_result"):
            self.assertIsNone(optional(replay(name, "observation")))
        empty = replace(replay("optional_submit_stays_unverified_without_result", "observation"),
                        search_focused=True)
        step = optional(empty)
        self.assertEqual(step.op, "submit_search")
        self.assertTrue(step.requires_approval)
        self.assertIsNone(optional(empty, submitted=True))
        for change in (dict(disk_exact_count=None), dict(stopped=True), dict(controls=()),
                       dict(search_query_entered=False), dict(search_exact_count=2)):
            self.assertIsNone(optional(replace(empty, **change)))

    def test_partial_action_linkage(self):
        ctx = self.pair()
        ctx["action"] = dict(self.fixture.create_action(1), observation_id="obs_002")
        ctx["observation"]["timestamp"] = "2026-12-23T12:00:06Z"
        ctx["state"]["timestamp"] = "2026-12-23T12:00:08Z"
        result = dict(self.fixture.message("ActionResult"), status="partial_creation", error_code="cancelled",
                      observation_before="obs_002", observation_after="obs_001",
                      explorer_evidence=ctx["state"]["explorer_evidence"])
        self.assertEqual(WireSession.review_explorer_evidence(**ctx, result=result), "partial_creation")
        with self.assertRaises(ValueError):
            self.validator.validate(result)
        for change in (dict(action_id="act_abc"), dict(observation_before="obs_001"), dict(plan_revision=2),
                       dict(explorer_evidence=dict(result["explorer_evidence"], artifact_ref="artifact_abc"))):
            with self.assertRaises(ValueError):
                WireSession.review_explorer_evidence(**ctx, result=dict(result, **change))

    def test_adapter_search_distinguishes_exact_duplicate_and_wrong_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            sub = root / "sub"
            sub.mkdir()
            wanted = sub / "خطة.txt"
            wanted.touch()
            backend = a_tests.ExplorerBackend(root)
            adapter = ExplorerAdapter(backend, root, self.search.scope_id, FIND, settle_timeout=0.1)
            try:
                adapter.set_intent(1, "slot_001", wanted.name)
                a_tests.execute(adapter, "focus_search")
                backend.results = (wanted,)
                result = a_tests.execute(adapter, "type_filename")
                self.assertEqual(self.search.assess(result.observed, revision=1, slot="slot_001"),
                                 "search_verified")
                self.assertIsNone(self.search.optional_submission(result.observed, revision=1,
                                                                  slot="slot_001", already_submitted=False))
                (root / wanted.name).touch()
                self.assertEqual(self.search.assess(adapter.observe(), revision=1, slot="slot_001"),
                                 "ambiguous")
                backend.results = (root.parent / wanted.name,)
                self.assertEqual(self.search.assess(adapter.observe(), revision=1, slot="slot_001"),
                                 "unverified")
                self.assertEqual(backend.native_calls, ["focus_search", "type_filename"])
            finally:
                adapter.close()

    def test_real_adapter_with_upstream_test_backend(self):
        # No B inputs or live UI. A's fixture drives real temporary disk changes.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            backend = a_tests.ExplorerBackend(root)
            adapter = ExplorerAdapter(backend, root, self.folder.scope_id, CREATE, settle_timeout=0.1)
            try:
                adapter.set_intent(1, "slot_001", "مجلد التحقق")
                a_tests.execute(adapter, "open_new_menu")
                denied = adapter.execute(adapter.propose("choose_new_folder"))
                self.assertEqual(denied.status, "approval_required")
                self.assertEqual(list(root.iterdir()), [])
                a_tests.execute(adapter, "choose_new_folder")
                adapter.stop()
                ctx = self.pair()
                ctx["observed"] = adapter.observe()
                self.assertEqual(WireSession.review_explorer_evidence(**ctx), "partial_creation")
                self.assertEqual(len(list(root.iterdir())), 1)
                self.assertEqual(backend.native_calls, ["open_new_menu", "choose_new_folder"])
            finally:
                adapter.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
