from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest

from localdive.a11y.types import Element
from localdive.perception.windows import Window

from skyglide import desktop, macos, recording
from skyglide.bookmarks import ScopedBookmarks
from skyglide.runtime import Refused


@pytest.mark.parametrize("platform, backend", [
    ("win32", "skyglide.windows.WindowsBookmarks"),
    ("darwin", "skyglide.macos.MacBookmarks"),
])
def test_open_bookmarks_dispatches_to_native_backend(monkeypatch, platform, backend):
    monkeypatch.setattr(desktop, "platform", platform)
    expected = object()
    actual = []

    def create(window_id, *profile):
        actual.append(window_id)
        return expected

    monkeypatch.setattr(backend, create)
    assert desktop.open_bookmarks(17) is expected
    assert actual == [17]


def test_mac_scope_resolves_one_control_and_checks_window():
    window = Window(17, app="Google Chrome", pid=42, box=(30, 40, 400, 300), focused=True)
    document = (101,)
    page = Element(0, "other", "", "chrome://bookmarks/", (30, 40, 400, 300),
                   class_name="AXWebArea", document_id=document)
    organize = Element(1, "button", "Organize", None, (60, 80, 50, 20),
                       runtime_id=(102,), raw_name="Organize",
                       automation_id="menuButton", document_id=document)
    bar = Element(2, "treeitem", "Bookmarks bar", None, (45, 70, 12, 20),
                  runtime_id=(103,), raw_name="Bookmarks bar", selected=True,
                  document_id=document)
    windows = SimpleNamespace(windows=lambda: [window], program=lambda _: "Google Chrome")
    backend = ScopedBookmarks(windows, 17, macos.MAC_CHROME_BOOKMARKS)
    backend._source = SimpleNamespace(
        snapshot=lambda **kw: SimpleNamespace(note="", elements=(page, organize, bar)),
    )
    view = backend.read()
    assert view.bar_selected
    assert view.controls["organize"].box == (30, 40, 80, 60)

    windows.windows = lambda: [Window(17, pid=99, focused=True)]
    with pytest.raises(Refused, match="target_missing"):
        backend.read()


def test_mac_ax_refuses_nodes_outside_selected_window():
    source = object.__new__(macos.ScopedAxSource)
    root, foreign = object(), object()
    target = Element(1, "button", "Save", None, (1, 2, 3, 4), runtime_id=(7,))
    source._nodes = {(7,): foreign}
    source._root = lambda window: root
    source._equal = lambda a, b: a is b
    source._attribute = lambda node, name: None
    source._services = SimpleNamespace(AXIsProcessTrusted=lambda: True)
    assert source.act_on_control(None, target, None, lambda: pytest.fail("foreign commit")) is False


def test_mac_recording_uses_only_selected_id_after_consent(monkeypatch, tmp_path):
    monkeypatch.setattr(recording, "platform", "darwin")
    invoked = []

    def capture(window_id, directory, **options):
        invoked.append((window_id, directory))
        return "local video"

    monkeypatch.setattr("skyglide.mac_recording.record_mac_window", capture)
    with pytest.raises(PermissionError, match="consent"):
        recording.record_window(17, tmp_path, consent=lambda: False, stop=Event())
    assert invoked == []
    assert recording.record_window(17, tmp_path, consent=lambda: True, stop=Event()) == "local video"
    assert invoked == [(17, Path(tmp_path))]
