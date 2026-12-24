"""macOS native Accessibility backend for the scoped Chrome bookmarks task."""

from dataclasses import replace
from sys import platform

from localdive.a11y.ax import AxSource
from localdive.a11y.base import clip
from localdive.a11y.types import Element

from .bookmarks import BookmarkProfile, ScopedBookmarks
from .runtime import Refused


MAC_CHROME_BOOKMARKS = BookmarkProfile(
    program="google chrome",
    page=lambda el: el.class_name == "AXWebArea" and el.value in {
        "chrome://bookmarks", "chrome://bookmarks/",
    },
    bookmarks_bar=lambda el: el.role == "treeitem" and el.raw_name == "Bookmarks bar",
    controls={
        "organize": lambda el: el.automation_id == "menuButton" and el.raw_name == "Organize",
        "add_folder": lambda el: el.raw_name == "Add new folder",
        "name_input": lambda el: el.automation_id == "input" and el.raw_name == "Name",
        "save": lambda el: el.automation_id == "saveButton" and el.raw_name == "Save",
    },
    folder_row=lambda el: (
        el.role == "listitem" and el.automation_id.startswith("bookmark_")
        and el.automation_id.removeprefix("bookmark_").isdigit()
    ),
    modal_bookmarks=True,
)


class MacBookmarks(ScopedBookmarks):
    def __init__(self, window_id: int, profile: BookmarkProfile = MAC_CHROME_BOOKMARKS):
        if platform != "darwin":
            raise OSError("macOS Accessibility is required")
        from localdive.perception.macos import MacWindows

        super().__init__(MacWindows(), window_id, profile)
        self._source = ScopedAxSource(self._windows)


class ScopedAxSource(AxSource):
    """Reuse Localdive AX reads while requiring exact window and native element identity."""

    def __init__(self, windows):
        from CoreFoundation import CFEqual, CFHash
        from localdive.perception.macos import window_id

        super().__init__(windows)
        self._hash, self._equal, self._window_id = CFHash, CFEqual, window_id
        self._nodes = {}

    def close(self):
        self._nodes.clear()

    def _root(self, window):
        app = self._services.AXUIElementCreateApplication(window.pid)
        self._services.AXUIElementSetMessagingTimeout(app, 1.0)
        return next((node for node in self._attribute(app, "AXWindows") or ()
                     if self._window_id(node) == window.id), None)

    def _walk(self, root, budget, area):
        self._nodes.clear()
        return super()._walk(root, budget, area)

    def _document(self, node):
        for _ in range(32):
            if node is None or self._attribute(node, "AXRole") == "AXWindow":
                break
            if self._attribute(node, "AXRole") == "AXWebArea":
                return (int(self._hash(node)),)
            node = self._attribute(node, "AXParent")
        return ()

    def _element(self, node, element_id, box, area):
        if box is None:
            return None
        ax_role = self._attribute(node, "AXRole")
        identity = (int(self._hash(node)),)
        document = self._document(node)
        if ax_role == "AXWebArea":
            url = self._attribute(node, "AXURL")
            if hasattr(url, "absoluteString"):
                url = url.absoluteString()
            if not min(clip(box, area)[2:]):
                return None
            return Element(element_id, "other", "", str(url or ""), box,
                           class_name=ax_role, document_id=document)

        element = super()._element(node, element_id, box, area)
        if element is None or not document:
            return element
        dom_id = str(self._attribute(node, "AXDOMIdentifier")
                     or self._attribute(node, "AXIdentifier") or "")
        raw_name = str(self._attribute(node, "AXTitle")
                       or self._attribute(node, "AXDescription") or element.name)
        role = element.role
        if role == "listitem" and raw_name == "Bookmarks bar":
            role = "treeitem"
        if identity in self._nodes and not self._equal(self._nodes[identity], node):
            raise Refused("unverified")
        self._nodes[identity] = node
        selected = self._attribute(node, "AXSelected")
        return replace(element, role=role, runtime_id=identity, raw_name=raw_name,
                       automation_id=dom_id, class_name=str(ax_role), document_id=document,
                       selected=bool(selected) if selected is not None else None)

    def act_on_control(self, window, element, text, before_effect, *, expand=False):
        node = self._nodes.get(element.runtime_id)
        root = self._root(window)
        if node is None or root is None or not self._services.AXIsProcessTrusted():
            return False
        parent = node
        for _ in range(32):
            if self._equal(parent, root):
                break
            parent = self._attribute(parent, "AXParent")
            if parent is None:
                return False
        else:
            return False

        live = self._element(node, element.id, self._box(node), window.box)
        if live != element or not live.enabled or not live.visible:
            return False
        if text is not None:
            status, writable = self._services.AXUIElementIsAttributeSettable(node, "AXValue", None)
            if status or not writable:
                return False
            before_effect()
            return self._services.AXUIElementSetAttributeValue(node, "AXValue", text) == 0

        status, actions = self._services.AXUIElementCopyActionNames(node, None)
        action = "AXShowMenu" if expand and "AXShowMenu" in (actions or ()) else "AXPress"
        if status or action not in (actions or ()):
            return False
        before_effect()
        return self._services.AXUIElementPerformAction(node, action) == 0
