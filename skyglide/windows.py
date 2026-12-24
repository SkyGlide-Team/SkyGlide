"""Windows Track A backend, using the pinned Localdive UI Automation source."""

from dataclasses import dataclass
from sys import platform
from typing import Callable

from localdive.a11y.types import Element
from localdive.a11y.uia import UiaSource
from localdive.safety.policy import SafetyPolicy

from .runtime import BookmarkView, Control, Refused
from .skyglide_contracts import ROLES


@dataclass(frozen=True)
class BookmarkProfile:
    """App-specific UIA selectors supplied by the local host after testing the app."""

    program: str
    page: Callable[[Element], bool]
    bookmarks_bar: Callable[[Element], bool]
    controls: dict[str, Callable[[Element], bool]]
    folder_row: Callable[[Element], bool]
    modal_bookmarks: bool = False
    expand_organize: bool = False


CHROME_BOOKMARKS = BookmarkProfile(
    program="chrome.exe",
    page=lambda el: (
        el.role == "textbox" and not el.focused and el.class_name == "OmniboxViewViews"
        and el.automation_id == "view_1012"
        and el.value in {"chrome://bookmarks", "chrome://bookmarks/"}
    ),
    bookmarks_bar=lambda el: (
        bool(el.document_id) and el.role == "treeitem"
        and el.automation_id == "container" and el.raw_name == "Bookmarks bar"
    ),
    controls={
        "organize": lambda el: el.automation_id == "menuButton" and el.raw_name == "Organize",
        "add_folder": lambda el: el.class_name == "dropdown-item" and el.raw_name == "Add new folder",
        "name_input": lambda el: el.automation_id == "input" and el.raw_name == "Name",
        "save": lambda el: el.automation_id == "saveButton" and el.raw_name == "Save",
    },
    folder_row=lambda el: (
        el.role == "listitem" and el.automation_id.startswith("bookmark_")
        and el.automation_id.removeprefix("bookmark_").isdigit()
    ),
    modal_bookmarks=True,
    expand_organize=True,
)


@dataclass
class _FolderFlow:
    document: tuple[int, ...]
    folder_names: tuple[str, ...]
    menu: tuple[int, ...] = ()
    opening_dialog: bool = False
    dialog: tuple[tuple[int, ...], tuple[int, ...]] | None = None


class WindowsBookmarks:
    """Bind to a user-selected HWND and process on the local Windows desktop."""

    def __init__(self, hwnd: int, profile: BookmarkProfile):
        if platform != "win32":
            raise OSError("Windows UI Automation is required")
        from localdive.perception.win32 import Win32Windows

        self._windows = Win32Windows()
        self._hwnd = hwnd
        self._profile = profile
        self._controls = dict(profile.controls)
        if self._controls.keys() != {"organize", "add_folder", "name_input", "save"}:
            raise ValueError("invalid_folder_profile")
        self._policy = SafetyPolicy()
        self._flow: _FolderFlow | None = None
        window = next((item for item in self._windows.windows() if item.id == hwnd), None)
        if window is None or not window.pid:
            raise Refused("target_missing")
        self._pid = window.pid
        self._current_window()
        self._source = UiaSource(self._windows, bind_controls=True)

    def close(self):
        self._source.close()

    def _current_window(self):
        window = next(
            (item for item in self._windows.windows()
             if item.id == self._hwnd and item.pid == self._pid),
            None,
        )
        if window is None:
            raise Refused("target_missing")
        if (not window.focused or window.elevated
                or self._windows.program(window.pid) != self._profile.program.lower()):
            raise Refused("policy_denied")
        if self._policy.judge("press", window=window).forbidden:
            raise Refused("policy_denied")
        return window

    def read(self):
        _, view, _ = self._read()
        return view

    def _read(self):
        window = self._current_window()
        snapshot = self._source.snapshot(max_elements=256, window=window)
        if snapshot.note:
            raise Refused("unverified")
        if self._current_window().box != window.box:
            raise Refused("target_missing")
        elements = [element for element in snapshot.elements if element.visible]
        if sum(map(self._profile.page, elements)) != 1:
            self._flow = None
            raise Refused("policy_denied")
        if self._profile.modal_bookmarks:
            elements = [element for element in elements if element.document_id]
            documents = {element.document_id for element in elements}
            if len(documents) > 1:
                self._flow = None
                raise Refused("unverified")
        x, y, width, height = window.box
        matched = {}
        controls = {}
        for control_id, selector in self._controls.items():
            candidates = [
                element for element in elements if element.role == ROLES[control_id]
                and selector(element)
            ]
            if len(candidates) != 1 or not candidates[0].runtime_id:
                continue
            element = candidates[0]
            left, top, w, h = element.box
            box = (max(0, left - x), max(0, top - y),
                   min(width, left - x + w), min(height, top - y + h))
            if box[0] >= box[2] or box[1] >= box[3] or element.closes_window:
                continue
            matched[control_id] = element
            controls[control_id] = Control(element.runtime_id, box, element.enabled, element.value)
        if len({item.identity for item in controls.values()}) != len(controls):
            raise Refused("unverified")
        bars = [element for element in elements if self._profile.bookmarks_bar(element)]
        bar_selected = len(bars) == 1 and bars[0].selected is True
        folders = tuple(element.raw_name for element in elements
                        if element.raw_name is not None and self._profile.folder_row(element))
        menu_from_bar = False
        if self._profile.modal_bookmarks:
            document = next(iter(documents), ())
            folders, menu_from_bar = self._scope_chrome_modal(
                document, controls, matched, folders,
            )
        view = BookmarkView((width, height), controls, bar_selected, folders, menu_from_bar)
        return window, view, matched

    def _scope_chrome_modal(self, document, controls, matched, folders):
        # Chrome removes the bookmarks tree from the control view while either modal is open.
        # Carry the original folder listing across the menu and the dialog opened by this backend.
        flow = self._flow
        if flow is not None and (
            flow.document != document
            or ("organize" in controls and (flow.menu or flow.opening_dialog))
        ):
            self._flow = flow = None

        menu = controls.get("add_folder")
        menu_from_bar = False
        if menu is not None and flow is not None and not flow.opening_dialog:
            if not flow.menu:
                flow.menu = menu.identity
            menu_from_bar = flow.menu == menu.identity
        if not menu_from_bar:
            controls.pop("add_folder", None)
            matched.pop("add_folder", None)

        if flow is not None and flow.opening_dialog and {"name_input", "save"} <= controls.keys():
            dialog = controls["name_input"].identity, controls["save"].identity
            if flow.dialog is None:
                flow.dialog = dialog
            if flow.dialog == dialog:
                return flow.folder_names, menu_from_bar

        for name in ("name_input", "save"):
            controls.pop(name, None)
            matched.pop(name, None)
        if flow is not None and flow.dialog is not None:
            self._flow = None
        return folders, menu_from_bar

    def perform(self, before, control_id, text, approved, commit):
        window, live, matched = self._read()
        if before != live or control_id not in matched:
            raise Refused("target_missing")
        target = matched[control_id]
        decision = self._policy.judge(
            "type" if text is not None else "press", name=target.name,
            role=target.role, text=text or "", window=window, closes_window=target.closes_window,
        )
        if decision.forbidden or ((control_id == "save" or decision.confirmation_required)
                                  and not approved):
            raise Refused("policy_denied")

        def before_effect():
            if self._current_window().box != window.box:
                raise Refused("target_missing")
            commit()

        if not self._source.act_on_control(
            window, target, text, before_effect,
            expand=control_id == "organize" and self._profile.expand_organize,
        ):
            raise Refused("target_missing")
        if self._profile.modal_bookmarks:
            if control_id == "organize" and live.bar_selected:
                self._flow = _FolderFlow(target.document_id, live.folder_names)
            elif control_id == "add_folder" and live.folder_menu_from_bar:
                self._flow.opening_dialog = True
