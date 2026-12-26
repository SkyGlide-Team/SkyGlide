"""Run with the C and D pins on PYTHONPATH, as in the acceptance README."""

import json
from types import SimpleNamespace

from skyglide.bookmarks_rename import RenameApprovalRequest, rename_source
from skyglide.runtime import Refused

from integration.nb20_rename import windows_acceptance
from integration.nb20_rename.shared import supervised_rename


class StoreBackend:
    _window_id = 42

    def __init__(self, path):
        self.path = path
        self.attempts = 0
        self.closed = False
        self.save({"guid": "bar", "children": [
            {"name": "draft", "guid": "subject", "id": "4", "type": "folder",
             "children": [{"guid": "one", "type": "url", "url": "https://example.com/"},
                          {"guid": "two", "type": "folder", "children": []}]},
            {"name": "existing", "guid": "other", "id": "5", "type": "folder", "children": []},
        ]})

    def save(self, bar):
        self.path.write_text(json.dumps({"roots": {"bookmark_bar": bar}}), encoding="utf-8")

    def read(self):
        return SimpleNamespace(bar_selected=True)

    def close(self):
        self.closed = True

    def rename_folder(self, path, old, new, *, approve, cancelled, expected_scope):
        self.attempts += 1
        bar, folder = rename_source(path, old, new)
        assert expected_scope == (bar["guid"], folder["guid"])
        assert not cancelled()
        assert approve(RenameApprovalRequest("native", self._window_id, bar["guid"], folder["guid"], old, new))
        folder["name"] = new
        self.save(bar)


def test_one_dispatch_after_corrected_approval(tmp_path, monkeypatch):
    profile = tmp_path / "Bookmarks"
    native = StoreBackend(profile)
    monkeypatch.setattr(windows_acceptance, "open_bookmarks", lambda _: native)
    result = {}
    windows_acceptance.run(SimpleNamespace(bookmarks=profile, old="draft", new="أرشيف",
                                           conflict="existing", hwnd=42), result)
    assert native.attempts == 1
    assert result["stale_approval"] == "rejected"
    assert result["correction"]["same_ordered_children"]
    assert native.closed


def test_uncertain_outcome_requires_reconciliation(tmp_path, monkeypatch):
    profile = tmp_path / "Bookmarks"
    native = StoreBackend(profile)

    def uncertain(*args, **kwargs):
        raise Refused("rename_unverified")

    monkeypatch.setattr(native, "rename_folder", uncertain)
    with supervised_rename(native, profile) as workflow:
        assert workflow.submit_text(windows_acceptance.command("draft", "أرشيف")) == "submitted"
        pending = windows_acceptance.approval(workflow)
        assert workflow.control.approve(windows_acceptance.identity(pending), approved=True)["accepted"]
        state = windows_acceptance.wait_for(workflow, lambda s: s["status"] == "blocked")
        assert state["requires_reconciliation"]
