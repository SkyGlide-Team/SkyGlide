"""Local host interface for the two scoped Windows File Explorer skills."""

from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath
from stat import FILE_ATTRIBUTE_REPARSE_POINT, S_ISDIR, S_ISREG
from threading import Lock, RLock
from time import monotonic, sleep
from typing import Callable, Protocol
from uuid import uuid4
import os

from .runtime import Refused


Box = tuple[int, int, int, int]


@dataclass(frozen=True)
class Operation:
    target: str
    role: str
    effect: str
    approval: bool = False


OPERATIONS = {
    "open_new_menu": Operation("files_new_menu", "button", "new_folder_option_visible"),
    "choose_new_folder": Operation("files_new_folder", "menuitem", "folder_partially_created", True),
    "fill_folder_name": Operation("files_folder_name", "textbox", "folder_name_entered"),
    "confirm_folder_name": Operation("files_folder_name", "textbox", "folder_exact_name", True),
    "focus_search": Operation("search_input", "textbox", "search_focused"),
    "type_filename": Operation("search_input", "textbox", "search_query_entered"),
    "submit_search": Operation("search_input", "textbox", "search_submitted"),
}
_CREATE = frozenset({"open_new_menu", "choose_new_folder", "fill_folder_name", "confirm_folder_name"})


@dataclass(frozen=True)
class ExplorerView:
    in_directory: bool
    controls: dict[str, tuple[int, ...]] = field(default_factory=dict)
    editor_text: str | None = None
    query: str | None = None
    search_focused: bool = False
    results: tuple[Path, ...] | None = None
    size: tuple[int, int] | None = None
    boxes: dict[str, Box] = field(default_factory=dict)


class ExplorerBackend(Protocol):
    def read(self, query: str | None) -> ExplorerView: ...

    def perform(self, operation: str, identity: tuple[int, ...], text: str | None,
                query: str | None, commit: Callable[[], None]) -> None: ...

    def close(self) -> None: ...


@dataclass(frozen=True)
class ExplorerAction:
    action_id: str
    session_id: str
    revision: int
    operation: str
    target: str
    slot_ref: str


@dataclass(frozen=True)
class ExplorerApproval:
    action: ExplorerAction
    approved: bool


@dataclass(frozen=True)
class ExplorerObservation:
    scope_id: str
    revision: int
    controls: tuple[str, ...]
    in_directory: bool
    duplicate_name: bool
    name_entered: bool
    search_focused: bool
    search_query_entered: bool
    search_result_count: int | None
    search_exact_count: int | None
    disk_exact_count: int | None
    file_exact_match: bool
    folder_state: str
    artifact_present: bool | None
    folder_exact_count: int | None
    artifact_slot_ref: str | None
    new_directory_count: int | None
    stopped: bool


@dataclass(frozen=True)
class ExplorerResult:
    action: ExplorerAction
    status: str
    dispatched: bool
    observed: ExplorerObservation
    effect_verified: bool = False
    snapshot: "ExplorerSnapshot | None" = field(default=None, repr=False)


@dataclass(frozen=True)
class ExplorerProof:
    stage: str
    path: Path = field(repr=False)
    identity: tuple[int, int]
    name_slot: str | None = None


@dataclass(frozen=True)
class ExplorerSnapshot:
    observed: ExplorerObservation
    size: tuple[int, int] | None
    targets: dict[str, tuple[tuple[int, ...], Box]] = field(repr=False)
    scoped_view: bool = False
    proof: ExplorerProof | None = field(default=None, repr=False)
    slot_ref: str | None = None


def _name(value: str) -> str:
    if not isinstance(value, str) or not value or value[-1] in ". ":
        raise ValueError("invalid_windows_name")
    if (any(ord(char) < 32 or char in '<>:"/\\|?*' for char in value)
            or PureWindowsPath(value).is_reserved()
            or len(value.encode("utf-16-le")) > 510):
        raise ValueError("invalid_windows_name")
    return value


def _reparse(item: os.stat_result) -> bool:
    return bool(getattr(item, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT)


def _directory(path: Path) -> tuple[int, int]:
    info = path.lstat()
    if not S_ISDIR(info.st_mode) or _reparse(info) or not info.st_ino:
        raise Refused("scope_unavailable")
    return info.st_dev, info.st_ino


def _within(path: Path, root: Path, *, allow_directory: bool = False) -> bool:
    """Check a real path under the approved root without crossing reparse points."""
    if not path.is_absolute() or not path.is_relative_to(root) or ".." in path.parts:
        return False
    try:
        info = path.lstat()
        valid_type = S_ISREG(info.st_mode) or (allow_directory and S_ISDIR(info.st_mode))
        if not valid_type or _reparse(info):
            return False
        for parent in path.parents:
            if parent == root:
                return True
            _directory(parent)
    except (OSError, Refused):
        return False
    return False


class ExplorerAdapter:
    """A task scoped to one approved Explorer window, directory and local slot.

    The host owns the literal and the local approval channel. Only the slot and
    scope references cross the planner boundary. Wire validation belongs to C/D.
    """

    def __init__(self, backend: ExplorerBackend, root: Path, scope_id: str, skill: str,
                 *, session_id: str | None = None, settle_timeout: float = 4):
        if skill not in {"files.create_folder", "files.find_file"} or not scope_id:
            raise ValueError("invalid_explorer_scope")
        self.root = root.absolute()
        for directory in (self.root, *self.root.parents):
            _directory(directory)
        self._root_identity = _directory(self.root)
        self._backend = backend
        self.scope_id = scope_id
        self.skill = skill
        self.session_id = session_id or uuid4().hex
        self._timeout = settle_timeout
        self._state = Lock()
        self._io = RLock()
        self._revision = -1
        self._slot_ref = None
        self._value = None
        self._stopped = False
        self._issued = None
        self._create_before = None
        self._rename_dispatched = False
        self._artifact = None
        self._confirmed = None
        self._last_editor_write = None
        self._rename_editor = None
        self._query = None

    def set_intent(self, revision: int, slot_ref: str, value: str):
        value = _name(value)
        with self._state:
            if self._stopped or revision <= self._revision or not slot_ref:
                raise Refused("stale_intent")
            self._revision, self._slot_ref, self._value = revision, slot_ref, value
            self._issued = None

    def stop(self):
        with self._state:
            self._stopped = True
            self._issued = None

    def close(self):
        self.stop()
        with self._io:
            self._backend.close()

    def _assert_root(self):
        for parent in self.root.parents:
            _directory(parent)
        if _directory(self.root) != self._root_identity:
            raise Refused("scope_changed")

    def _entries(self) -> dict[str, tuple[int, int] | None]:
        self._assert_root()
        entries = {}
        for path in self.root.iterdir():
            info = path.lstat()
            identity = None
            if S_ISDIR(info.st_mode) and not _reparse(info) and info.st_ino:
                identity = info.st_dev, info.st_ino
            entries[path.name] = identity
        self._assert_root()
        return entries

    def _files(self, name: str) -> set[Path]:
        self._assert_root()
        found = set()
        deadline = monotonic() + self._timeout

        def scan_error(exc):
            raise exc

        for directory, subdirs, files in os.walk(self.root, onerror=scan_error):
            if monotonic() > deadline:
                raise Refused("search_scope_too_large")
            path = Path(directory)
            subdirs[:] = [item for item in subdirs if not _reparse((path / item).lstat())
                         and not (path / item).is_symlink()]
            for item in files:
                if item == name and _within(path / item, self.root):
                    found.add(path / item)
        self._assert_root()
        return found

    @staticmethod
    def _collision(entries, name: str) -> bool:
        folded = name.casefold()
        return any(existing.casefold() == folded for existing in entries)

    def _read(self) -> ExplorerView:
        self._assert_root()
        return self._backend.read(self._query)

    def _snapshot(self, view: ExplorerView) -> ExplorerSnapshot:
        with self._state:
            revision, name, stopped = self._revision, self._value, self._stopped
            slot_ref = self._slot_ref
        duplicate = name_entered = exact = query_entered = False
        visible_count = exact_count = disk_count = present = folder_count = new_count = artifact_slot = None
        folder_state = "none"
        proof = None
        try:
            if name is not None and self.skill == "files.create_folder":
                entries = self._entries()
                if self._create_before is not None:
                    new = [(entry, identity) for entry, identity in entries.items()
                           if entry not in self._create_before and identity is not None]
                    new_count = len(new)
                    if (self._artifact is None and len(new) == 1 and self._rename_editor is not None
                            and view.editor_text == new[0][0]):
                        self._artifact = new[0][1]
                owned = [entry for entry, identity in entries.items()
                         if self._artifact is not None and identity == self._artifact]
                present = bool(owned) if self._artifact is not None else None
                folder_count = int(name in entries and entries[name] is not None)
                duplicate = self._collision(entries, name) and name not in owned
                if len(owned) == 1:
                    # The editor can settle while focus is moving away. Use the
                    # identity on disk to reconcile any name actually persisted.
                    if self._last_editor_write is not None and self._last_editor_write[0] == owned[0]:
                        self._confirmed = self._last_editor_write
                    confirmed = self._confirmed is not None and self._confirmed[0] == owned[0]
                    artifact_slot = self._confirmed[1] if confirmed else None
                    folder_state = "exact" if owned[0] == name else "renamed" if confirmed else "partial"
                    stage = "folder_final" if confirmed else "created_pending_name"
                    proof = ExplorerProof(stage, self.root / owned[0], self._artifact, artifact_slot)
                elif self._create_before is not None:
                    folder_state = "unknown"
                name_entered = (view.editor_text == name and self._rename_editor is not None
                                and view.controls.get("files_folder_name") == self._rename_editor)
            elif name is not None:
                query_entered = view.query == name and self._query == name
                if query_entered and view.results is not None:
                    visible_count = len(view.results)
                    hits = [path for path in view.results if path.name == name]
                    exact_count = len(hits)
                    if all(_within(path, self.root, allow_directory=True) for path in view.results):
                        files = self._files(name)
                        disk_count = len(files)
                        exact = exact_count == 1 and disk_count == 1 and hits[0] in files
                        if exact:
                            info = hits[0].lstat()
                            if S_ISREG(info.st_mode) and not _reparse(info) and info.st_ino:
                                proof = ExplorerProof("search_verified", hits[0],
                                                      (info.st_dev, info.st_ino), slot_ref)
                            else:
                                exact = False
        except (OSError, Refused):
            folder_state = "unknown" if self._create_before is not None else folder_state
            exact = False
            proof = None
        observed = ExplorerObservation(
            self.scope_id, revision, tuple(sorted(view.controls)), view.in_directory, duplicate,
            name_entered, view.search_focused, query_entered, visible_count, exact_count,
            disk_count, exact, folder_state, present, folder_count, artifact_slot, new_count, stopped,
        )
        scoped = view.in_directory or view.results is not None
        return ExplorerSnapshot(observed, view.size, {
            key: (view.controls[key], box) for key, box in view.boxes.items()
            if scoped and key in view.controls
        }, scoped, proof, slot_ref)

    def observe(self) -> ExplorerObservation:
        return self.capture().observed

    def capture(self) -> ExplorerSnapshot:
        with self._io:
            return self._snapshot(self._read_or_empty())

    def _read_or_empty(self) -> ExplorerView:
        try:
            return self._read()
        except (OSError, Refused):
            return ExplorerView(False)

    def propose(self, operation: str) -> ExplorerAction:
        with self._state:
            if self._stopped or self._slot_ref is None:
                raise Refused("no_current_intent")
            if operation not in OPERATIONS or ((operation in _CREATE) !=
                                                 (self.skill == "files.create_folder")):
                raise Refused("unsupported_operation")
            self._issued = ExplorerAction(uuid4().hex, self.session_id, self._revision,
                                          operation, OPERATIONS[operation].target, self._slot_ref)
            return self._issued

    def execute(self, action: ExplorerAction, approval: ExplorerApproval | None = None, *,
                grounded_target: tuple[tuple[int, ...], Box] | None = None,
                before_commit: Callable[[], None] | None = None,
                on_commit: Callable[[], None] | None = None) -> ExplorerResult:
        with self._io:
            dispatched = False
            operation = OPERATIONS.get(action.operation)
            before = self._read_or_empty()
            snapshot = self._snapshot(before)
            observed = snapshot.observed

            def result(status: str, verified: bool = False) -> ExplorerResult:
                return ExplorerResult(action, status, dispatched, observed, verified, snapshot)

            with self._state:
                if self._stopped:
                    return result("stopped")
                if action != self._issued or operation is None:
                    return result("stale_action")
                self._issued = None
                if operation.approval and approval != ExplorerApproval(action, True):
                    return result("approval_required")
                value = self._value
            assert value is not None
            op = action.operation
            target = before.controls.get(operation.target)
            if grounded_target is not None and (target, before.boxes.get(operation.target)) != grounded_target:
                return result("target_unavailable")
            if op == "submit_search" and observed.file_exact_match:
                return result("verified", True)
            if op == "submit_search" and max(observed.search_exact_count or 0,
                                              observed.disk_exact_count or 0) > 1:
                return result("ambiguous_results")
            if not target or not self._allowed(op, before, observed, target):
                return result("duplicate_name" if observed.duplicate_name else "target_unavailable")

            def commit():
                nonlocal dispatched
                with self._state:
                    if self._stopped or self._revision != action.revision:
                        raise Refused("intent_changed_before_dispatch")
                    self._assert_root()
                    if operation.approval:
                        entries = self._entries()
                        if self._collision(entries, value):
                            raise Refused("duplicate_name")
                        if op == "confirm_folder_name" and (
                            self._artifact is None or self._artifact not in entries.values()
                        ):
                            raise Refused("artifact_missing")
                    if before_commit is not None:
                        before_commit()
                    if op == "choose_new_folder":
                        self._create_before = entries
                    if op == "confirm_folder_name":
                        self._rename_dispatched = True
                    if op == "type_filename":
                        self._query = value
                    if op == "fill_folder_name":
                        self._last_editor_write = value, action.slot_ref
                    dispatched = True
                    if on_commit is not None:
                        on_commit()

            error = None
            try:
                text = value if op in {"type_filename", "fill_folder_name", "confirm_folder_name"} else None
                self._backend.perform(op, target, text, self._query, commit)
            except Refused as exc:
                error = str(exc)
            except OSError:
                error = "native_explorer_state_unavailable"
            if not dispatched:
                snapshot = self._snapshot(self._read_or_empty())
                observed = snapshot.observed
                return result("stopped" if observed.stopped else error or "not_dispatched")
            deadline = monotonic() + self._timeout
            while True:
                after = self._read_or_empty()
                if op == "choose_new_folder" and after.in_directory:
                    editor = after.controls.get("files_folder_name")
                    # Bind the fresh editor before attributing the new disk entry.
                    if editor is not None and editor != before.controls.get("files_folder_name"):
                        self._rename_editor = editor
                if op == "confirm_folder_name" and "files_folder_name" not in after.controls:
                    try:
                        if self._entries().get(value) == self._artifact:
                            self._confirmed = value, action.slot_ref
                    except (OSError, Refused):
                        pass
                snapshot = self._snapshot(after)
                observed = snapshot.observed
                if observed.revision != action.revision:
                    pending = ((op == "choose_new_folder" and observed.folder_state == "unknown")
                               or (op == "confirm_folder_name" and observed.artifact_slot_ref is None))
                    if pending and monotonic() < deadline:
                        sleep(0.08)
                        continue
                    return result("intent_changed_after_dispatch")
                verified = self._effect(op, observed)
                if verified:
                    # Explorer can echo the query in the old directory before
                    # switching to its results view. Give that read-only change
                    # time to settle so the wire observation includes its proof.
                    if (op == "type_filename" and not observed.stopped
                            and not observed.file_exact_match
                            and (observed.search_exact_count or 0) <= 1
                            and (observed.disk_exact_count or 0) <= 1
                            and monotonic() < deadline):
                        sleep(0.08)
                        continue
                    return result("stopped_with_effect" if observed.stopped else "verified", True)
                if monotonic() >= deadline:
                    return result("stopped_after_dispatch" if observed.stopped else "unverified")
                sleep(0.08)

    def _allowed(self, op, view, observation, target):
        if op in _CREATE:
            if not view.in_directory or observation.duplicate_name:
                return False
            if op in {"open_new_menu", "choose_new_folder"}:
                return self._create_before is None and "files_folder_name" not in view.controls
            if target != self._rename_editor or observation.folder_state != "partial":
                return False
            if self._rename_dispatched:
                return False
            return op == "fill_folder_name" or observation.name_entered
        if op == "focus_search":
            return view.in_directory or view.results is not None
        if op == "type_filename":
            return view.search_focused and (view.in_directory or view.results is not None)
        return view.search_focused and observation.search_query_entered

    @staticmethod
    def _effect(op: str, observed: ExplorerObservation) -> bool:
        if op == "open_new_menu":
            return "files_new_folder" in observed.controls
        if op == "choose_new_folder":
            return observed.folder_state in {"partial", "exact"}
        if op == "fill_folder_name":
            return observed.name_entered
        if op == "confirm_folder_name":
            return observed.folder_state == "exact" and observed.artifact_slot_ref is not None
        if op == "focus_search":
            return observed.search_focused
        if op == "type_filename":
            # A verified result can be present on the same observation. If
            # search is still loading, C can observe again or submit explicitly.
            return observed.search_query_entered
        return observed.file_exact_match
