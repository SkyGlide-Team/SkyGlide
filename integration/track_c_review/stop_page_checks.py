"""Test C's supervised D page on the shared host with a software Chrome port."""
import json
from threading import Thread
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from queue import Queue
from track_d import live_app_server as broker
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
        epoch = bridge.input_started()
        bridge.submit_proposal(update_type="new", parameters={"folder_name":"مجلد_١"},
                               epoch=epoch, source="text")
        register_current_value(harness, bridge)
        host.start()
        wait_for(lambda: host.view().approval_proposal)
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
        assert not harness.env.artifacts and host.view().status == "cancelled"
        print("Supervised D STOP page passed with no Save.")
    finally:
        host.close()
        broker.LOCAL_CONTROL = None
        harness.close()


if __name__ == "__main__":
    main()
