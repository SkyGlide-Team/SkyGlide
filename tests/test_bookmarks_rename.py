import json
from types import SimpleNamespace

import pytest

from localdive.a11y.types import Element

from skyglide.bookmarks_rename import rename_folder
from skyglide.runtime import Refused


OLD, NEW = "Source", "أرشيف الفريق"


class ChromeFixture:
    def __init__(self, path):
        self.path = path
        self.folder = {"type": "folder", "name": OLD, "id": "7", "guid": "folder-7",
                       "children": [{"type": "url", "name": "Reference", "id": "8",
                                     "guid": "ref-8", "url": "https://example.com/"}]}
        self.root = {"guid": "bar-1", "children": [self.folder]}
        self.save_store()
        self.phase = "bar"
        self.value = OLD
        self.saved = 0
        self._window_id = 42
        self._source = self
        self._policy = SimpleNamespace(judge=lambda *a, **k: SimpleNamespace(
            forbidden=False, confirmation_required=False))
        self._profile = SimpleNamespace(page=lambda el: el.raw_name == "Address",
                                        bookmarks_bar=lambda el: el.raw_name == "Bookmarks bar",
                                        folder_row=lambda el: el.role == "listitem")

    def save_store(self):
        self.path.write_text(json.dumps({"roots": {"bookmark_bar": self.root}}), encoding="utf8")

    def _current_window(self):
        return SimpleNamespace(box=(0, 0, 200, 200))

    def snapshot(self, **_):
        def element(i, role, name, automation_id="", **kwargs):
            return Element(i, role, name, kwargs.pop("value", None), (0, 0, 10, 10),
                           runtime_id=(i,), document_id=(10,), raw_name=name,
                           automation_id=automation_id, **kwargs)

        elements = [element(1, "textbox", "Address")]
        if self.phase == "bar":
            elements.extend([element(2, "treeitem", "Bookmarks bar", selected=True),
                             element(3, "listitem", OLD),
                             element(4, "button", "More actions for " + OLD, "menuButton")])
        elif self.phase == "menu":
            elements.append(element(5, "menuitem", "Rename"))
        else:
            modal = {"dialog_id": (20,), "dialog_name": "Rename folder"}
            elements.extend([element(6, "textbox", "Name", "input", value=self.value, **modal),
                             element(7, "button", "Save", "saveButton", **modal)])
        return SimpleNamespace(note="", elements=elements)

    def act_on_control(self, window, element, text, before_effect, *, expand=False, expected_field=None):
        before_effect()
        if element.id == 4:
            assert expand
            self.phase = "menu"
        elif element.id == 5:
            self.phase = "dialog"
        elif element.id == 6:
            self.value = text
        else:
            if expected_field.value != self.value:
                return False
            self.saved += 1
            self.folder["name"] = self.value
            self.save_store()
        return True


@pytest.mark.parametrize("case,error", [
    ("denied", "approval_required"),
    ("conflict_while_approving", "duplicate_name"),
    ("cancelled_while_approving", "cancelled"),
    ("field_changed_while_approving", "target_missing"),
])
def test_rename_does_not_commit_an_invalidated_save(tmp_path, case, error):
    backend = ChromeFixture(tmp_path / "Bookmarks")
    stopped = False

    def approve(request):
        nonlocal stopped
        assert request.old_name == OLD and request.new_name == NEW
        assert request.folder_guid == backend.folder["guid"]
        if case == "conflict_while_approving":
            backend.root["children"].append({"type": "folder", "name": NEW})
            backend.save_store()
        elif case == "cancelled_while_approving":
            stopped = True
        elif case == "field_changed_while_approving":
            backend.value = "Unapproved"
        return case != "denied"

    with pytest.raises(Refused, match=error):
        rename_folder(backend, backend.path, OLD, NEW, approve=approve, cancelled=lambda: stopped)
    assert backend.saved == 0
    assert backend.folder["name"] == OLD
