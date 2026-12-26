"""Start the verified, private Mac application on loopback."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event

ROOT = Path(__file__).resolve().parent


def main():
    os.umask(0o077)
    # Keep D's local credential in Python only, never in spawned browser environments.
    os.unsetenv("GEMINI_API_KEY")
    os.environ.pop("GOOGLE_API_KEY",None)
    files = json.loads((ROOT/"manifest.json").read_bytes())["files"]
    actual = {p.relative_to(ROOT).as_posix():sha256(p.read_bytes()).hexdigest()
              for d in ("a","b","c","d","draft","rename","app") for p in (ROOT/d).rglob("*")
              if p.is_file() and not p.is_symlink()}
    for f in ("README.md","SkyGlide.command","start.py"):
        actual[f] = sha256((ROOT/f).read_bytes()).hexdigest()
    if actual!=files or any((ROOT/d).is_symlink() or any(p.is_symlink() for p in (ROOT/d).rglob("*"))
                            for d in ("a","b","c","d","draft","rename","app")):
        raise RuntimeError("Modified release. Extract a fresh verified ZIP.")
    sys.path[:0] = [str(ROOT/p) for p in ("app","c","c/integration/track_c_review",
                      "c/evaluation/track_c/live","d","rename","a","a/vendor/localdive/src")]
    from server import serve
    from mac_acceptance import CHROME, AppKit, NSRunLoop, NSDate
    AppKit.NSApplication.sharedApplication()
    home = Path.home()/"Library/Application Support/SkyGlide/MVP"
    if sys.argv[1:]==["--control-only"]:
        home = ROOT/"test-user"
    home.mkdir(parents=True,exist_ok=True,mode=0o700)
    if home.is_symlink() or home.stat().st_uid!=os.getuid() or home.stat().st_mode & 0o077:
        raise PermissionError("Private application directory required")
    ready,done = Event(),Event()
    with TemporaryDirectory() as profile, ThreadPoolExecutor(1) as worker:
        job = worker.submit(serve,ROOT,home,ready,done)
        ui = None
        try:
            while not job.done():
                NSRunLoop.mainRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(.025))
                if ready.is_set() and not ui:
                    url = "http://127.0.0.1:8766/control"
                    print("SkyGlide", url, flush=True)
                    if sys.argv[1:]==["--control-only"]:
                        ui = True
                    else:
                        ui = subprocess.Popen([str(CHROME),"--user-data-dir="+profile,"--no-first-run",
                            "--disable-sync","--disable-extensions","--no-default-browser-check",
                            "--window-size=1030,780","--app="+url],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                if isinstance(ui,subprocess.Popen) and ui.poll() is not None:
                    done.set()
        except KeyboardInterrupt:
            pass
        finally:
            done.set()
            while not job.done():
                NSRunLoop.mainRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(.025))
            if isinstance(ui,subprocess.Popen) and ui.poll() is None:
                ui.terminate()
                ui.wait(timeout=10)
        job.result()


if __name__=="__main__":
    main()
