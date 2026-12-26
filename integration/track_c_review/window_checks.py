"""A WindowStream and C control lifecycle with synthetic RGB and software UI."""
from contextlib import contextmanager
from threading import Event
from time import monotonic_ns
import unittest
from unittest.mock import patch

from PIL import Image
from skyglide import stream
from intelligence import RuntimeDriver
from intelligence.event_host import EventHost
from intelligence.window_changes import WindowChanges
from test_event_host import wait_until
from test_runtime_interruptions import LocalPort
from test_wire_integration import Harness


class StreamTests(unittest.TestCase):
    def setUp(self):
        self.grant = Event()
        self.grant.set()
        self.color = 1

        @contextmanager
        def source(*args, **kwargs):
            yield lambda: (Image.new("RGB", (64, 40), self.color), monotonic_ns())

        self.enterContext(patch.object(stream, "_open_source", source))
        self.live = self.enterContext(stream.WindowStream(17, consent=self.grant.is_set, fps=30))
        self.h = Harness(start="dialog")
        self.addCleanup(self.h.close)
        self.h.env.name = "slot_001"
        self.assertEqual(self.h.intent().status, "accepted_fixture")
        self.watch = WindowChanges(self.live, native_window=17, grant=lambda *ids:
            self.grant.is_set() and ids == ("session_001", "task_001", "win_001", 17))
        self.host = EventHost(RuntimeDriver(self.h.session, LocalPort(self.h)), poll_interval=.01,
                              window_changes=self.watch)
        self.addCleanup(self.host.close)

    def test_change_revokes_proposal_recovery_requires_new_structure(self):
        self.host.start()
        old = wait_until(lambda: self.host.view().approval_proposal)
        wait_until(lambda: self.watch.duplicates >= 2)
        self.assertEqual(self.h.env.serial, 1)
        self.h.env.hide.update(("name_input", "save"))
        start = monotonic_ns()
        self.color += 1
        wait_until(lambda: self.host.view().status == "no_plan")
        latency = monotonic_ns() - start
        self.assertFalse(self.host.approve(self.h.decision(old)))
        self.h.env.hide.clear()
        self.color += 1
        new = wait_until(lambda: self.host.view().approval_proposal)
        self.assertNotEqual(old["observation_id"], new["observation_id"])
        self.grant.clear()
        wait_until(lambda: self.host.view().status == "cancelled")
        self.assertTrue(self.host.close())
        self.assertIsNone(self.live.latest())
        self.assertIsNone(self.watch._digest)
        self.assertEqual(self.h.env.history, [])
        print(f"Software RGB change to structural block {latency/1e6:.1f} ms, "
              f"{self.watch.refreshes} refreshes, {self.watch.duplicates} identical frames skipped")

    def test_semantic_band_never_masks_window_change(self):
        from intelligence.semantic_stream import SemanticStream, VisualHint
        images = []
        def infer(frame, previous, cancelled):
            images.append((frame.width, frame.height, frame.rgb))
            return (VisualHint("hint"),)
        scope = lambda *_: self.grant.is_set()
        pipe = SemanticStream(infer, labels=["hint"], authorize=scope,
                              interval_s=.01, content_rows=(2, 2, 1, 2))
        self.addCleanup(pipe.close)
        def frame(seq, data):
            return stream.WindowFrame(17, seq, monotonic_ns(), 2, len(data)//6, data)
        session = self.h.session
        self.watch.semantics = pipe
        first = frame(1, b"a"*6+b"b"*6)

        def fresh_test_frames():
            yield first
            # A coarse host clock can stamp eagerly built frames identically.
            wait_until(lambda: monotonic_ns() > first.captured_at_ns)
            yield frame(2, b"x"*6+b"b"*6)

        frames = fresh_test_frames()
        with patch.object(self.live, "latest", side_effect=lambda **_: next(frames)):
            self.assertFalse(self.watch.poll(session))
            wait_until(pipe.context)
            with patch.object(session, "invalidate_observation", return_value=True) as invalidate:
                self.assertTrue(self.watch.poll(session))
                invalidate.assert_called_once()
        self.assertEqual(images, [(2, 1, b"b"*6)])
        self.assertTrue(pipe.context())
        pipe.offer(session, frame(3, b"x"*18), changed=True)
        self.assertFalse(pipe.context())
        pipe.offer(session, frame(4, b"x"*6+b"b"*6), changed=True)
        wait_until(pipe.context)
        self.assertEqual(pipe.calls, 2)
        self.grant.clear()
        self.assertFalse(pipe.context())
        pipe.offer(session, frame(5, b"x"*12), changed=True)
        self.grant.set()
        self.assertFalse(pipe.context())
        self.assertEqual(pipe.calls, 2)

    def test_sustained_loss_bounded_until_trusted_refresh(self):
        self.h.env.hide.update(("name_input", "save"))
        self.host.start()
        wait_until(lambda: self.host.view().status == "no_plan")
        for n in range(1, 6):
            self.color += 1
            wait_until(lambda: self.watch.refreshes + self.watch.suppressed >= n)
            wait_until(lambda: self.host.view().status == "no_plan")
        self.assertEqual(self.h.env.serial, 4)
        self.assertEqual(self.h.env.history, [])
        self.h.env.hide.clear()
        self.host.request_refresh()
        wait_until(lambda: self.host.view().approval_proposal)

    def test_capture_stall_closes_pending_approval(self):
        self.host.start()
        old = wait_until(lambda: self.host.view().approval_proposal)
        self.live.revoke()
        wait_until(lambda: self.host.view().status == "cancelled")
        self.assertFalse(self.host.approve(self.h.decision(old)))

    def test_a_point_decoder_can_only_supply_a_hypothesis(self):
        from skyglide.visual_probe import decode_point
        from intelligence.control_context import ControlContext, visual_hint
        point = decode_point('{"x":22,"y":33}', 960, 640)
        self.h.session._control_context = ControlContext({"save":"editor"}, lambda m: [
            visual_hint(m, point=point, control_id="save", container="editor", confidence=.99)])
        self.host.start()
        wait_until(lambda: self.host.view().status == "no_plan")
        self.assertIsNone(self.host.view().approval_proposal)
        self.assertEqual(self.h.env.history, [])

    def test_foreign_window_stops_before_any_dispatch(self):
        self.watch._window = 19
        self.watch._grant = lambda *_: True
        with self.assertRaises(ValueError):
            self.host.start()
        self.assertEqual(self.host.view().status, "cancelled")
        self.assertEqual(self.h.env.history, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
