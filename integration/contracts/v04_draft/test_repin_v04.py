"""Offline regression for the reviewed A repin; no desktop or provider access."""
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from supervised_v04 import A_COMMIT, A_SHA256, SCHEMA_NAME, SupervisedContract, build_supervised, verify_a
from build_draft import load_base

A = Path(os.environ["SKYGLIDE_A_ROOT"]).resolve()
BASE = Path(os.environ["SKYGLIDE_C_ROOT"]).resolve() / "integration/bc_handoff/SkyGlide_Contracts_v0.3.json"
SCHEMA = Path(__file__).with_name(SCHEMA_NAME)

class RepinTests(unittest.TestCase):
    def test_reviewed_pin_and_regeneration(self):
        self.assertEqual(A_COMMIT, "1b38422")
        self.assertEqual(A_SHA256["skyglide/explorer.py"],
                         "327c40d49075092a30ec8c2c26fb86fe0906f4aa2b1e95958a7f33547cfee5d8")
        regenerated = build_supervised(load_base(BASE), verify_a(A))
        self.assertEqual(regenerated, json.loads(SCHEMA.read_text(encoding="utf-8")))
        self.assertFalse(regenerated["x-draft-status"]["production_enabled"])

    def test_source_tampering_rejected_for_every_pin(self):
        for path in A_SHA256:
            with self.subTest(path=path), TemporaryDirectory() as temp:
                root = Path(temp)
                for relative in A_SHA256:
                    dest = root / relative
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(A / relative, dest)
                with (root/path).open("ab") as fh:
                    fh.write(b"\n# deliberate test mutation\n")
                with self.assertRaisesRegex(ValueError, "unexpected_A_source"):
                    verify_a(root)

    def test_both_supervised_skills_and_no_production_opt_in(self):
        for skill in ("files.create_folder", "files.find_file"):
            with self.subTest(skill=skill):
                args = dict(session_id="session_001", task_id="task_001", window_id="win_001",
                            scope_ref="scope_001", skill_id=skill)
                SupervisedContract(BASE, A, supervised_test=True, **args)
                with self.assertRaisesRegex(ValueError, "opt_in"):
                    SupervisedContract(BASE, A, supervised_test=False, **args)

if __name__ == "__main__":
    unittest.main(verbosity=2)
