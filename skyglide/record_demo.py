"""Record a selected Windows window using the Track A recorder."""

import argparse
from ctypes import byref
from ctypes.wintypes import DWORD, HWND, LPDWORD
from pathlib import Path
from threading import Event
from time import sleep

from .recording import record_window


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=int, default=30, choices=range(1, 61),
                        metavar="1-60")
    args = parser.parse_args()

    from sys import platform
    if platform != "win32":
        parser.error("This entry point requires a Windows desktop session.")
    from ctypes import WinDLL
    from localdive.perception.win32 import Win32Windows

    windows = [window for window in Win32Windows().windows()
               if window.pid and not window.elevated]
    if not windows:
        parser.exit(1, "No eligible windows in this desktop session.\n")
    for window in windows:
        print(f"{window.id}: {window.title}")
    chosen = input("Enter the HWND of the synthetic window to record: ").strip()
    target = next((window for window in windows if str(window.id) == chosen), None)
    if target is None:
        parser.exit(1, "That window was not listed.\n")
    notice = f"Record only {target.title!r} for {args.seconds} seconds? Type RECORD: "
    if input(notice).strip() != "RECORD":
        return
    active, stop = Event(), Event()
    active.set()
    print("Switch to the selected window within five seconds and keep it in the foreground.", flush=True)
    window_process = WinDLL("user32").GetWindowThreadProcessId
    window_process.argtypes = (HWND, LPDWORD)
    window_process.restype = DWORD

    def consent():
        pid = DWORD()
        return (active.is_set() and bool(window_process(target.id, byref(pid)))
                and pid.value == target.pid)

    try:
        sleep(5)
        demo = record_window(target.id, args.output, consent=consent, stop=stop,
                             max_seconds=args.seconds)
    except KeyboardInterrupt:
        active.clear()
        stop.set()
        parser.exit(130, "\nRecording cancelled.\n")
    except (PermissionError, RuntimeError, OSError) as exc:
        parser.exit(1, f"Recording failed: {exc}\n")
    print(f"{demo.frame_count} frames\nVideo: {demo.video}\nManifest: {demo.manifest}")


if __name__ == "__main__":
    main()
