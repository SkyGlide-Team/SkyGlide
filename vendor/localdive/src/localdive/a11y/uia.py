"""Windows accessibility elements from UI Automation."""

from __future__ import annotations

import threading
import time
import traceback
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from typing import Any

from localdive.a11y.base import (
    UIA_ROLES,
    TraversalBudget,
    clean_name,
    clip,
    is_title_bar_close,
    is_title_bar_role,
    keep_element,
    normalize_role,
)
from localdive.a11y.types import Element, Snapshot
from localdive.perception.windows import Window, WindowSource, make_windows

_CHECKED_ROLES = {"checkbox", "radio", "switch"}
_VALUE_ROLES = {"combobox", "slider", "textbox"}
_CACHE_PROPERTIES = (
    "UIA_NamePropertyId",
    "UIA_ControlTypePropertyId",
    "UIA_LocalizedControlTypePropertyId",
    "UIA_BoundingRectanglePropertyId",
    "UIA_IsEnabledPropertyId",
    "UIA_HasKeyboardFocusPropertyId",
    "UIA_IsOffscreenPropertyId",
    "UIA_ValueValuePropertyId",
    "UIA_ToggleToggleStatePropertyId",
    "UIA_SelectionItemIsSelectedPropertyId",
)


def _load_uia() -> tuple[Any, Any]:
    import comtypes
    from comtypes import client

    return comtypes, client


def _create_uia(comtypes: Any, client: Any) -> tuple[Any, Any]:
    comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
    automation = None
    try:
        definitions = client.GetModule("UIAutomationCore.dll")
        automation = client.CreateObject(
            definitions.CUIAutomation8, interface=definitions.IUIAutomation2
        )
        # A program that hangs may hold up one call, never the whole snapshot.
        automation.ConnectionTimeout = automation.TransactionTimeout = 1000
        return automation, definitions
    except BaseException as exc:
        automation = None
        traceback.clear_frames(exc.__traceback__)
        comtypes.CoUninitialize()
        raise


class _UiaState:
    def __init__(self, comtypes: Any, automation: Any, definitions: Any) -> None:
        self.comtypes = comtypes
        self.automation = automation
        self.definitions = definitions
        self.thread_id = threading.get_ident()
        self.closed = False

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        self.automation = None
        self.definitions = None
        if threading.get_ident() == self.thread_id:
            self.comtypes.CoUninitialize()

    def __del__(self) -> None:
        with suppress(Exception):
            self.close()


def _start_uia(local: threading.local, comtypes: Any, client: Any) -> None:
    automation, definitions = _create_uia(comtypes, client)
    local.state = _UiaState(comtypes, automation, definitions)


def _close_uia(local: threading.local) -> None:
    local.state.close()


class UiaSource:
    """Read a window's cached UI Automation control view."""

    def __init__(
        self,
        windows: WindowSource | None = None,
        *,
        clock: Callable[[], float] | None = None,
        bind_controls: bool = False,
    ) -> None:
        self._windows = windows or make_windows()
        self._clock = clock or time.monotonic
        self._bind_controls = bind_controls
        # UI Automation must not be called from a thread that owns windows, so it gets its own.
        self._uia = threading.local()
        comtypes, client = _load_uia()
        self._worker: ThreadPoolExecutor | None = ThreadPoolExecutor(
            1, "uia", initializer=_start_uia, initargs=(self._uia, comtypes, client)
        )
        try:
            self._worker.submit(lambda: None).result()
        except BaseException:
            self._worker.shutdown()
            self._worker = None
            raise

    @property
    def _automation(self) -> Any:
        return self._uia.state.automation

    @property
    def _definitions(self) -> Any:
        return self._uia.state.definitions

    def close(self) -> None:
        worker = self._worker
        if worker is None:
            return
        self._worker = None
        try:
            worker.submit(_close_uia, self._uia).result()
        finally:
            worker.shutdown()

    def __del__(self) -> None:
        with suppress(Exception):
            worker = self._worker
            if worker is None:
                return
            self._worker = None
            worker.shutdown(wait=False)

    def snapshot(
        self,
        max_elements: int = 200,
        timeout_s: float = 1.5,
        window: Window | None = None,
    ) -> Snapshot:
        window = window or self._windows.target()
        if window is None:
            return Snapshot(app="", window="", elements=(), source="uia", note="no window is open")
        worker = self._worker
        if worker is None:
            raise RuntimeError("UI Automation source is closed")
        try:
            elements, note = worker.submit(
                self._read_safely,
                window,
                TraversalBudget(max_elements, timeout_s, self._clock),
            ).result()
        except Exception as exc:
            elements, note = [], f"UI Automation snapshot failed: {exc}"
        if not elements and not note:
            note = "no actionable elements"
        return Snapshot(
            app=window.app,
            window=clean_name(window.title),
            elements=tuple(elements),
            source="uia",
            note=note,
        )

    def act_on_control(
        self, window: Window, element: Element, text: str | None, before_effect: Callable[[], None],
        *, expand: bool = False, expected_field: Element | None = None,
    ) -> bool:
        """Invoke, expand, or set a control by its identity within the window."""
        worker = self._worker
        if worker is None or not element.runtime_id:
            return False
        return worker.submit(
            self._act_on_control, window, element, text, before_effect, expand, expected_field
        ).result()

    def _act_on_control(
        self, window: Window, element: Element, text: str | None, before_effect: Callable[[], None],
        expand: bool, expected_field: Element | None = None,
    ) -> bool:
        definitions = self._definitions
        root = self._automation.ElementFromHandle(window.id)
        condition = self._automation.CreatePropertyCondition(
            definitions.UIA_NamePropertyId, element.raw_name or ""
        )
        matches = root.FindAll(definitions.TreeScope_Descendants, condition)
        if not matches or matches.Length > 32:
            return False
        for index in range(matches.Length):
            node = matches.GetElement(index)
            if tuple(node.GetRuntimeId() or ()) != element.runtime_id:
                continue
            if not node.CurrentIsEnabled or node.CurrentIsOffscreen:
                return False
            role = normalize_role(node.CurrentControlType, UIA_ROLES, node.CurrentLocalizedControlType)
            if role != element.role or str(node.CurrentName or "") != element.raw_name:
                return False
            if element.automation_id and node.CurrentAutomationId != element.automation_id:
                return False
            if element.class_name and node.CurrentClassName != element.class_name:
                return False
            if expand:
                pattern = node.GetCurrentPattern(definitions.UIA_ExpandCollapsePatternId)
                if not pattern:
                    return False
                menu = pattern.QueryInterface(definitions.IUIAutomationExpandCollapsePattern)
                if menu.CurrentExpandCollapseState != definitions.ExpandCollapseState_Collapsed:
                    return False
                before_effect()
                menu.Expand()
            elif text is None:
                pattern = node.GetCurrentPattern(definitions.UIA_InvokePatternId)
                if not pattern:
                    return False
                invoke = pattern.QueryInterface(definitions.IUIAutomationInvokePattern)
                before_effect()
                if expected_field is not None and not self._field_matches(root, expected_field):
                    return False
                invoke.Invoke()
            else:
                pattern = node.GetCurrentPattern(definitions.UIA_ValuePatternId)
                if not pattern:
                    return False
                field = pattern.QueryInterface(definitions.IUIAutomationValuePattern)
                if field.CurrentIsReadOnly or field.CurrentValue != element.value:
                    return False
                before_effect()
                field.SetValue(text)
            return True
        return False

    def _field_matches(self, root: Any, field: Element) -> bool:
        definitions = self._definitions
        condition = self._automation.CreatePropertyCondition(definitions.UIA_NamePropertyId, field.raw_name)
        nodes = root.FindAll(definitions.TreeScope_Descendants, condition)
        if not nodes or nodes.Length > 32:
            return False
        for index in range(nodes.Length):
            node = nodes.GetElement(index)
            if tuple(node.GetRuntimeId() or ()) != field.runtime_id:
                continue
            pattern = node.GetCurrentPattern(definitions.UIA_ValuePatternId)
            if pattern and node.CurrentIsEnabled and not node.CurrentIsOffscreen:
                return pattern.QueryInterface(definitions.IUIAutomationValuePattern).CurrentValue == field.value
        return False

    def _read_safely(self, window: Window, budget: TraversalBudget) -> tuple[list[Element], str]:
        try:
            return self._read(window, budget)
        except Exception as exc:
            note = f"UI Automation snapshot failed: {exc}"
            traceback.clear_frames(exc.__traceback__)
            return [], note

    def _read(self, window: Window, budget: TraversalBudget) -> tuple[list[Element], str]:
        subtree_scope = getattr(self._definitions, "TreeScope_Subtree", None)
        if subtree_scope is not None:
            subtree_cache = self._cache_request(subtree_scope)
            try:
                root = self._automation.ElementFromHandleBuildCache(window.id, subtree_cache)
                if hasattr(root, "GetCachedChildren"):
                    return self._walk(root, subtree_cache, budget, window.box, cached_children=True)
            except Exception:
                # Very large trees or broken providers can reject subtree caching; fall back below.
                pass
        cache = self._cache_request()
        root = self._automation.ElementFromHandleBuildCache(window.id, cache)
        return self._walk(root, cache, budget, window.box)

    def _cache_request(self, tree_scope: Any | None = None) -> Any:
        cache = self._automation.CreateCacheRequest()
        for name in _CACHE_PROPERTIES:
            cache.AddProperty(getattr(self._definitions, name))
        if self._bind_controls:
            for prop in ("RuntimeId", "AutomationId", "ClassName", "AriaRole"):
                cache.AddProperty(getattr(self._definitions, f"UIA_{prop}PropertyId"))
        if tree_scope is not None:
            cache.TreeScope = tree_scope
            cache.TreeFilter = self._automation.ControlViewCondition
        return cache

    def _walk(
        self,
        root: Any,
        cache: Any,
        budget: TraversalBudget,
        area: tuple[int, int, int, int],
        *,
        cached_children: bool = False,
    ) -> tuple[list[Element], str]:
        elements: list[Element] = []
        stack = [(root, area, False, (), (), "")]
        partial = False
        while stack:
            node, area, in_title_bar, document_id, dialog_id, dialog_name = stack.pop()
            if not budget.visit():
                break
            try:
                box = self._box(node)
            except Exception:
                partial = True
                continue
            inside = clip(box, area) if box[2] > 0 and box[3] > 0 else area
            try:
                child_in_title_bar = in_title_bar or self._is_title_bar(node)
            except Exception:
                child_in_title_bar = in_title_bar
                partial = True
            try:
                children = (
                    self._cached_children(node) if cached_children else self._children(node, cache)
                )
            except Exception:
                children = []
                partial = True
            try:
                if (
                    self._bind_controls
                    and node.CachedControlType == self._definitions.UIA_DocumentControlTypeId
                ):
                    document_id = tuple(self._property(node, "UIA_RuntimeIdPropertyId") or ())
                if (self._bind_controls
                        and self._property(node, "UIA_AriaRolePropertyId") in {"dialog", "alertdialog"}):
                    dialog_id = tuple(self._property(node, "UIA_RuntimeIdPropertyId") or ())
                    dialog_name = str(node.CachedName or "")
                stack.extend(
                    (child, inside, child_in_title_bar, document_id, dialog_id, dialog_name)
                    for child in reversed(children)
                )
                element = self._element(
                    node, len(elements), box, area, in_title_bar=in_title_bar, document_id=document_id,
                    dialog_id=dialog_id, dialog_name=dialog_name,
                )
            except Exception:
                partial = True
                continue
            if element is not None:
                elements.append(element)
        note = budget.note or ("some accessibility nodes could not be read" if partial else "")
        return elements, note

    @staticmethod
    def _is_title_bar(node: Any) -> bool:
        return is_title_bar_role(
            node.CachedControlType,
            getattr(node, "CachedLocalizedControlType", None),
        )

    @staticmethod
    def _cached_children(node: Any) -> list[Any]:
        result = node.GetCachedChildren()
        if not result:
            return []
        return [result.GetElement(index) for index in range(result.Length)]

    def _children(self, node: Any, cache: Any) -> list[Any]:
        result = node.FindAllBuildCache(
            self._definitions.TreeScope_Children,
            self._automation.ControlViewCondition,
            cache,
        )
        return [result.GetElement(index) for index in range(result.Length)] if result else []

    @staticmethod
    def _box(node: Any) -> tuple[int, int, int, int]:
        rectangle = node.CachedBoundingRectangle
        return (
            rectangle.left,
            rectangle.top,
            rectangle.right - rectangle.left,
            rectangle.bottom - rectangle.top,
        )

    def _element(
        self,
        node: Any,
        element_id: int,
        box: tuple[int, int, int, int],
        area: tuple[int, int, int, int],
        *,
        in_title_bar: bool = False,
        document_id: tuple[int, ...] = (),
        dialog_id: tuple[int, ...] = (),
        dialog_name: str = "",
    ) -> Element | None:
        role = normalize_role(
            node.CachedControlType,
            UIA_ROLES,
            getattr(node, "CachedLocalizedControlType", None),
        )
        if (
            self._bind_controls and role == "other"
            and node.CachedControlType == self._definitions.UIA_DataItemControlTypeId
            and self._property(node, "UIA_AriaRolePropertyId") == "row"
        ):
            role = "listitem"
        enabled = bool(node.CachedIsEnabled)
        focused = bool(node.CachedHasKeyboardFocus)
        offscreen = bool(node.CachedIsOffscreen)
        seen = clip(box, area)
        visible = not offscreen and seen[2] >= min(4, box[2]) and seen[3] >= min(4, box[3])
        if not keep_element(
            role,
            box,
            enabled=True,
            focused=focused,
        ):
            return None
        raw_name = node.CachedName
        name = clean_name(raw_name)
        return Element(
            id=element_id,
            role=role,
            name=name,
            value=self._value(node, role),
            box=box,
            enabled=enabled,
            focused=focused,
            checked=self._checked(node, role),
            visible=visible,
            closes_window=in_title_bar and is_title_bar_close(role, name),
            selected=(
                self._property(node, "UIA_SelectionItemIsSelectedPropertyId")
                if self._bind_controls else None
            ),
            runtime_id=(
                tuple(self._property(node, "UIA_RuntimeIdPropertyId") or ())
                if self._bind_controls else ()
            ),
            raw_name=str(raw_name or "") if self._bind_controls else None,
            automation_id=str(node.CachedAutomationId or "") if self._bind_controls else "",
            class_name=str(node.CachedClassName or "") if self._bind_controls else "",
            document_id=document_id,
            dialog_id=dialog_id,
            dialog_name=dialog_name,
        )

    def _property(self, node: Any, name: str) -> Any | None:
        try:
            return node.GetCachedPropertyValue(getattr(self._definitions, name))
        except Exception:
            return None

    def _value(self, node: Any, role: str) -> str | None:
        if role not in _VALUE_ROLES:
            return None
        value = self._property(node, "UIA_ValueValuePropertyId")
        return None if value is None else str(value)

    def _checked(self, node: Any, role: str) -> bool | None:
        if role not in _CHECKED_ROLES:
            return None
        state = self._property(node, "UIA_ToggleToggleStatePropertyId")
        if state in {0, 1}:
            return bool(state)
        selected = self._property(node, "UIA_SelectionItemIsSelectedPropertyId")
        if selected in {False, True}:
            return bool(selected)
        return None
