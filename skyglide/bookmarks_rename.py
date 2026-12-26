"""Supervised rename in a host-bound Windows Chrome Bookmarks bar."""

from dataclasses import dataclass
import json
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

from .runtime import Refused


@dataclass(frozen=True)
class RenameApprovalRequest:
    action_id: str
    window_id: int
    parent_guid: str
    folder_guid: str
    old_name: str
    new_name: str


def _unique(items, predicate):
    found = [item for item in items if predicate(item)]
    if len(found) != 1:
        raise Refused("target_missing")
    return found[0]


def _bar(path):
    try:
        bar = json.loads(path.read_bytes())["roots"]["bookmark_bar"]
        if not isinstance(bar["guid"], str) or not bar["guid"] or not isinstance(bar["children"], list):
            raise ValueError("invalid_bar")
        return bar
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise Refused("bookmark_store_unavailable") from exc


def _folders(bar, name):
    return [node for node in bar["children"]
            if node.get("type") == "folder" and node.get("name") == name]


def _same_folder(before, after):
    return all(before[key] == after.get(key) for key in ("id", "guid", "children"))


def rename_source(bookmarks_file, old_name, new_name):
    """Read the unique candidate and reject a destination collision locally."""
    bar = _bar(Path(bookmarks_file))
    if _folders(bar, new_name):
        raise Refused("duplicate_name")
    folder = _unique(_folders(bar, old_name), lambda node: True)
    if not folder.get("id") or not folder.get("guid") or not isinstance(folder.get("children"), list):
        raise Refused("bookmark_store_unavailable")
    return bar, folder


def rename_folder(backend, bookmarks_file: Path, old_name: str, new_name: str, *,
                  approve, cancelled=lambda: False, expected_scope=None):
    """Execute one local task. The trusted host binds the profile file to the HWND.

    Hold exclusive access to the approved window for the duration of this call.
    The approval callback receives a single-use request with the exact old and
    new names. On an uncertain post-save result, reconcile before trying again.
    """
    if (not all(isinstance(s, str) and s.strip() and len(s) <= 512
                and not any(ord(ch) < 32 for ch in s) for s in (old_name, new_name))
            or old_name == new_name):
        raise ValueError("invalid_rename_names")
    path = Path(bookmarks_file)
    if not path.is_absolute() or path.name != "Bookmarks":
        raise ValueError("expected_host_bound_bookmarks_file")

    def check_cancel():
        if cancelled():
            raise Refused("cancelled")

    original, folder = rename_source(path, old_name, new_name)
    if expected_scope is not None and expected_scope != (original["guid"], folder["guid"]):
        raise Refused("bookmark_scope_changed")
    request = RenameApprovalRequest(uuid4().hex, backend._window_id, original["guid"],
                                    folder["guid"], old_name, new_name)

    def check_source():
        bar = _bar(path)
        if _folders(bar, new_name):
            raise Refused("duplicate_name")
        current = _unique(_folders(bar, old_name), lambda node: True)
        if bar["guid"] != original["guid"] or not _same_folder(folder, current):
            raise Refused("bookmark_scope_changed")

    def read():
        window = backend._current_window()
        snapshot = backend._source.snapshot(max_elements=256, window=window)
        if snapshot.note or backend._current_window().box != window.box:
            raise Refused("unverified")
        visible = [e for e in snapshot.elements if e.visible]
        _unique(visible, backend._profile.page)
        elements = [e for e in visible if e.document_id]
        document = _unique({e.document_id for e in elements}, lambda _: True)
        return window, document, elements

    def wait_for(find, timeout=3):
        deadline = monotonic() + timeout
        while True:
            check_cancel()
            window, scope, elements = read()
            if scope != document:
                raise Refused("bookmark_scope_changed")
            try:
                return window, find(elements)
            except Refused as exc:
                if str(exc) != "target_missing" or monotonic() >= deadline:
                    raise
                sleep(.08)

    def control(items, role, name, automation_id=None):
        return _unique(items, lambda e: e.role == role and e.raw_name == name
                       and (automation_id is None or e.automation_id == automation_id)
                       and e.enabled and e.runtime_id and not e.closes_window)

    def act(window, target, text=None, *, commit=check_cancel, field=None, expand=False):
        decision = backend._policy.judge("press" if text is None else "type",
                                         name=target.name, role=target.role,
                                         text=text or "", window=window)
        if decision.forbidden or (decision.confirmation_required and field is None):
            raise Refused("policy_denied")

        def before_effect():
            if backend._current_window().box != window.box:
                raise Refused("target_missing")
            commit()

        options = {"expected_field": field} if field is not None else {}
        if not backend._source.act_on_control(window, target, text, before_effect, expand=expand, **options):
            raise Refused("target_missing")

    check_cancel()
    window, document, elements = read()
    bar = _unique(elements, backend._profile.bookmarks_bar)
    if bar.selected is not True:
        raise Refused("policy_denied")
    _unique(elements, lambda e: backend._profile.folder_row(e) and e.raw_name == old_name)
    act(window, control(elements, "button", f"More actions for {old_name}", "menuButton"), expand=True)
    window, target = wait_for(lambda items: control(items, "menuitem", "Rename"))
    act(window, target)

    def dialog(items):
        items = [e for e in items if e.dialog_id and e.dialog_name == "Rename folder"]
        field = control(items, "textbox", "Name", "input")
        save = control(items, "button", "Save", "saveButton")
        if field.dialog_id != save.dialog_id:
            raise Refused("target_missing")
        return field, save

    window, (field, save) = wait_for(dialog)
    if field.value != old_name:
        raise Refused("bookmark_scope_changed")
    act(window, field, new_name)
    window, (typed, live_save) = wait_for(dialog)
    if (typed.runtime_id, live_save.runtime_id, typed.value) != (field.runtime_id, save.runtime_id, new_name):
        raise Refused("unverified")
    check_source()
    check_cancel()
    if approve(request) is not True:
        raise Refused("approval_required")

    def authorize_commit():
        check_source()
        check_cancel()

    act(window, live_save, commit=authorize_commit, field=typed)
    deadline = monotonic() + 5
    while True:
        try:
            current = _bar(path)
        except Refused:
            current = None  # Chrome can replace the file while persisting.
        if current is not None:
            matches = _folders(current, new_name)
            if (current["guid"] == request.parent_guid and len(matches) == 1
                    and not _folders(current, old_name) and _same_folder(folder, matches[0])):
                return request
        if monotonic() >= deadline:
            raise Refused("rename_unverified")
        sleep(.1)
