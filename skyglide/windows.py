"""Windows Track A backend using Localdive UI Automation."""

from sys import platform

from localdive.a11y.uia import UiaSource

from .bookmarks import BookmarkProfile, ScopedBookmarks
from .bookmarks_rename import rename_folder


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


class WindowsBookmarks(ScopedBookmarks):
    """Bind to a user-selected HWND and process on the local Windows desktop."""

    def __init__(self, hwnd: int, profile: BookmarkProfile):
        if platform != "win32":
            raise OSError("Windows UI Automation is required")
        from localdive.perception.win32 import Win32Windows

        super().__init__(Win32Windows(), hwnd, profile)
        self._source = UiaSource(self._windows, bind_controls=True)

    def rename_folder(self, bookmarks_file, old_name, new_name, *, approve,
                      cancelled=lambda: False, expected_scope=None):
        """Run an NB20 rename in this host-approved Chrome window and profile."""
        return rename_folder(self, bookmarks_file, old_name, new_name,
                             approve=approve, cancelled=cancelled, expected_scope=expected_scope)
