"""One private Chrome app. Browser-only capture or A's real macOS source."""
from argparse import ArgumentParser
from contextlib import ExitStack
from io import BytesIO
import json
from pathlib import Path
import resource
from threading import Event, Lock
from time import monotonic, monotonic_ns, sleep
from uuid import uuid4

from PIL import Image
from playwright.sync_api import sync_playwright
from skyglide.stream import WindowFrame, WindowStream
from track_d.intent_bridge import TaskSlots
from track_d import live_app_server as broker
from intelligence.event_host import EventHost
from intelligence.runtime_driver import RuntimeDriver
from intelligence.semantic_stream import SemanticStream, PointHints
from intelligence.window_changes import WindowChanges
from intelligence.decision_router import DecisionRouter
from intelligence.recovery import Recovery
from local_eval import Local, task, WorldState, HERE


class BrowserFeed:
    """Mailbox of actual viewport screenshots, deliberately no desktop access."""
    def __init__(self, page, consent):
        self.page,self.consent=page,consent
        self.seq=0
        self.frame=None
        self.lock=Lock()

    def acquire(self):
        if not self.consent.is_set() or self.page.url!=(HERE/"report.html").as_uri():
            return
        stamp=monotonic_ns()
        image=Image.open(BytesIO(self.page.screenshot(timeout=1500))).convert("RGB")
        with self.lock:
            if self.consent.is_set():
                self.seq+=1
                self.frame=WindowFrame(1,self.seq,stamp,*image.size,image.tobytes())

    def latest(self, *, after_sequence, max_age_ms):
        with self.lock:
            if (self.consent.is_set() and self.frame and self.frame.sequence>after_sequence and
                    monotonic_ns()-self.frame.captured_at_ns<=max_age_ms*1e6):
                return self.frame

    def revoke(self):
        with self.lock:
            self.consent.clear()
            self.frame=None


class ReadOnly:
    """Exercise the real host during sustained structural loss, fail on any start."""
    session_id,task_id,window_id="session_001","local","lab"
    def __init__(self):
        self.seq=0
        self.routes=[]
        self.engine=task(DecisionRouter(trace=lambda x:self.routes.append(x.route)))
        self.snapshot=self.engine.snapshot
        self.begin_input=self.engine.begin_input
        self.stop=self.engine.emergency_stop
        self.capture_token=self.engine.observation_token
        self.observe=self.engine.observe
        self.invalidate_observation=self.engine.invalidate_observation
        self.propose=self.engine.next_action

    def capture(self):
        self.seq+=1
        return WorldState(application="reports",scope_id="offline",window_id="lab",
                          observation_id="blank"+str(self.seq),timestamp_ms=self.seq,facts={})

    def in_flight_identity(self):
        return None

    def dispatch(self,*args,**kwargs):
        raise AssertionError("unexpected proposal during structural loss")


def source(page,stack,consent,native):
    if not native:
        feed=BrowserFeed(page,consent)
        feed.acquire()
        return 1,feed
    import Quartz
    from localdive.perception.macos import MacWindows
    if not Quartz.CGPreflightScreenCaptureAccess():
        raise PermissionError("macOS screen recording permission required")
    tag="SkyGlide-"+uuid4().hex
    page.evaluate("title=>document.title=title",tag)
    page.bring_to_front()
    page.wait_for_timeout(500)
    window,=[w for w in MacWindows().windows() if w.focused and w.title.startswith(tag)]
    # Native only. Playwright supplies authored page states, never frames.
    from integration.track_c_review.mac_focus import capture_focus
    checked=stack.enter_context(capture_focus(window))
    def grant():
        return consent.is_set() and any(w.id==window.id and w.pid==window.pid and
            w.title.startswith(tag) and w.focused for w in checked.windows())
    feed=stack.enter_context(WindowStream(window.id,consent=grant,fps=8))
    return window.id,feed


def experiment(page,model,args,stack):
    page.goto((HERE/"report.html").as_uri())
    page.evaluate("""() => {
        const clock=document.createElement('span');clock.id='clock';
        clock.style='position:fixed;right:8px;top:6px;font:14px monospace;z-index:10';
        document.body.append(clock)
    }""")
    grant=Event()
    grant.set()
    wid,feed=source(page,stack,grant,args.native)
    rows=None
    if args.content:
        # This test page alone has a fixed 960x620 content viewport and 36px
        # clock margin. Reject mismatched geometry, including resized frames.
        frame=feed.latest(after_sequence=0,max_age_ms=1000)
        print("Capture size", (frame.width,frame.height) if frame else None,flush=True)
        if (frame is None or page.viewport_size!={"width":960,"height":620}
                or not 960<=frame.width<=1024 or not 620<=frame.height<=900):
            raise RuntimeError("unverified authored viewport")
        rows=(frame.width,frame.height,frame.height-620+36,frame.height)
        del frame
    session=ReadOnly()
    raw=[]
    active=Event()
    def predict(prompt,im):
        active.set()
        try:
            answer=model.call(prompt,im)
            raw.append(dict(raw=answer,**model.metrics[-1]))
            return answer
        finally:
            active.clear()
    infer=PointHints(predict,target="Download CSV",label="csv",absent_label="gone",deixis=True)
    def scope(s,w):
        return s is session and grant.is_set() and w==wid
    pipe=SemanticStream(infer,labels=("csv","gone"),authorize=scope,interval_s=.12,max_age_s=9,max_calls=300,
                        content_rows=rows)
    watch=WindowChanges(feed,native_window=wid,max_age_ms=1000,semantics=pipe,
                        grant=lambda *ids:grant.is_set() and ids==("session_001","local","lab",wid))
    host=EventHost(RuntimeDriver(session,session),window_changes=watch,poll_interval=.015)
    stack.callback(host.close)
    slots=TaskSlots("session_001","local","bookmarks.create_folder")
    control=broker.bind_event_host(host,slots=slots)
    stack.callback(setattr,broker,"LOCAL_CONTROL",None)
    host.start()
    started=monotonic()
    samples=[]
    probes=[]
    last=0
    def pump():
        nonlocal last
        if not args.native:
            feed.acquire()
        else:
            page.wait_for_timeout(20)
        if pipe.accepted>last:
            last=pipe.accepted
            start=monotonic_ns()
            history=pipe.context()
            if history:
                label=history[-1][0].label if history[-1] else None
                lag=(monotonic_ns()-pipe.published_ns)/1e6
                samples.append(dict(t=round(monotonic()-started,3),
                    label=label,age_ms=round(pipe.last_latency_ms,2),lag_ms=round(lag,2),region=[h.region for h in history[-1]],
                    context_read_ms=round((monotonic_ns()-start)/1e6,3),
                    rss_peak=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/2**20)))
    def stage(mode,noise,seconds):
        page.evaluate("""([mode,noise])=>{
            const d=document.querySelector("dialog");
            if(d.open)d.close();
            if(mode!='gone'){
                d.style.margin=(mode=='left'?'40px auto auto 4px':'40px 4px auto auto');
                d.prepend(d.querySelector('#csv')); d.showModal();
            }
            clearInterval(window.pulse);
            const c=document.querySelector('#clock');
            if(noise)window.pulse=setInterval(()=>c.textContent=String(performance.now()),65);
            else c.textContent='';
        }""",[mode,noise])
        before=pipe.accepted
        end=monotonic()+seconds
        while monotonic()<end:
            pump()
            sleep(.065)
        t=monotonic_ns()
        history=pipe.context()
        # Compare the same accepted observations with and without temporal recall.
        def prior(groups):
            for row in reversed(groups):
                for h in row:
                    if h.label=="csv":
                        return "left" if h.region%3==0 else "right"
        current=history and history[-1] and history[-1][0].label
        return dict(view=mode,noise=noise,accepted=pipe.accepted-before,
                    current=current or None,last=prior(history[-1:]),rolling=prior(history),
                    decision_ms=round((monotonic_ns()-t)/1e6,3))
    for i in range(args.cycles):
        side=("left","right")[i%2]
        noise=i>=2
        probes.append(stage(side,noise,3 if i==0 else 2.4))
        probes.append(stage("gone",noise,2.2))
    if args.stall:
        end=monotonic()+3
        while grant.is_set() and monotonic()<end:
            sleep(.02)
        if host.view().status!="cancelled" or not host.close() or pipe.context() or grant.is_set() or feed.frame:
            raise RuntimeError("capture stall did not revoke")
        return dict(cancelled=True,revoked=True,frames=watch.frames,accepted=pipe.accepted)
    # A fresh image starts real model work. Invalidate synchronously then STOP.
    page.evaluate("()=>document.querySelector('dialog').showModal()")
    end=monotonic()+4
    while not active.is_set() and monotonic()<end:
        pump()
        sleep(.015)
    during=active.is_set()
    t=monotonic_ns()
    control.bridge.input_started()
    invalidated=(monotonic_ns()-t)/1e6
    during_stop=active.is_set()
    t=monotonic_ns()
    receipt=control.stop()
    stop=(monotonic_ns()-t)/1e6
    end=monotonic()+8
    while active.is_set() and monotonic()<end:
        sleep(.02)
    closed=host.close()
    if not receipt["gate_closed"] or not closed or not slots.closed or pipe.context() or host.view().faulted:
        raise RuntimeError("local STOP did not close cleanly")
    return dict(source="A.ScreenCaptureKit" if args.native else "Chrome.viewport",frames=watch.frames,
        content=args.content,content_rows=rows,skipped=watch.skipped,duplicates=watch.duplicates,
        seconds=round(monotonic()-started,2),changes=watch.refreshes,suppressed=watch.suppressed,
        accepted=pipe.accepted,stale=pipe.stale,errors=pipe.errors,coalesced=pipe.coalesced,
        during_input=during,during_stop=during_stop,input_ms=round(invalidated,3),stop_ms=round(stop,3),
        closed=closed,decisions=probes,samples=samples,calls=raw,routes=session.routes)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--native",action="store_true")
    p.add_argument("--content",action="store_true")
    p.add_argument("--stall",action="store_true")
    p.add_argument("--cycles",type=int,default=4)
    p.add_argument("weights",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    if args.native and args.stall:
        p.error("viewport-only options")
    model=Local(args.weights)
    with sync_playwright() as pw, ExitStack() as stack:
        browser=pw.chromium.launch(channel="chrome",headless=not args.native)
        stack.callback(browser.close)
        page=browser.new_page(viewport={"width":960,"height":620},offline=True)
        if args.stall:
            from copy import copy
            attempt=copy(args)
            attempt.cycles=1
            with ExitStack() as first:
                lost=experiment(page,model,attempt,first)
            args.stall=False
        else:
            lost=None
        data=experiment(page,model,args,stack)
        data["interrupted_attempt"]=lost
        with args.output.open("x") as f:
            json.dump(data,f,indent=2)
        print({k:v for k,v in data.items() if k not in ("calls","samples","routes")})
