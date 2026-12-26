"""Isolated capture host only. Never used to authorize input or execution."""
from contextlib import contextmanager
from dataclasses import replace
import ApplicationServices as ax
from AppKit import NSWorkspace
from localdive.perception import macos


def focused_window(pid, wid, badge):
    if not ax.AXIsProcessTrusted():
        return False
    app=ax.AXUIElementCreateApplication(pid)
    ax.AXUIElementSetMessagingTimeout(app,.25)
    def value(k):
        code,v=ax.AXUIElementCopyAttributeValue(app,k,None)
        return v if code==0 else None
    current=value("AXFocusedWindow")
    main=value("AXMainWindow")
    all_windows=value("AXWindows")
    return bool(current and all_windows and value("AXFrontmost") and
                macos.window_id(current)==wid and
                [macos.window_id(x) for x in all_windows].count(wid)==1 and
                {macos.window_id(x) for x in all_windows}=={wid,badge} and
                main and macos.window_id(main)==wid and
                NSWorkspace.sharedWorkspace().frontmostApplication().processIdentifier()==pid)


@contextmanager
def capture_focus(target):
    """Chrome 159 on Tahoe can gain a secondary Window overlay during SCK.
    For this one approved window require AX and Workspace agreement before
    attributing that same-process secondary window to its owner.
    """
    original=macos.MacWindows
    class Checked(original):
        def windows(self):
            rows=super().windows()
            front=next((x for x in rows if x.focused),None)
            live=next((x for x in rows if x.id==target.id and x.pid==target.pid),None)
            if not live or not front or front.pid!=target.pid or front.id==target.id:
                return rows
            x,y,_,_=target.box
            if (live.box!=target.box or live.title!=target.title or front.title!="Window"
                    or front.box!=(x+10,y+11,66,20) or not focused_window(target.pid,target.id,front.id)):
                return rows
            return [replace(v,focused=v.id==target.id) if v in (live,front) else v for v in rows]
    macos.MacWindows=Checked
    try:
        yield Checked()
    finally:
        macos.MacWindows=original
