"""One disposable task at a time. No personal profiles or arbitrary window IDs."""
from contextlib import ExitStack
import json
from pathlib import Path
import re
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

from mac_acceptance import window, ax, AppKit, Quartz, MacWindows, record_window
from mac_bookmarks import native
from mac_focus import capture_focus
from track_d.shared_voice import compose, literal
from learned_demo import LabBrowser, OLD, bar, supervised_rename, command
from learned_rename import bind, require


def text_proposal(text):
    if not isinstance(text,str) or len(text)>1024:
        raise ValueError("invalid text")
    text = text.strip()
    # D remains the authority on accepted literal syntax, including negations.
    for kind in ("new", "modify", "cancel"):
        for name in [""] + [text[m.end():] for m in re.finditer(" ", text)]:
            item = dict(skill_id="bookmarks.create_folder", update_type=kind, folder_name=name)
            try:
                literal(item, text)
                return item
            except ValueError:
                pass
    raise ValueError("explicit literal required")


def permissions():
    return dict(ax=bool(ax.AXIsProcessTrusted()), screen=bool(Quartz.CGPreflightScreenCaptureAccess()))


class Folder:
    kind = "folder"

    def __init__(self, stack, root, home, revoked):
        self.revoked, self.home = revoked, home
        self.w, profile, self.focused = stack.enter_context(window("bookmarks"))
        self.path = profile/"Default"/"Bookmarks"
        self.initial = bar(self.path)
        require(not self.initial["children"] and self.allowed(), "wrong window or nonempty bar")
        backend = native(self.w)
        stack.callback(backend.close)
        require(backend.read().bar_selected, "bar not selected")
        self.voice, self.starts, brain = compose(root/"a", root/"c", backend,
                                               profile.parent/"task.db", self.allowed)
        if hasattr(brain,"close"):
            stack.callback(brain.close)
        stack.callback(self.close)
        self.history = []
        self.window_id = str(self.w.id)

    def close(self):
        require(self.voice.close(), "unsettled task")

    def allowed(self):
        return not self.revoked.is_set() and self.focused() and ax.AXIsProcessTrusted()

    def focus(self):
        require(not self.revoked.is_set() and ax.AXIsProcessTrusted(), "permission revoked")
        rows = [w for w in MacWindows().windows() if w.pid == self.w.pid and w.id == self.w.id]
        require(len(rows)==1 and "Bookmarks" in rows[0].title, "scope lost")
        app = AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(self.w.pid)
        app.activateWithOptions_(AppKit.NSApplicationActivateIgnoringOtherApps)
        end = monotonic()+3
        while not self.allowed():
            require(not self.revoked.is_set() and monotonic()<end, "focus lost")
            sleep(.05)

    def stage(self, text):
        v = self.voice
        epoch = v.arm()["epoch"]
        turn = uuid4().hex
        v.claim(turn)
        v.stage(turn, epoch, text_proposal(text), text)

    def commit(self, identity):
        c = self.voice.status()["candidate"]
        require(c and c["id"]==identity, "stale candidate")
        if c["kind"] != "cancel":
            self.focus()
        require(self.voice.commit(identity)["accepted"], "input rejected")
        self.history.append([self.voice.host.view().intent_revision,c["kind"],c["name"]])

    def approve(self, identity, approved):
        if approved:
            self.focus()
        require(self.voice.approve(identity,approved)["accepted"], "stale approval")

    def stop(self):
        self.revoked.set()
        return self.voice.stop_from_control()

    def status(self):
        data = self.voice.status()
        current = bar(self.path)
        names = [c["name"] for c in current["children"] if c["type"] == "folder"]
        saves = sum(ok and op=="save" for op,_,ok in self.starts)
        expected = self.voice.accepted_names[-1:] if saves else []
        data.update(actions=list(self.starts), history=list(self.history), saves=saves, names=names,
            verified=bool(current["guid"]==self.initial["guid"] and len(current["children"])==saves
                          and saves<=1 and names==expected and not data["requires_reconciliation"]
                          and not data["faulted"] and (not saves or data["status"]=="succeeded"
                          or (data["stop"] or {}).get("verified_before_stop"))))
        return data

    def record(self):
        require(permissions()["screen"] and not self.history and not self.voice.status()["armed"],
                "cannot record now")
        self.focus()
        sid="session_"+uuid4().hex
        with capture_focus(self.w) as windows:
            def consent():
                return not self.revoked.is_set() and any(w.focused and w.id==self.w.id
                    and w.pid==self.w.pid and w.title==self.w.title for w in windows.windows())
            result = record_window(self.w.id, self.home/"recordings", consent=consent,
                                   stop=self.revoked, fps=8, max_seconds=12, session_id=sid)
        proof = json.loads((result.manifest.parent/"recording_identity.json").read_bytes())
        require(proof["session_id"]==sid and proof["demonstration_id"]==result.manifest.parent.name
                and json.loads(result.manifest.read_bytes())["scope"]=="approved_window", "identity mismatch")
        return dict(session=sid, demonstration=proof["demonstration_id"], frames=result.frame_count)


class Rename:
    kind = "rename"

    def __init__(self, stack, library, query, home, revoked):
        self.library, self.query, self.revoked = library, query, revoked
        library.lookup(query)
        self.browser = b = LabBrowser(home/"labs"/uuid4().hex)
        b.trace = []
        stack.callback(b.pool.shutdown)
        stack.callback(b.invoke,b.close)
        b.invoke(b.start)
        self.initial = bar(b.path)
        self.workflow = b.workflow = stack.enter_context(supervised_rename(b,b.path))
        self.window_id = str(b._window_id)
        self.history = []

    def submit(self, value):
        self.library.lookup(self.query)
        require(isinstance(value,str) and 0<len(value)<90 and value.strip()==value and '"' not in value
                and all(c.isprintable() for c in value), "invalid name")
        require(self.workflow.submit_text(command(OLD,value))=="submitted", "request refused")
        self.history.append([self.workflow.slots.revision, "rename", value])

    def approve(self, identity, approved):
        w, lib = self.workflow, self.library
        if approved:
            record = lib.lookup(self.query)
            self.browser.active = (lib.registry,bind(lib.registry,lib.caps,record,w))
        require(w.control.approve(identity,approved=approved)["accepted"], "stale approval")

    def stop(self):
        self.revoked.set()
        return self.workflow.control.stop()

    def status(self):
        data = self.workflow.control.status()
        now, before = bar(self.browser.path), self.initial
        src, = [x for x in before["children"] if x["name"]==OLD]
        rows = now["children"]
        same = now["guid"]==before["guid"] and [x["guid"] for x in rows]==[x["guid"] for x in before["children"]]
        dst = [x for x in rows if x["guid"]==src["guid"]]
        verified = (same and len(dst)==1 and self.history and self.browser.count==1
                    and dst[0]["name"]==self.history[-1][2] and all(src[k]==dst[0][k] for k in ("id","children"))
                    and not any(x["name"]==OLD for x in rows) and self.workflow.session.outcome=="verified")
        data.update(actions=[[x,self.workflow.slots.revision,True] for x in self.browser.trace],
            history=list(self.history), names=[x["name"] for x in rows], saves=self.browser.count,
            verified=bool(verified), candidate=None)
        return data
