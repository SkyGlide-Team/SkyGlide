"""Native A acceptance. Only a launched Chrome PID and unique approved window."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic,sleep
from uuid import uuid4

import ApplicationServices as ax
import AppKit
from Foundation import NSDate, NSRunLoop
import Quartz
import objc
from localdive.perception.macos import MacWindows
from skyglide.recording import record_window

CHROME=Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def check(ok, error):
    if not ok:
        raise RuntimeError(error)


@contextmanager
def window(page):
    with TemporaryDirectory() as tmp:
        root=Path(tmp).resolve()
        profile=root/"test"
        tag="SkyGlide-"+uuid4().hex
        if page=="record":
            html=root/"capture.html"
            html.write_text(f"""<!doctype html><meta charset=utf-8><title>{tag}</title>
            <style>body{{background:#17384f;color:white;font:26px system-ui;padding:55px}}
            progress{{width:80%}}</style><h1>SkyGlide · Local acceptance</h1>
            <p>مجلد اختبار الماك</p><progress id=p max=60></progress><p id=t></p>
            <script>setInterval(()=>{{p.value=performance.now()/250%60;
            t.textContent=Math.floor(performance.now()/250)+' · window only'}},250)</script>""")
            target=html.as_uri()
        else:
            target="about:blank"
            # Seed only this newly created empty store before Chrome is started.
            store=profile/"Default"/"Bookmarks"
            store.parent.mkdir(parents=True)
            # Chrome canonicalizes permanent root IDs on the first disk write.
            # Seed the same IDs observed in a fresh offline Chrome 159 profile.
            permanent = ("0bc5d13f-2cba-5d74-951f-3f233fe6c908",
                         "82b081ec-3dd3-529c-8475-ab6c344590dd",
                         "4cf2e351-0e85-532b-bb37-df045d8f8d0f")
            roots={k:dict(type="folder",name=title,children=[],id=str(i),guid=permanent[i-1],
                          date_added="0",date_modified="0")
                   for i,(k,title) in enumerate([("bookmark_bar","Bookmarks bar"),
                                ("other","Other bookmarks"),("synced","Mobile bookmarks")],1)}
            with store.open("x") as f:
                json.dump(dict(version=1,roots=roots),f)
        proc=subprocess.Popen([str(CHROME),"--user-data-dir="+str(profile),"--no-first-run",
            "--disable-sync","--disable-extensions","--disable-background-networking","--no-default-browser-check",
            "--lang=en-US","--window-size=960,680",
            "--force-renderer-accessibility",target],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            end=monotonic()+15
            windows=MacWindows()
            opened=False
            while monotonic()<end and proc.poll() is None:
                app=AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(proc.pid)
                if (page=="bookmarks" and monotonic()+12>end and not opened
                        and any(v.focused and v.pid==proc.pid and v.title in {"New Tab","about:blank","Untitled"} for v in windows.windows())):
                    appnode=ax.AXUIElementCreateApplication(proc.pid)
                    def value(node,key):
                        return ax.AXUIElementCopyAttributeValue(node,key,None)[1]
                    menu=value(appnode,"AXMenuBar")
                    if menu:
                        parents=[m for m in value(menu,"AXChildren") if value(m,"AXTitle")=="Bookmarks"]
                        if len(parents)==1:
                            entries=value(parents[0],"AXChildren")[0]
                            choices=[m for m in value(entries,"AXChildren") if value(m,"AXTitle") in {"Open Bookmarks Manager","Bookmark Manager"}]
                            if len(choices)==1:
                                opened=True
                                check(not ax.AXUIElementPerformAction(choices[0],"AXPress"),"manager unavailable")
                found=[w for w in windows.windows() if w.pid==proc.pid and w.app=="Google Chrome" and
                       (tag in w.title if page=="record" else "Bookmarks" in w.title)]
                if app and len(found)==1:
                    if found[0].focused:
                        break
                    app.activateWithOptions_(AppKit.NSApplicationActivateIgnoringOtherApps)
                sleep(.2)
            else:
                raise RuntimeError("no_unique_focused_test_window")
            sleep(.6)
            w=found[0]
            if page=="record":
                sleep(2.5)
                app.activateWithOptions_(AppKit.NSApplicationActivateIgnoringOtherApps)
                sleep(.5)
            def consent():
                selected=next((entry for entry in windows.windows() if entry.id==w.id and entry.pid==proc.pid),None)
                ok=bool(proc.poll() is None and selected and selected.focused and
                        (tag in selected.title if page=="record" else "Bookmarks" in selected.title))
                return ok
            check(consent(),"focus_or_scope_lost")
            if page=="record":
                from mac_focus import capture_focus
                with capture_focus(w) as windows:
                    yield w,profile,consent
            else:
                yield w,profile,consent
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)


def record(root,report):
    from imageio_ffmpeg import read_frames, get_ffmpeg_exe
    check(report["screen"],"screen_recording_permission_required")
    print("screen access ok",flush=True)
    sid="session_"+uuid4().hex
    with window("record") as (w,_,grant):
        report.update(window_id=w.id,dimensions=list(w.box[2:]),bound_to_launched_pid=True)
        result=record_window(w.id,root,consent=grant,stop=Event(),fps=8,max_seconds=12,session_id=sid)
    frames=json.loads(result.manifest.read_bytes())
    identity=json.loads((result.manifest.parent/"recording_identity.json").read_bytes())
    check(identity["session_id"]==sid and identity["demonstration_id"]==result.manifest.parent.name
          and identity["frame_manifest"]==result.manifest.name and frames["scope"]=="approved_window"
          and frames["video"]==result.video.name,"manifest_scope")
    decoded=read_frames(str(result.video))
    meta=next(decoded)
    count=0
    samples=set()
    for frame in decoded:
        samples.add(sha256(frame).digest())
        count+=1
    times=[x["captured_elapsed_ms"] for x in frames["frames"]]
    check(count==len(times)==result.frame_count and 10<=count/frames["fps"]<=15
          and all(x<y for x,y in zip(times,times[1:])) and times[-1]>=10000
          and [x["frame_index"] for x in frames["frames"]]==list(range(count))
          and tuple(meta["size"])==tuple(n-n%2 for n in w.box[2:]) and len(samples)>2,"frame_mismatch")
    probe=subprocess.run([get_ffmpeg_exe(),"-hide_banner","-i",str(result.video),"-map","0:v",
                          "-f","null","-"],capture_output=True,text=True,check=True)
    check("Video:" in probe.stderr and "Audio:" not in probe.stderr,"audio_or_no_video")
    report.update(decoded=count,manifest_frames=len(times),distinct_frames=len(samples),audio=False,
        duration_s=count/frames["fps"],capture_ms=times[-1],recording=identity["demonstration_id"],
        video_sha256=sha256(result.video.read_bytes()).hexdigest())


def perform(mode,out,report):
    with objc.autorelease_pool():
        if mode=="record":
            record(out,report)
        else:
            from mac_bookmarks import run
            run(window,report,mode)


def main():
    parser=ArgumentParser()
    parser.add_argument("mode",choices=["record","bookmarks","interruptions"])
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    args.output.mkdir(exist_ok=False)
    AppKit.NSApplication.sharedApplication()
    report=dict(macOS=platform.mac_ver()[0],chrome=subprocess.check_output(["defaults","read",
        str(CHROME.parents[1]/"Info.plist"),"CFBundleShortVersionString"],text=True).strip(),
        ax=bool(ax.AXIsProcessTrusted()),screen=bool(Quartz.CGPreflightScreenCaptureAccess()),
        mode=args.mode,passed=False)
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:
            job=worker.submit(perform,args.mode,args.output,report)
            while not job.done():
                NSRunLoop.mainRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(.025))
            job.result()
        report["passed"]=True
    except Exception as err:
        report["failure"]=type(err).__name__
        raise
    finally:
        (args.output/"acceptance.json").write_text(json.dumps(report,indent=2,ensure_ascii=False))
        print(report)


if __name__=="__main__":
    main()
