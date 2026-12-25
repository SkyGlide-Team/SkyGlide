"""Software regression: real D HTTP channel + real C EventHost.

Reuses the team's existing C software fixture (no Windows/A native evidence).
No additional runtime mock or replacement implementation. The physical
acceptance cases must still be executed by the team on the actual Shared Host.
"""
import argparse
import json
import sys
from pathlib import Path
from threading import Thread
from time import monotonic, sleep
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer


def wait_for(predicate):
    deadline = monotonic() + 5
    while monotonic() < deadline:
        result = predicate()
        if result:
            return result
        sleep(.01)
    raise AssertionError("timed out waiting for actual software host state")


def run_case(after_save, browser=None):
    from check_c_handoff import setup, register_current_value
    from intelligence.event_host import EventHost
    from track_d import live_app_server as broker
    from track_d.local_control import APPROVAL_IDENTITY

    h, driver, previous_bridge = setup(None)
    host = EventHost(driver, poll_interval=.01)
    broker.LOCAL_CONTROL = None
    control = broker.bind_event_host(host, slots=previous_bridge.slots)
    assert control.bridge.c.host is host
    server = ThreadingHTTPServer(("127.0.0.1", 0), broker.Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    def call(path, body=None, *, origin=None, token=None):
        data = json.dumps(body or {}).encode("utf-8")
        headers = {"Content-Type": "application/json", "Origin": origin or base,
                   "X-Local-Control": broker.LOCAL_TOKEN if token is None else token}
        req = Request(base + "/control/" + path, data=data, headers=headers)
        with urlopen(req, timeout=5) as response:
            return json.load(response)
    try:
        # Existing fixture input and trusted slot ownership, using real EventHost.
        bridge = control.bridge
        epoch = bridge.input_started()
        outcome = bridge.submit_proposal(update_type="new",
                    parameters={"folder_name": "دراستي_4250"}, epoch=epoch, source="text")
        assert outcome["status"] == "submitted"
        register_current_value(h, bridge)
        host.start()
        action = wait_for(lambda: call("status")["approval"])
        assert action["can_approve"]
        # The trusted control origin must not serve the external SDK preview.
        try:
            urlopen(base + "/", timeout=5)
        except HTTPError as exc:
            assert exc.code == 404
        else:
            raise AssertionError("cloud preview was served at trusted origin")
        with urlopen(base + "/control", timeout=5) as response:
            assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
            html = response.read().decode()
            assert broker.LOCAL_TOKEN in html and "/control.js" in html and "esm.sh" not in html
        identity = {key: action[key] for key in APPROVAL_IDENTITY}
        # Cross-origin and unauthenticated requests must not reach C.
        for kwargs in ({"origin": "http://example.invalid"}, {"token": ""}):
            try:
                call("stop", **kwargs)
            except HTTPError as e:
                assert e.code == 403
            else:
                raise AssertionError("untrusted STOP reached the local endpoint")
        page = None
        try:
            if browser is not None:
                page = browser.new_page()
                page.goto(base + "/control")
                page.locator("#approve").wait_for(state="visible")
                if after_save:
                    page.locator("#approve").click()
                else:
                    assert h.env.artifacts == []
            elif after_save:
                assert call("approval", {"identity": identity, "approved": True})["accepted"]
            if after_save:
                wait_for(lambda: call("status")["status"] == "succeeded")
                assert len(h.env.artifacts) == 1
            else:
                assert h.env.artifacts == []
            if page is not None:
                page.locator("#stop").click()
                expected = ("تم الحفظ قبل الإيقاف" if after_save else
                            "أُغلقت بوابة التنفيذ؛ لا يوجد تأكيد للحفظ قبل الإيقاف.")
                from playwright.sync_api import expect
                expect(page.locator("#result")).to_have_text(expected, timeout=5000)
                assert page.locator("#result").inner_text() == expected
            # When using a browser this is an idempotent read of the already-closed gate.
            result = call("stop")
        finally:
            if page is not None:
                page.close()
        assert result["gate_closed"] and not result["requires_reconciliation"], result
        assert result["after_status"] == "cancelled", result
        assert result["verified_before_stop"] is after_save, result
        assert (result["message"] == "تم الحفظ قبل الإيقاف") is after_save, result
        assert len(h.env.artifacts) == int(after_save)
        assert h.env.history.count("save") == int(after_save)
        assert call("status")["approval"] is None
        assert call("stop") == result
        try:
            call("approval", {"identity": identity, "approved": True})
        except HTTPError as e:
            assert e.code == 409
        else:
            raise AssertionError("stale approval accepted after STOP")
        print(json.dumps({"case": "after_save" if after_save else "before_save",
                          "software_fixture_only": True, "same_event_host": True, "browser_click": browser is not None,
                          "artifacts": len(h.env.artifacts), "save_count": h.env.history.count("save"),
                          **result}, ensure_ascii=False))
    finally:
        host.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
        h.close()
        broker.LOCAL_CONTROL = None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--c-root", required=True, type=Path)
    parser.add_argument("--chromium", type=Path, help="Optional real Chromium executable for UI clicks")
    args = parser.parse_args()
    c_root = args.c_root.resolve()
    if not (c_root / "intelligence" / "event_host.py").is_file():
        parser.error("C checkout must contain intelligence/event_host.py")
    sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(c_root),
                    str(c_root / "tests" / "track_c")]
    if args.chromium:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=str(args.chromium), headless=True)
            try:
                run_case(False, browser)
                run_case(True, browser)
            finally:
                browser.close()
    else:
        run_case(False)
        run_case(True)


if __name__ == "__main__":
    main()
