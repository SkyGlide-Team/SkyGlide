"""Native File Explorer controls and Shell view evidence for Track A."""

from dataclasses import dataclass
from pathlib import Path
from sys import platform
from typing import Callable

from localdive.a11y.uia import UiaSource

from .explorer import ExplorerAdapter, ExplorerView, OPERATIONS
from .runtime import Refused


@dataclass(frozen=True)
class _Selector:
    class_name: str
    control_type: int
    automation_id: str | None = None
    parent_id: str | None = None
    parent_class: str | None = None
    names: tuple[str, ...] = ()
    focused: bool = False


_SELECTORS = {
    "files_new_menu": _Selector("AppBarButton", 50000, parent_id="FileExplorerCommandBar",
                                names=("New", "\u062c\u062f\u064a\u062f")),
    "files_new_folder": _Selector("MenuFlyoutItem", 50011, parent_class="MenuFlyout",
                                  names=("Folder", "\u0645\u062c\u0644\u062f")),
    "files_folder_name": _Selector("UIRenameTextElement", 50004, parent_class="UIItemsView",
                                   focused=True),
    "search_input": _Selector("TextBox", 50004, "TextBox", "FileExplorerSearchBox",
                              "AutoSuggestBox"),
}


class _WindowsExplorer(UiaSource):
    def __init__(self, hwnd: int, root: Path):
        from localdive.perception.win32 import Win32Windows

        windows = Win32Windows()
        window = next((item for item in windows.windows() if item.id == hwnd), None)
        if window is None or not window.pid:
            raise Refused("target_missing")
        self._hwnd, self._pid, self._root = hwnd, window.pid, root
        self._search_control = None
        self._keyboard = None
        super().__init__(windows)
        try:
            if not self.read(None).in_directory:
                raise Refused("wrong_explorer_directory")
        except BaseException:
            self.close()
            raise

    def _window(self):
        from localdive.perception.win32 import _class_name

        window = next((item for item in self._windows.windows() if item.id == self._hwnd
                       and item.pid == self._pid), None)
        if window is None:
            raise Refused("target_missing")
        if (window.elevated or not window.focused
                or self._windows.program(window.pid).casefold() != "explorer.exe"
                or _class_name(window.id) != "CabinetWClass"):
            raise Refused("explorer_window_not_in_foreground")
        return window

    def _call(self, func, *args):
        if self._worker is None:
            raise Refused("source_closed")
        from comtypes import COMError

        try:
            return self._worker.submit(func, *args).result()
        except (COMError, AttributeError, TypeError, ValueError) as exc:
            # Native Explorer can replace a tab or UIA node while it is being read.
            raise Refused("native_explorer_state_unavailable") from exc

    def _shell(self):
        from comtypes.client import CreateObject

        windows = CreateObject("Shell.Application", dynamic=True).Windows()
        matches = [windows.Item(i) for i in range(windows.Count)]
        matches = [view for view in matches if view is not None and int(view.HWND) == self._hwnd]
        if len(matches) != 1:
            raise Refused("ambiguous_explorer_view")
        return matches[0]

    def _nodes(self, root):
        automation, defn = self._automation, self._definitions
        walker = automation.ControlViewWalker
        found = {}
        for control_id, rules in _SELECTORS.items():
            condition = automation.CreatePropertyCondition(defn.UIA_ClassNamePropertyId, rules.class_name)
            matches = root.FindAll(defn.TreeScope_Descendants, condition)
            if matches.Length > 32:
                continue
            candidates = []
            for index in range(matches.Length):
                node = matches.GetElement(index)
                if (node.CurrentProcessId != self._pid or node.CurrentControlType != rules.control_type
                        or node.CurrentIsOffscreen or not node.CurrentIsEnabled
                        or (rules.names and node.CurrentName not in rules.names)
                        or (rules.focused and not node.CurrentHasKeyboardFocus)
                        or (rules.automation_id and node.CurrentAutomationId != rules.automation_id)):
                    continue
                parent = walker.GetParentElement(node)
                if (not parent or (rules.parent_id and parent.CurrentAutomationId != rules.parent_id)
                        or (rules.parent_class and parent.CurrentClassName != rules.parent_class)):
                    continue
                if node.GetRuntimeId():
                    candidates.append(node)
            if len(candidates) == 1:
                found[control_id] = candidates[0]
        return found

    def _read_value(self, node):
        if node is None:
            return None
        pattern = self._pattern(node, "Value")
        return pattern.CurrentValue if pattern is not None else None

    def _pattern(self, node, name):
        defn = self._definitions
        pattern = node.GetCurrentPattern(getattr(defn, f"UIA_{name}PatternId"))
        return pattern.QueryInterface(getattr(defn, f"IUIAutomation{name}Pattern")) if pattern else None

    def _read_native(self, query: str | None):
        window = self._window()
        root = self._automation.ElementFromHandle(window.id)
        nodes = self._nodes(root)
        controls = {key: tuple(node.GetRuntimeId()) for key, node in nodes.items()}
        x, y, width, height = window.box
        boxes = {}
        for key, node in nodes.items():
            rect = node.CurrentBoundingRectangle
            box = (max(0, rect.left - x), max(0, rect.top - y),
                   min(width, rect.right - x), min(height, rect.bottom - y))
            if box[0] < box[2] and box[1] < box[3]:
                boxes[key] = box
        shell = self._shell()
        folder = shell.Document.Folder
        in_directory = Path(folder.Self.Path) == self._root
        search = nodes.get("search_input")
        entered = self._read_value(search)
        results = None
        if (not in_directory and not shell.LocationURL and query and entered == query
                and self._search_control and controls.get("search_input") == self._search_control
                and folder.Self.ExtendedProperty("System.ParsingPath") == query):
            items = folder.Items()
            if items.Count <= 512:
                results = tuple(Path(items.Item(i).Path) for i in range(items.Count))
        if self._window().box != window.box:
            raise Refused("native_window_moved")
        return ExplorerView(
            in_directory, controls, self._read_value(nodes.get("files_folder_name")), entered,
            bool(search is not None and search.CurrentHasKeyboardFocus), results, (width, height), boxes,
        )

    def read(self, query: str | None) -> ExplorerView:
        return self._call(self._read_native, query)

    def _perform_native(self, operation, identity, text, query, commit):
        view = self._read_native(query)
        key = OPERATIONS[operation].target
        if view.controls.get(key) != identity or not (view.in_directory or view.results is not None):
            raise Refused("native_scope_changed")
        root = self._automation.ElementFromHandle(self._hwnd)
        node = self._nodes(root).get(key)
        if node is None or tuple(node.GetRuntimeId()) != identity:
            raise Refused("native_target_changed")
        if operation in {"open_new_menu", "choose_new_folder"}:
            pattern = self._pattern(node, "Invoke")
            effect = pattern.Invoke if pattern is not None else None
        elif operation == "focus_search":
            effect = node.SetFocus
        elif operation in {"type_filename", "fill_folder_name"}:
            pattern = self._pattern(node, "Value")
            effect = (lambda: pattern.SetValue(text)) if pattern is not None and not pattern.CurrentIsReadOnly else None
        else:
            if not node.CurrentHasKeyboardFocus:
                raise Refused("native_focus_changed")
            expected = text if operation == "confirm_folder_name" else query
            if self._read_value(node) != expected:
                raise Refused("native_text_changed")
            if self._keyboard is None:
                from localdive.actions.input import make_backend

                self._keyboard = make_backend()
            effect = self._enter
        if effect is None:
            raise Refused("uia_pattern_unavailable")
        if operation in {"choose_new_folder", "confirm_folder_name"}:
            if Path(self._shell().Document.Folder.Self.Path) != self._root:
                raise Refused("native_scope_changed")
        self._window()
        commit()
        effect()
        if operation == "type_filename":
            self._search_control = identity

    def _enter(self):
        try:
            self._keyboard.key_down("enter")
        finally:
            self._keyboard.key_up("enter")

    def perform(self, operation: str, identity: tuple[int, ...], text: str | None, query: str | None,
                commit: Callable[[], None]) -> None:
        self._call(self._perform_native, operation, identity, text, query, commit)


def open_explorer(window_id: int, root: Path, scope_id: str, skill: str,
                  *, session_id: str | None = None) -> ExplorerAdapter:
    """Open a user-selected foreground Explorer window in an approved directory."""
    if platform != "win32":
        raise OSError("windows_explorer_required")
    backend = _WindowsExplorer(window_id, Path(root).absolute())
    try:
        return ExplorerAdapter(backend, Path(root), scope_id, skill, session_id=session_id)
    except BaseException:
        backend.close()
        raise
