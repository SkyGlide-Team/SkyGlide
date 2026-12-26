"""One consumer of A's WindowStream. Pixels can invalidate, never authorize."""
from hashlib import sha256
from time import monotonic_ns


class WindowChanges:
    """Bind one live A stream to one host. The host owns the stream context.

    The trusted nonblocking grant checks session, task, wire and native window
    ownership. A remains responsible for validating the target at native start.
    """
    def __init__(self, stream, *, native_window, grant, max_age_ms=450, retries=3, semantics=None):
        self.semantics = semantics
        if (type(native_window) is not int or native_window <= 0 or
                type(max_age_ms) is not int or not 1 <= max_age_ms <= 1000 or
                type(retries) is not int or not 1 <= retries <= 10):
            raise ValueError("invalid stream policy")
        self._stream, self._window, self._grant = stream, native_window, grant
        self._age, self._limit = max_age_ms, retries
        self._sequence = self._stamp = self._attempts = 0
        self._progress = self._digest = None
        self._revoked = False
        self.frames = self.skipped = self.duplicates = self.refreshes = self.suppressed = 0
        self.max_lag_ns = 0

    def allowed(self, session):
        return not self._revoked and self._grant(
            session.session_id, session.task_id, session.window_id, self._window) is True

    def revoke(self):
        self._revoked = True
        self._digest = None
        if self.semantics:
            self.semantics.close()
        self._stream.revoke()

    def poll(self, session):
        if not self.allowed(session):
            raise PermissionError("window grant ended")
        frame = self._stream.latest(after_sequence=self._sequence, max_age_ms=self._age)
        if frame is None:
            if not self._stamp or monotonic_ns() - self._stamp > self._age * 1_000_000:
                raise TimeoutError("missing live stream baseline or heartbeat")
            return False
        lag = monotonic_ns() - frame.captured_at_ns
        if (frame.window_id != self._window or frame.sequence <= self._sequence or
                not 0 <= lag <= self._age * 1_000_000 or frame.captured_at_ns <= self._stamp or
                not 0 < frame.width * frame.height <= 16777216 or min(frame.width, frame.height) <= 0 or
                len(frame.rgb) != frame.width * frame.height * 3):
            raise ValueError("invalid stream evidence")
        self.frames += 1
        self.max_lag_ns = max(self.max_lag_ns, lag)
        self.skipped += frame.sequence - self._sequence - 1
        self._sequence, self._stamp = frame.sequence, frame.captured_at_ns
        signature = (frame.width, frame.height, sha256(frame.rgb).digest())
        if not self.allowed(session):
            raise PermissionError("window grant ended")
        previous, self._digest = self._digest, signature
        if self.semantics:
            self.semantics.offer(session, frame, changed=previous != signature)
        if previous is None:
            return False
        if previous == signature:
            self.duplicates += 1
            return False
        state = session.snapshot()
        progress = (state.intent_revision, state.verified_actions)
        if progress != self._progress:
            self._progress, self._attempts = progress, 0
        if state.status in {"no_plan", "budget_exhausted"}:
            if self._attempts >= self._limit:
                self.suppressed += 1
                return False
            self._attempts += 1
        if session.invalidate_observation():
            self.refreshes += 1
            return True
        return False
