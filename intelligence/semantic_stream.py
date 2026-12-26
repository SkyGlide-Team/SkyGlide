"""Task-local visual hypotheses. No images or model text enter task storage."""
from collections import deque
from dataclasses import dataclass, replace
from hashlib import sha256
from threading import Condition, Thread
from time import monotonic_ns


@dataclass(frozen=True, slots=True)
class VisualHint:
    label: str
    # Coarse region, never a clickable coordinate.
    region: int | None = None


class SemanticStream:
    """One running call, one replaceable pending frame, finite local vocab.

    infer(frame, previous_hints, cancelled) runs away from control and capture.
    Only trusted local processors may be installed. A non-cooperative provider
    may finish a running call after revocation, but it cannot publish.
    """
    def __init__(self, infer, *, labels, authorize, max_age_s=2., interval_s=.3, max_calls=120,
                 content_rows=None):
        # Optional host-fixed (width, height, top, bottom) in physical pixels.
        # This affects hints only. WindowChanges still hashes the entire frame.
        if content_rows is not None and not (
                type(content_rows) is tuple and len(content_rows)==4 and
                all(type(x) is int for x in content_rows) and content_rows[0]>0 and
                0 <= content_rows[2] < content_rows[3] <= content_rows[1]):
            raise ValueError("invalid semantic rows")
        self._rows = content_rows
        self._digest = None
        self.published_ns = 0
        self._labels = frozenset(labels)
        if (not self._labels or len(self._labels) > 128 or
                any(type(x) is not str or not 1 <= len(x) <= 64 for x in self._labels)
                or not .01 <= max_age_s <= 10 or not .01 <= interval_s <= 10
                or type(max_calls) is not int or not 1 <= max_calls <= 1000):
            raise ValueError("invalid semantic budget")
        self._infer, self._authorize = infer, authorize
        self._age, self._interval = int(max_age_s * 1e9), int(interval_s * 1e9)
        self._limit = max_calls
        self._cv = Condition()
        self._tail = deque(maxlen=8)
        self._work = self._worker = self._session = self._latest = None
        self._closed = False
        self._next = self._last_offer = self._sequence = 0
        self._window = None
        self.calls = self.accepted = self.coalesced = self.stale = self.errors = 0
        self.last_latency_ms = 0.

    @staticmethod
    def _generation(session):
        s = session.snapshot()
        if s.status in {"grounding_intent", "paused", "cancelled", "awaiting_intent"}:
            return None
        return (s.input_epoch, s.intent_revision, s.verified_actions, s.failed_actions,
                s.in_flight_action_id, s.plan_revision)

    def offer(self, session, frame, *, changed):
        generation = self._generation(session)
        with self._cv:
            if self._session is not None and session is not self._session:
                raise ValueError("semantic stream cannot span tasks")
            if self._closed:
                return
            self._session = session
            if generation is None or self._authorize(session, frame.window_id) is not True:
                self._work = self._latest = self._digest = None
                self._tail.clear()
                return
            if self._window is None:
                self._window = frame.window_id
            if self._window != frame.window_id or frame.sequence <= self._sequence:
                self.stale += 1
                return
            self._sequence = frame.sequence
            if self._rows:
                width, height, top, bottom = self._rows
                if (frame.width, frame.height) != (width, height):
                    self._tail.clear()
                    self._work = self._latest = self._digest = None
                    return
                data = frame.rgb[3*width*top:3*width*bottom]
                digest = sha256(data).digest()
                changed = digest != self._digest
                self._digest = digest
                frame = replace(frame, rgb=data, height=bottom-top)
            if self._latest and self._latest[0][:2] != generation[:2]:
                self._tail.clear()
            # On a static view reacquire evidence after expiry or a failed
            # sample. Never refresh age by merely seeing the same pixels.
            if (self._latest and generation == self._latest[0] and not changed
                    and frame.captured_at_ns - self._last_offer < self._age):
                return
            self._last_offer = frame.captured_at_ns
            self._latest = (generation, frame.sequence)
            if self.calls >= self._limit:
                return
            self.coalesced += int(self._work is not None)
            self._work = self._latest, frame
            if self._worker is None:
                self._worker = Thread(target=self._run, name="skyglide-c-vision", daemon=True)
                self._worker.start()
            self._cv.notify()

    def _valid(self, key, frame):
        with self._cv:
            if self._closed or self._latest != key:
                return False
        return (0 <= monotonic_ns() - frame.captured_at_ns <= self._age
                and self._generation(self._session) == key[0]
                and self._authorize(self._session, frame.window_id) is True)

    def context(self):
        """Read-only ordered tail. The most recent *changed* frame must be current."""
        if self._session is None:
            return ()
        generation = self._generation(self._session)
        with self._cv:
            if (self._closed or not generation or not self._tail
                    or self._tail[-1][0] != self._latest or generation != self._latest[0]
                    or self._authorize(self._session, self._tail[-1][2]) is not True):
                return ()
            now = monotonic_ns()
            return tuple(hints for _, stamp, _, hints in self._tail if now-stamp <= self._age)

    def _consume(self, key, frame):
        def cancelled():
            return not self._valid(key, frame)
        if cancelled():
            self.stale += 1
            return
        with self._cv:
            previous = tuple(row[3] for row in self._tail if monotonic_ns()-row[1] <= self._age)
            self.calls += 1
            self._next = monotonic_ns() + self._interval
        hints = self._infer(frame, previous, cancelled)
        if (type(hints) is not tuple or len(hints) > 16 or
                any(type(h) is not VisualHint or h.label not in self._labels or
                    (h.region is not None and (type(h.region) is not int or not 0 <= h.region < 9))
                    for h in hints)):
            raise ValueError("unknown visual semantics")
        if cancelled():
            self.stale += 1
            return
        with self._cv:
            if self._latest != key or self._closed:
                self.stale += 1
                return
            self._tail.append((key, frame.captured_at_ns, frame.window_id, hints))
            self.published_ns = monotonic_ns()
            self.last_latency_ms = (self.published_ns - frame.captured_at_ns) / 1e6
            self.accepted += 1

    def _run(self):
        while True:
            with self._cv:
                self._cv.wait_for(lambda: self._closed or self._work is not None)
                if self._closed:
                    return
                delay = self._next - monotonic_ns()
                if delay > 0:
                    self._cv.wait(delay / 1e9)
                    continue
                work, self._work = self._work, None
            try:
                self._consume(*work)
            except Exception:
                self.errors += 1
            finally:
                del work

    def close(self):
        with self._cv:
            self._closed = True
            self._work = self._latest = self._digest = None
            self._tail.clear()
            self._cv.notify_all()


class ControlRegions:
    """Locate visually populated UI regions from already attested control boxes.

    No OCR or model required. Empty, uniform or mismatched crops abstain.
    """
    def __init__(self, observation):
        self._read = observation

    def __call__(self, frame, previous, cancelled):
        from PIL import Image
        obs = self._read()
        if not obs or (frame.width, frame.height) != (obs["screen_size"]["width"], obs["screen_size"]["height"]):
            return ()
        image = Image.frombytes("RGB", (frame.width, frame.height), frame.rgb)
        result = []
        for element in obs["elements"][:16]:
            if cancelled():
                return ()
            x, y, right, bottom = element["bbox"]
            if not element["enabled"] or not (0 <= x < right <= frame.width and 0 <= y < bottom <= frame.height):
                continue
            low, high = image.crop((x, y, right, bottom)).convert("L").getextrema()
            if high-low >= 24:
                col = 3*(right+x)//(2*frame.width)
                row = 3*(bottom+y)//(2*frame.height)
                result.append(VisualHint(element["control_id"], row*3+col))
        return tuple(result)


class PointHints:
    """Local frame processor using A's strict decoder and optional Deixis prompt.

    A host-reviewed target description is fixed at construction. A model can
    only return a coarse region or abstain. No click, no UI text interpolation.
    """
    def __init__(self, infer_local, *, target, label, absent_label=None, deixis=False):
        if not all(type(v) is str and v.strip() and len(v)<=128 for v in (target,label)):
            raise ValueError("invalid target description")
        self.infer = infer_local
        self.label, self.absent_label = label, absent_label
        if deixis:
            from localdive.grounding.deixis import build_deixis_prompt
            self.prompt = build_deixis_prompt(target)
        else:
            self.prompt = ('Locate the enabled button labeled "' + target + '" in the active view. '
                'If absent return {"not_found":true}. Otherwise return only {"x":integer,"y":integer} '
                'with center coordinates normalized to 0..1000, top left origin.')

    def __call__(self, frame, previous, cancelled):
        from PIL import Image
        from skyglide.visual_probe import decode_point
        if cancelled():
            return ()
        image = Image.frombytes("RGB",(frame.width,frame.height),frame.rgb)
        reply = self.infer(self.prompt,image)
        if cancelled():
            return ()
        point = decode_point(reply,frame.width,frame.height)
        if point is None:
            return (VisualHint(self.absent_label),) if self.absent_label else ()
        x,y = point
        return (VisualHint(self.label,3*(3*y//frame.height)+3*x//frame.width),)
