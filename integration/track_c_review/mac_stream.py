"""Run the existing native SemanticStream trial with a macOS main run loop."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import runpy
import sys

import AppKit
import objc
from Foundation import NSRunLoop, NSDate

lab=Path(__file__).resolve().parents[2]/"evaluation/track_c/live"


def run():
    with objc.autorelease_pool():
        sys.path.insert(0,str(lab))
        sys.argv.insert(1,"--native")
        runpy.run_path(str(lab/"stream_trial.py"),run_name="__main__")


if __name__=="__main__":
    AppKit.NSApplication.sharedApplication()
    with ThreadPoolExecutor(max_workers=1) as pool:
        job=pool.submit(run)
        while not job.done():
            NSRunLoop.mainRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(.025))
        job.result()
