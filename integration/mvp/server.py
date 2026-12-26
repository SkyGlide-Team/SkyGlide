"""Trusted local console and separate audio-only origin for one task."""
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import secrets
from threading import Event, Lock, Thread
import traceback

import objc
from track_d.shared_voice_http import (TrustedHandler, VoiceHandler, read_json, send,
                                       CONTROL, VOICE, broker)
from desktop import Folder, Rename, permissions
from learned_rename import require
from skills import Library


class Session:
    def __init__(self, root, home):
        self.root, self.home = root, home
        self.library = Library(root, home)
        self.serial = Lock()
        self.closed = Event()
        self.resources = ExitStack()
        self.revoked = Event()
        self.task = self.recording = self.audio = None
        self.id = secrets.token_hex(16)

    def status(self):
        task = self.task
        return dict(id=self.id, kind=task.kind if task else None,
                    window=task.window_id if task else None, permission=permissions(),
                    revoked=self.revoked.is_set(), provider=bool(os.environ.get("GEMINI_API_KEY")),
                    audio=bool(self.audio), recording=self.recording, skills=self.library.view(),
                    task=task.status() if task else None)

    def stop(self):
        self.revoked.set()
        task = self.task
        return task.stop() if task else {"gate_closed":True}

    def reset(self):
        self.stop()
        if self.audio:
            self.audio.shutdown()
            self.audio.server_close()
            self.audio = None
            with broker.TASKS_LOCK:
                for slot in broker.TASKS.values():
                    slot.close()
                broker.TASKS.clear()
                broker.DEMO_EPOCHS.clear()
        self.resources.close()
        self.task = None
        self.recording = None
        self.id = secrets.token_hex(16)
        self.revoked = Event()

    def command(self, op, b):
        if op == "stop":
            return self.stop()
        if op == "shutdown":
            self.stop()
            self.closed.set()
            return {"closing":True}
        with self.serial:
            require(not self.closed.is_set(), "closing")
            if op == "status":
                return self.status()
            require(b.pop("id")==self.id,"stale task")
            self.apply(op,b)
            return {"accepted":True}

    def apply(self, op, b):
        task = self.task
        if op=="reset":
            self.reset()
        elif op in ("import","review","revoke"):
            require(b["consent"] is True, "explicit review required")
            if op=="revoke" and isinstance(task,Rename):
                self.stop()
            self.library.change(op,b["digest"],b.get("alias",""))
        elif op in ("select","learned"):
            require(not task and not self.revoked.is_set() and b["consent"] is True,"choose a new task")
            self.id = secrets.token_hex(16)
            with ExitStack() as resources:
                if op=="select":
                    require(permissions()["ax"], "missing Accessibility")
                    pending = Folder(resources,self.root,self.home,self.revoked)
                else:
                    pending = Rename(resources,self.library,b["query"],self.home,self.revoked)
                require(not self.revoked.is_set(),"stopped")
                self.resources = resources.pop_all()
                self.task = pending
                if self.revoked.is_set():
                    self.stop()
        else:
            require(task and not self.revoked.is_set(), "no permission")
            if op=="editing":
                # Retire the old approval before the replacement has been parsed.
                if isinstance(task,Folder):
                    task.voice.arm()
                    task.voice.claim(secrets.token_hex(16))
                else:
                    task.workflow.bridge.input_started()
            elif op=="approval":
                require(type(b["approved"]) is bool, "bad decision")
                task.approve(b["identity"],b["approved"])
            elif op=="rename" and isinstance(task,Rename):
                task.submit(b["name"])
            elif isinstance(task,Folder):
                if op=="text":
                    task.stage(b["text"])
                elif op=="commit":
                    task.commit(b["candidate"])
                elif op=="cancel":
                    task.stage("ألغ المهمة")
                    task.commit(task.voice.status()["candidate"]["id"])
                elif op=="record":
                    require(not self.audio and b["consent"] is True, "no consent")
                    self.recording = task.record()
                elif op=="audio":
                    require(not self.audio and os.environ.get("GEMINI_API_KEY")
                            and b["consent"] is True, "consented provider required")
                    server = ThreadingHTTPServer(("127.0.0.1",8765),VoiceHandler)
                    server.voice = task.voice
                    self.audio = server
                    Thread(target=server.serve_forever,daemon=True).start()
                elif op=="arm" and self.audio:
                    task.voice.arm()
                else:
                    raise ValueError("unknown command")
            else:
                raise ValueError("unknown command")


class Console(TrustedHandler):
    def do_GET(self):
        files = {"/control":("index.html","text/html; charset=utf-8"),
                 "/app.js":("app.js","text/javascript; charset=utf-8"),
                 "/style.css":("style.css","text/css; charset=utf-8")}
        if not self.correct_host() or self.path not in files:
            return self.send_error(404)
        name,mime = files[self.path]
        body = Path(__file__).with_name(name).read_bytes().replace(b"%%LOCAL_TOKEN%%",self.server.token.encode())
        send(self,200,body,mime,csp="default-src 'none'; script-src 'self'; style-src 'self'; "
             "connect-src 'self'; frame-src "+VOICE+"; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")

    def do_POST(self):
        if (not self.correct_host() or self.headers.get("Origin")!=CONTROL
            or not secrets.compare_digest(self.headers.get("X-Local-Control",""),self.server.token)
            or not self.path.startswith("/control/")):
            return send(self,403,{"error":"local_control_required"})
        with objc.autorelease_pool():
            try:
                result = self.server.session.command(self.path[9:],read_json(self))
            except (ValueError,TypeError,KeyError,PermissionError) as error:
                if self.server.debug:
                    traceback.print_tb(error.__traceback__)
                return send(self,409,{"error":"refused"})
            except Exception as error:
                self.server.session.stop()
                traceback.print_tb(error.__traceback__)
                print(type(error).__name__,flush=True)
                return send(self,503,{"error":"check_task"})
            send(self,200,result)


def serve(root, home, ready, done):
    with objc.autorelease_pool(), ThreadingHTTPServer(("127.0.0.1",8766),Console) as local:
        local.debug = home==root/"test-user"
        local.session = s = Session(root,home)
        local.token = secrets.token_urlsafe(32)
        loop = Thread(target=local.serve_forever,daemon=True)
        loop.start()
        try:
            ready.set()
            while not s.closed.wait(.1) and not done.is_set():
                pass
        finally:
            s.closed.set()
            s.stop()
            local.shutdown()
            with s.serial:
                s.reset()
            loop.join()
