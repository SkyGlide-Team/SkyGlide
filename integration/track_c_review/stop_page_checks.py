"""Test C's supervised D page on the shared host with a software Chrome port."""
import json
from threading import Thread
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from queue import Queue
from track_d import live_app_server as broker
from track_d.local_control import APPROVAL_IDENTITY
from check_c_handoff import setup, register_current_value
from check_event_host_control import wait_for
from intelligence.event_host import EventHost
from d_acceptance import _stop_page


def main():
    harness, driver, bridge = setup(None)
    host = EventHost(driver, poll_interval=.01)
    control = broker.bind_event_host(host, slots=bridge.slots)
    addresses = Queue()
    received = []
    def display(line, **kwargs):
        if line.startswith("Open "):
            addresses.put(line.split()[1])
    def page():
        with patch("d_acceptance.print", display), patch("builtins.input", return_value="DISPLAYED"):
            received.append(_stop_page(broker, control))
    try:
        # Rehearse the audio adapter boundary without credentials or media.
        live = control.bridge
        assert live.c.host is host and live.slots is bridge.slots
        epoch = live.input_started()
        result = live.final_user_transcript("سوي مجلد في المفضلة اسمه مجلد_١", epoch=epoch)
        assert result["status"] == "submitted" and result["message"]["source"] == "voice"
        register_current_value(harness, live)
        host.start()
        wait_for(lambda: host.view().approval_proposal)
        old = control.status()["approval"]
        assert old["folder_name"] == "مجلد_١" and old["can_approve"]
        pending = live.input_started()
        assert control.status()["approval"] is None
        assert live.final_user_transcript("سميه قديم", epoch=epoch)["status"] == "ignored_stale_or_closed"
        assert live.final_user_transcript("هناك", epoch=pending)["status"] == "clarify"
        try:
            control.approve({k:old[k] for k in APPROVAL_IDENTITY}, approved=True)
        except ValueError as error:
            assert str(error) == "stale_approval"
        else:
            raise AssertionError("stale Save survived input onset")
        pending = live.input_started()
        thread = Thread(target=page, daemon=True)
        thread.start()
        base = addresses.get(timeout=5)
        with urlopen(base, timeout=5) as response:
            assert broker.LOCAL_TOKEN in response.read().decode()
        def call(path):
            req = Request(base + "/" + path, data=b"{}", headers={
                "Content-Type":"application/json", "Origin":base.removesuffix("/control"),
                "X-Local-Control":broker.LOCAL_TOKEN})
            with urlopen(req, timeout=5) as response:
                return json.load(response)
        assert call("status")["approval"] is None
        try:
            call("approval")
        except HTTPError as exc:
            assert exc.code == 403
        else:
            raise AssertionError("STOP-only handler accepted approval")
        call("stop")
        thread.join(5)
        assert received[0]["gate_closed"] and not received[0]["verified_before_stop"]
        assert live.final_user_transcript("سميه مصادري", epoch=pending)["status"] == "ignored_stale_or_closed"
        assert live.slots.closed and not host.view().faulted and "save" not in harness.env.history
        assert not harness.env.artifacts and host.view().status == "cancelled"
        print("Supervised D STOP page passed with no Save.")
    finally:
        host.close()
        broker.LOCAL_CONTROL = None
        harness.close()


if __name__ == "__main__":
    main()
