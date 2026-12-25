import importlib.util
import json
from pathlib import Path

import tempfile
import unittest

RUNNER = Path(__file__).resolve().parents[2] / "integration/ac_event_host/run_event_host_acceptance.py"
spec = importlib.util.spec_from_file_location("native_acceptance_runner", RUNNER)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def write_bookmarks(path, children):
    path.write_text(json.dumps({
        "roots": {"bookmark_bar": {"type": "folder", "children": children},
                  "other": {"type": "folder", "children": [{"type": "folder", "name": "دراستي"}]}}
    }), encoding="utf-8")



class NativeFileOracleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "Bookmarks"
        self.addCleanup(self.tmp.cleanup)

    def test_independent_file_counts_exact_folder_only(self):
        write_bookmarks(self.path, [
            {"type": "folder", "name": "مصادري", "children": []},
            {"type": "url", "name": "دراستي"},
            {"type": "folder", "name": "مصادري إضافية", "children": [
                {"type": "folder", "name": "دراستي"}
            ]},
        ])
        self.assertEqual(runner.bookmark_file_counts(self.path, "مصادري", "دراستي"), (1, 0))

    def test_oracle_detects_duplicate_and_original(self):
        write_bookmarks(self.path, [{"type":"folder","name":"مصادري"}] * 2 +
                        [{"type":"folder","name":"دراستي"}])
        self.assertEqual(runner.bookmark_file_counts(self.path, "مصادري", "دراستي"), (2, 1))

    def test_oracle_refuses_missing_or_malformed_file(self):
        with self.assertRaises(FileNotFoundError):
            runner.bookmark_file_counts(self.path, "new", "old")
        self.path.write_text('{"roots":{"bookmark_bar":{"type":"url","children":[]}}}')
        with self.assertRaises(RuntimeError):
            runner.bookmark_file_counts(self.path, "new", "old")

    def test_macos_oracle_waits_for_actual_data(self):
        profile = Path(self.tmp.name) / "profile"
        (profile / "Default").mkdir(parents=True)
        sandbox = runner.MacSandbox()
        sandbox.profile = profile
        path = profile / "Default" / "Bookmarks"
        write_bookmarks(path, [{"type":"folder","name":"new"}])
        self.assertEqual(sandbox.file_counts("new", "old", (1, 0), timeout=.1), (1, 0))
        with self.assertRaisesRegex(RuntimeError, "mismatch"):
            sandbox.file_counts("new", "old", (0, 0), timeout=.01)
