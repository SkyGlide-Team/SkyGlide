"""Opt-in Track C supervisor over the pinned D public slot and control APIs."""
from http.server import ThreadingHTTPServer
from threading import Thread
from time import monotonic, sleep


class Slots:
    def __init__(self, session_id, task_id):
        from track_d.intent_bridge import TaskSlots
        self.actual = TaskSlots(session_id, task_id, "bookmarks.create_folder")
        self.owns = self.actual.owns
        self._evidence = set()

    def owns_evidence(self, sid, tid, ref):
        return (sid, tid, ref) in self._evidence

    def submit(self, host, runtime, binding_ready, name):
        binding_ready.clear()
        try:
            epoch = host.begin_input()
            store = self.actual
            event = store.prepare(update_type="modify" if store.revision else "new",
                                  parameters={"folder_name": name}, source="text")
            receipt = host.submit_intent(event, input_epoch=epoch)
            if not store.commit(event, accepted=receipt.decision.status == "accepted_fixture"):
                raise RuntimeError("D slot commit refused")
            ref = event["parameters"]["folder_name"]
            view = host.view()
            if view.intent_revision != store.revision or store.resolve(ref) != name:
                raise RuntimeError("D/C binding mismatch")
            self._evidence.add((store.session_id, store.task_id, ref))
            runtime.set_intent(view.intent_revision, view.plan_revision, ref, store.resolve(ref))
            binding_ready.set()
        except BaseException:
            host.stop()
            self.actual.close()
            raise


def supervised_stop(host, slots, report, args):
    from track_d import live_app_server as broker
    saved = args.scenario == "stop-after-save"
    expected = "succeeded" if saved else "action_pending"
    view = host.view()
    if view.status != expected or view.requires_reconciliation or view.faulted:
        raise RuntimeError("unexpected STOP checkpoint")
    control = broker.bind_event_host(host, slots=slots.actual)
    try:
        if control.bridge.c.host is not host:
            raise RuntimeError("D attached to a different host")
        if args.mock:
            result = control.stop()
        else:
            result = _stop_page(broker, control)
        if (not slots.actual.closed or not result["gate_closed"] or result["requires_reconciliation"]
                or result["faulted"] or result["verified_before_stop"] is not saved
                or host.view().approval_proposal is not None):
            raise RuntimeError("D STOP did not settle")
        report.update(local_stop=result, status_after_stop=host.view().status,
                      same_event_host=True, d_stop="local_call" if args.mock else "loopback_ui")
    finally:
        broker.LOCAL_CONTROL = None


def _stop_page(broker, control):
    class StopOnly(broker.Handler):
        def do_POST(self):
            if self.path not in {"/control/status", "/control/stop"}:
                self.reply(403, {"error": "stop_only"})
                return
            super().do_POST()

        def reply(self, status, payload):
            if isinstance(payload, dict) and "approval" in payload:
                payload = dict(payload, approval=None)
            return super().reply(status, payload)

    with ThreadingHTTPServer(("127.0.0.1", 0), StopOnly) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            print(f"Open http://127.0.0.1:{server.server_port}/control in a separate browser window.")
            print("Click STOP. Check the Arabic status. Leave the test window intact.", flush=True)
            deadline = monotonic() + 120
            while monotonic() < deadline:
                result = control.status()["stop"]
                if result is not None:
                    print(result["message"], flush=True)
                    if input("Type DISPLAYED after checking the page: ").strip() != "DISPLAYED":
                        raise RuntimeError("D display not confirmed")
                    return result
                sleep(.05)
            raise TimeoutError("D STOP not received")
        finally:
            server.shutdown()
            thread.join(3)
