"""Event-driven Track C host over the existing RuntimeDriver/WireSession.

A single worker owns tick/refresh; trusted local controls use the existing
revision gate directly, without waiting in a planner/model queue. No new
wire contract, new runtime methods, parallel native actions or model authority.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from threading import Condition, Event, Thread, current_thread
from time import monotonic

from .rolling_context import EventKind, RollingContext
from .runtime_driver import RuntimeDriver, Tick


@dataclass(frozen=True, slots=True)
class HostView:
    status: str
    intent_revision: int
    plan_revision: int
    input_epoch: int
    requires_reconciliation: bool
    approval_proposal: dict | None
    faulted: bool


class EventHost:
    """One host per task. A and D retain their existing trust boundaries.

    Trusted callers signal input onset BEFORE speech interpretation, then
    submit the existing v0.3 message and returned epoch. STOP is a direct
    call, not a queued intent. Only this worker may drive its RuntimeDriver.
    A capture/start/poll contracts still apply; OS APIs with thread affinity
    need A's existing runtime-owned affinity adapter.
    """

    def __init__(self, driver: RuntimeDriver, *, poll_interval: float = .05,
                 history_capacity: int = 128, history: RollingContext | None = None, window_changes=None):
        if not .005 <= poll_interval <= 1:
            raise ValueError("poll interval out of range")
        self._driver = driver
        self._history = (history if history is not None else
                         getattr(driver.session, "history", None) or RollingContext(history_capacity))
        self._poll = poll_interval
        self._cv = Condition()
        self._wake = 0
        self._controls = 0
        self._refresh_requested = False
        self._closing = False
        self._faulted = False
        self._worker: Thread | None = None
        self._changes = window_changes
        self._monitor = None
        self._end = Event()
        self._tick: Tick | None = None

    @property
    def history(self) -> RollingContext:
        return self._history

    def _record(self, kind, snapshot=None):
        s = snapshot if snapshot is not None else self._driver.session.snapshot()
        self._history.append(kind, input_epoch=s.input_epoch,
                             intent_revision=s.intent_revision, plan_revision=s.plan_revision)

    def _signal(self, *, control=False, refresh=False):
        with self._cv:
            self._wake += 1
            if control:
                self._controls += 1
                self._tick = None
                self._refresh_requested = False
            if refresh and not self._closing:
                self._refresh_requested = True
            self._cv.notify_all()

    def _require_open(self):
        with self._cv:
            if self._closing or self._faulted:
                raise RuntimeError("host closed or faulted")

    def start(self):
        with self._cv:
            if self._closing or self._faulted or self._worker is not None:
                raise RuntimeError("host is single-use")
            if self._changes is not None:
                # Read the baseline before allowing any proposal.
                try:
                    self._changes.poll(self._driver.session)
                except Exception:
                    self._changes.revoke()
                    self.stop()
                    raise
                self._monitor = Thread(target=self._watch, name="skyglide-c-window", daemon=True)
                self._monitor.start()
            self._worker = Thread(target=self._run, name="skyglide-c-task", daemon=True)
            self._worker.start()

    def _watch(self):
        try:
            while not self._end.wait(self._poll):
                if self._changes.poll(self._driver.session):
                    self._signal(control=True, refresh=True)
        except Exception:
            if not self._end.is_set():
                self.stop()
        finally:
            self._changes.revoke()

    def begin_input(self) -> int:
        self._require_open()
        # The existing gate invalidates old leases synchronously.
        epoch = self._driver.begin_input()
        self._signal(control=True)
        self._record(EventKind.INPUT_ONSET)
        return epoch

    def submit_intent(self, payload: dict, *, input_epoch: int):
        self._require_open()
        try:
            receipt = self._driver.submit_intent(payload, input_epoch=input_epoch)
        except (ValueError, TypeError, KeyError):
            self._record(EventKind.INTENT_REJECTED)
            self._signal()
            raise
        accepted = receipt.decision.status in {"accepted_fixture", "cancelled"}
        self._record(EventKind.INTENT_ACCEPTED if accepted else EventKind.INTENT_REJECTED)
        self._signal(control=accepted)
        return receipt

    def approve(self, decision: dict) -> bool:
        self._require_open()
        accepted = self._driver.session.approve(decision)
        self._record(EventKind.APPROVAL_ACCEPTED if accepted else EventKind.APPROVAL_REJECTED)
        self._signal(control=accepted)
        return accepted

    def stop(self):
        self._end.set()
        # Not queued behind capture, polling, or neural reasoning.
        try:
            return self._driver.stop()
        finally:
            self._signal(control=True)
            self._record(EventKind.STOP)

    def notify_runtime_result(self):
        """Optional low-latency wakeup. Existing A ports can simply be polled."""
        self._signal()

    def request_refresh(self):
        """Trusted host/UI refresh, coalesced. Not one event per video frame."""
        self._require_open()
        if self._driver.session.invalidate_observation():
            self._signal(control=True, refresh=True)

    def view(self) -> HostView:
        """Display only. Existing session must still validate exact approval."""
        with self._cv:
            tick, control, faulted = self._tick, self._controls, self._faulted
        s = self._driver.session.snapshot()
        with self._cv:
            still_current = control == self._controls and tick is self._tick
        proposal = tick.proposal if still_current and tick and tick.status == "approval_or_refresh_required" else None
        if (proposal is None or not proposal.get("requires_approval") or
                s.status != "action_pending" or s.in_flight_action_id or
                proposal["intent_revision"] != s.intent_revision or
                proposal["plan_revision"] != s.plan_revision or
                not self._driver.session.current_approval(proposal)):
            proposal = None
        return HostView(s.status, s.intent_revision, s.plan_revision, s.input_epoch,
                        s.in_flight_action_id is not None, deepcopy(proposal), faulted)

    def _publish(self, tick, generation):
        s = self._driver.session.snapshot()
        with self._cv:
            old = self._tick
            if generation == self._controls:
                self._tick = tick
            self._cv.notify_all()
        if tick.outcome is not None:
            kind = EventKind.EFFECT_VERIFIED if tick.outcome == "verified" else EventKind.EFFECT_UNVERIFIED
        elif tick.status == "settlement_overdue":
            kind = EventKind.SETTLEMENT_OVERDUE
        elif tick.status == "in_flight":
            kind = EventKind.ACTION_STARTED
        elif tick.status == "approval_or_refresh_required" and tick.proposal and tick.proposal.get("requires_approval"):
            kind = EventKind.APPROVAL_REQUIRED
        elif old is None or old.status != tick.status:
            kind = EventKind.STATE_CHANGED
        else:
            return
        if tick.origin is None:
            self._record(kind, s)
        else:
            epoch, intent, plan = tick.origin
            self._history.append(kind, input_epoch=epoch, intent_revision=intent, plan_revision=plan)

    def _run(self):
        seen = -1
        automatic_refresh = True
        immediate = True
        try:
            while True:
                s = self._driver.session.snapshot()
                with self._cv:
                    if self._closing and s.in_flight_action_id is None:
                        return
                    if not immediate and seen == self._wake:
                        self._cv.wait_for(lambda: seen != self._wake,
                                          timeout=self._poll if s.in_flight_action_id else None)
                    if seen != self._wake:
                        automatic_refresh = True
                    seen = self._wake
                    generation = self._controls
                    refresh = self._refresh_requested
                    self._refresh_requested = False
                    closing = self._closing
                s = self._driver.session.snapshot()
                if closing and not s.in_flight_action_id:
                    return
                if refresh and not s.in_flight_action_id and not closing:
                    self._record(EventKind.OBSERVATION_REFRESH, s)
                    tick = self._driver.refresh()
                else:
                    if (self._changes is not None and not s.in_flight_action_id
                            and not self._changes.allowed(self._driver.session)):
                        self.stop()
                        return
                    tick = (self._driver.tick() if self._changes is None else self._driver.tick(
                        start_guard=lambda: self._changes.allowed(self._driver.session)))
                self._publish(tick, generation)
                if tick.status == "observation_refresh_required" and automatic_refresh and not closing:
                    automatic_refresh = False
                    self._record(EventKind.OBSERVATION_REFRESH)
                    tick = self._driver.refresh()
                    self._publish(tick, generation)
                    immediate = tick.status == "ready"
                else:
                    # A proposal awaiting approval must not spin or replan on
                    # every frame. An external control or explicit refresh wakes it.
                    immediate = tick.status in {"ready", "awaiting_observation", "in_flight"}
                    if tick.status == "in_flight":
                        automatic_refresh = True
        except Exception:
            # No automatic retries after uncertain transport or evidence error.
            # Preserve the existing in-flight identity for explicit reconciliation.
            with self._cv:
                self._faulted = True
                self._tick = None
                self._cv.notify_all()
            try:
                self._end.set()
                self._driver.stop()
            except Exception:
                # The worker is faulted and will never dispatch again. The
                # trusted app must inspect the gate/runtime; do not log payloads.
                pass
            finally:
                self._record(EventKind.HOST_FAULT)

    def close(self, *, timeout: float = 2.0) -> bool:
        """Close the gate, drain already-started work, then clear control state.

        The timeout bounds the worker join, not a misbehaving native start
        or cancel callback; those must honor the RuntimePort contract.
        False means the worker did not stop in time or an effect is unresolved.
        Never interpret it as rollback. No automatic executor retry on failure.
        Retain the host/runtime for inspection or trusted manual reconciliation.
        """
        if timeout < 0:
            raise ValueError("invalid timeout")
        deadline = monotonic() + timeout
        with self._cv:
            self._closing = True
            worker = self._worker
        self.stop()
        if worker is current_thread():
            raise RuntimeError("close cannot join its own worker")
        if worker is not None:
            worker.join(max(0, deadline - monotonic()))
        if self._monitor is not None:
            self._monitor.join(max(0, deadline - monotonic()))
            if self._monitor.is_alive():
                return False
        settled = self._driver.session.snapshot().in_flight_action_id is None
        return settled and (worker is None or not worker.is_alive())
