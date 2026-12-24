"""Select the native backend behind SkyGlide's common runtime contract."""

from sys import platform


def open_bookmarks(window_id: int):
    if platform == "win32":
        from .windows import CHROME_BOOKMARKS, WindowsBookmarks

        return WindowsBookmarks(window_id, CHROME_BOOKMARKS)
    if platform == "darwin":
        from .macos import MacBookmarks

        return MacBookmarks(window_id)
    raise OSError("unsupported_desktop_platform")
