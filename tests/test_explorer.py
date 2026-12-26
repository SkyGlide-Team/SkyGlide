from pathlib import Path

import pytest

from skyglide.explorer import ExplorerAdapter, ExplorerApproval, ExplorerView
from skyglide.runtime import Refused


class ExplorerBackend:
    def __init__(self, root):
        self.root = root
        self.menu = self.editor = self.query = None
        self.focused = False
        self.results = None
        self.in_directory = True
        self.before_commit = lambda: None
        self.after_commit = lambda: None
        self.native_calls = []

    def read(self, query):
        controls = {"files_new_menu": (1,), "search_input": (4,)}
        if self.menu:
            controls["files_new_folder"] = (2,)
        if self.editor is not None:
            controls["files_folder_name"] = (3,)
        return ExplorerView(self.in_directory, controls, self.editor, self.query,
                            self.focused, self.results, (800, 600),
                            {key: (0, 0, 50, 30) for key in controls})

    def perform(self, operation, identity, text, query, commit):
        self.before_commit()
        commit()
        self.native_calls.append(operation)
        if operation == "open_new_menu":
            self.menu = True
        elif operation == "choose_new_folder":
            self.menu = False
            self.editor = "New folder"
            (self.root / self.editor).mkdir()
        elif operation == "fill_folder_name":
            self.editor = text
        elif operation == "confirm_folder_name":
            (self.root / "New folder").rename(self.root / text)
            self.editor = None
        elif operation == "focus_search":
            self.focused = True
        elif operation == "type_filename":
            self.query = text
        self.after_commit()

    def close(self):
        pass


def task(root, name="Original", skill="files.create_folder"):
    backend = ExplorerBackend(root)
    adapter = ExplorerAdapter(backend, root, "lab", skill, settle_timeout=0.1)
    adapter.set_intent(1, "slot-1", name)
    return adapter, backend


def execute(adapter, operation):
    action = adapter.propose(operation)
    return adapter.execute(action, ExplorerApproval(action, True))


def test_approval_is_single_use_and_correction_preserves_partial_folder(tmp_path):
    adapter, backend = task(tmp_path)
    assert execute(adapter, "open_new_menu").effect_verified
    choice = adapter.propose("choose_new_folder")
    assert adapter.execute(choice).status == "approval_required"
    assert not list(tmp_path.iterdir())
    assert adapter.execute(choice, ExplorerApproval(choice, True)).status == "stale_action"
    assert execute(adapter, "choose_new_folder").observed.folder_state == "partial"
    assert execute(adapter, "fill_folder_name").observed.name_entered
    old = adapter.propose("confirm_folder_name")
    adapter.set_intent(2, "slot-2", "مجلد المراجعة")
    assert adapter.execute(old, ExplorerApproval(old, True)).status == "stale_action"
    assert execute(adapter, "fill_folder_name").effect_verified
    result = execute(adapter, "confirm_folder_name")
    assert result.observed.folder_state == "exact"
    assert result.observed.artifact_slot_ref == "slot-2"
    assert result.observed.folder_exact_count == 1
    assert [p.name for p in tmp_path.iterdir()] == ["مجلد المراجعة"]
    assert backend.native_calls.count("choose_new_folder") == 1


@pytest.mark.parametrize("when", ["before", "after", "after_rename"])
def test_stop_reports_actual_disk_state(tmp_path, when):
    adapter, backend = task(tmp_path)
    execute(adapter, "open_new_menu")
    if when == "before":
        backend.before_commit = adapter.stop
        result = execute(adapter, "choose_new_folder")
        assert result.status == "stopped"
        assert not result.dispatched
        assert not list(tmp_path.iterdir())
    elif when == "after":
        backend.after_commit = adapter.stop
        result = execute(adapter, "choose_new_folder")
        assert result.status == "stopped_with_effect"
        assert result.observed.folder_state == "partial"
        assert result.observed.artifact_present
        assert (tmp_path / "New folder").is_dir()
    else:
        execute(adapter, "choose_new_folder")
        execute(adapter, "fill_folder_name")
        backend.after_commit = adapter.stop
        result = execute(adapter, "confirm_folder_name")
        assert result.status == "stopped_with_effect"
        assert result.observed.folder_state == "exact"
        assert (tmp_path / "Original").is_dir()
    with pytest.raises(Refused, match="no_current_intent"):
        adapter.propose("choose_new_folder")


def test_duplicate_appearing_at_commit_stops_native_mutation(tmp_path):
    adapter, backend = task(tmp_path)
    execute(adapter, "open_new_menu")
    backend.before_commit = lambda: (tmp_path / "Original").mkdir()
    result = execute(adapter, "choose_new_folder")
    assert result.status == "duplicate_name"
    assert result.observed.duplicate_name
    assert not result.dispatched
    assert len(list(tmp_path.iterdir())) == 1


def test_correction_arriving_after_rename_retains_committed_slot(tmp_path):
    adapter, backend = task(tmp_path)
    execute(adapter, "open_new_menu")
    execute(adapter, "choose_new_folder")
    execute(adapter, "fill_folder_name")
    backend.after_commit = lambda: adapter.set_intent(2, "slot-2", "Corrected")
    result = execute(adapter, "confirm_folder_name")
    assert result.status == "intent_changed_after_dispatch"
    assert result.observed.folder_state == "renamed"
    assert result.observed.artifact_slot_ref == "slot-1"
    assert [p.name for p in tmp_path.iterdir()] == ["Original"]


def test_attempted_rename_is_never_dispatched_twice(tmp_path):
    adapter, backend = task(tmp_path)
    execute(adapter, "open_new_menu")
    execute(adapter, "choose_new_folder")
    execute(adapter, "fill_folder_name")

    def uncertain(operation, identity, text, query, commit):
        commit()
        raise Refused("provider_lost")

    backend.perform = uncertain
    first = execute(adapter, "confirm_folder_name")
    assert first.dispatched and first.status == "unverified"
    assert first.observed.folder_state == "partial"
    second = execute(adapter, "confirm_folder_name")
    assert not second.dispatched
    assert [p.name for p in tmp_path.iterdir()] == ["New folder"]


def test_delayed_results_are_attached_to_the_original_query_without_enter(tmp_path, monkeypatch):
    target = tmp_path / "matched.txt"
    target.touch()
    adapter, backend = task(tmp_path, target.name, "files.find_file")
    execute(adapter, "focus_search")
    original = backend.read
    results = iter([None, (), (target,)])

    def read(query):
        if backend.query:
            backend.results = next(results)
        return original(query)

    monkeypatch.setattr(backend, "read", read)
    monkeypatch.setattr("skyglide.explorer.sleep", lambda _: None)
    result = execute(adapter, "type_filename")
    assert result.effect_verified and result.observed.file_exact_match
    assert result.snapshot.proof.path == target
    assert backend.native_calls == ["focus_search", "type_filename"]


def test_search_uses_full_filename_and_scope_and_skips_submit_for_unique_result(tmp_path):
    folder = tmp_path / "folder"
    folder.mkdir()
    wanted = folder / "report.txt"
    wanted.touch()
    (folder / "report.csv").touch()
    adapter, backend = task(tmp_path, "report.txt", "files.find_file")
    execute(adapter, "focus_search")
    backend.after_commit = lambda: setattr(backend, "results", (wanted, folder / "report.csv"))
    result = execute(adapter, "type_filename")
    assert result.observed.search_result_count == 2
    assert result.observed.search_exact_count == result.observed.disk_exact_count == 1
    assert result.observed.file_exact_match
    assert not execute(adapter, "submit_search").dispatched
    assert "submit_search" not in backend.native_calls

    (tmp_path / "report.txt").touch()
    assert adapter.observe().disk_exact_count == 2
    assert not adapter.observe().file_exact_match
    assert execute(adapter, "submit_search").status == "ambiguous_results"
    backend.results = (wanted, Path(tmp_path.parent / "report.txt"))
    assert adapter.observe().disk_exact_count is None
    assert not adapter.observe().file_exact_match


@pytest.mark.parametrize("name", ["", "..", "C:\\name", "a/b", "CON", "NUL.txt", "test.", "test "])
def test_file_names_cannot_escape_scope_or_alias_device(tmp_path, name):
    adapter, _ = task(tmp_path)
    with pytest.raises(ValueError, match="invalid_windows_name"):
        adapter.set_intent(2, "slot-2", name)
