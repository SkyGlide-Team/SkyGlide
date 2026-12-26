"""Session-local, bounded metadata history. Never an authority or a raw transcript.

Only typed control events enter this history. No screen/audio/text, slot values,
model output, action arguments or exception messages are retained. No disk IO.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum
from threading import Lock
from time import monotonic_ns


class EventKind(str, Enum):
    INPUT_ONSET = "input_onset"
    INTENT_ACCEPTED = "intent_accepted"
    INTENT_REJECTED = "intent_rejected"
    APPROVAL_ACCEPTED = "approval_accepted"
    APPROVAL_REJECTED = "approval_rejected"
    STOP = "stop"
    OBSERVATION_REFRESH = "observation_refresh"
    ACTION_STARTED = "action_started"
    SETTLEMENT_OVERDUE = "settlement_overdue"
    APPROVAL_REQUIRED = "approval_required"
    EFFECT_VERIFIED = "effect_verified"
    EFFECT_UNVERIFIED = "effect_unverified"
    STATE_CHANGED = "state_changed"
    HOST_FAULT = "host_fault"


@dataclass(frozen=True, slots=True)
class ContextEvent:
    sequence: int
    elapsed_ns: int
    kind: EventKind
    input_epoch: int
    intent_revision: int
    plan_revision: int


class RollingContext:
    """Bounded per-task recall of event metadata; history cannot assert facts."""
    def __init__(self, capacity: int = 128):
        if type(capacity) is not int or not 1 <= capacity <= 4096:
            raise ValueError("invalid history capacity")
        self._events = deque(maxlen=capacity)
        self._sequence = 0
        self._revision = 0
        self._origin = monotonic_ns()
        self._lock = Lock()

    def append(self, kind: EventKind, *, input_epoch: int,
               intent_revision: int, plan_revision: int) -> ContextEvent:
        if not isinstance(kind, EventKind):
            raise TypeError("typed event required")
        if any(type(n) is not int or n < 0 for n in
               (input_epoch, intent_revision, plan_revision)):
            raise ValueError("revision counters must be nonnegative integers")
        with self._lock:
            self._sequence += 1
            self._revision = max(self._revision, intent_revision)
            item = ContextEvent(self._sequence, monotonic_ns() - self._origin,
                                kind, input_epoch, intent_revision, plan_revision)
            self._events.append(item)
            return item

    def recall(self, *, limit: int = 16, kind: EventKind | None = None,
               intent_revision: int | None = None) -> tuple[ContextEvent, ...]:
        """Chronological filtered tail. Supply current intent_revision for
        current-intent recall. Unfiltered history may include old revisions.
        Never used as current UI evidence."""
        if type(limit) is not int or not 1 <= limit <= 4096:
            raise ValueError("invalid recall limit")
        if kind is not None and not isinstance(kind, EventKind):
            raise TypeError("typed event required")
        if intent_revision is not None and (type(intent_revision) is not int or intent_revision < 0):
            raise ValueError("invalid revision")
        with self._lock:
            return tuple(e for e in self._events
                         if (kind is None or e.kind == kind)
                         and (intent_revision is None or e.intent_revision == intent_revision))[-limit:]

    def decision_context(self, *, limit: int = 12) -> dict:
        """Bounded typed event recall; no raw values, facts or old approvals."""
        if type(limit) is not int or not 1 <= limit <= 4096:
            raise ValueError("invalid recall limit")
        with self._lock:
            recent = tuple(self._events)[-limit:]
            revision = self._revision
        return {"current_revision": revision,
                "recent_events": [e.kind.value for e in recent if e.intent_revision == revision],
                "prior_revision_events": sum(e.intent_revision != revision for e in recent)}

    def clear(self) -> None:
        """Remove retained events without reusing event sequence numbers."""
        with self._lock:
            self._events.clear()
            self._revision = 0
