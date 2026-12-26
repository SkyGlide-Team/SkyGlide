"""Host-driven bridge to A/D, including revision-safe interruption.

No fake desktop, implicit consent, or model-dependent emergency stop. One
worker drives tick; trusted UI callbacks may signal input onset or stop.
The v0.3 JSON contract remains unchanged.
"""
from dataclasses import dataclass
from math import isfinite
from time import monotonic
from threading import Lock
from typing import Protocol, Literal, Callable

from .catalog_session import CatalogDecision


class RuntimePort(Protocol):
    def capture(self) -> dict:
        """Capture a new, approved-window, privacy-filtered Observation."""
    def authorize_and_start(self, action: dict, approval: dict | None) -> bool:
        """Re-ground, validate permissions/slot ownership at time of use and
        synchronously start exactly one operation; never independently enqueue.
        False guarantees no side effect. On uncertainty raise and reconcile."""
    def poll_result(self) -> tuple[dict, dict] | None:
        """Nonblocking: ActionResult and genuinely fresh after Observation, or None.
        Even on error/cancel, return actual observation when reconciled."""


class InterruptibleRuntimePort(RuntimePort, Protocol):
    def request_cancel(self, identity: dict) -> bool:
        """Nonblocking, idempotent, exact-action cancellation request.

        True = request accepted, NOT proof of interruption or rollback.
        False = not accepted/already finished. A must never apply an old
        request to another action. Actual result remains via poll_result().
        """


@dataclass(frozen=True)
class Tick:
    status: str
    proposal: dict | None = None
    outcome: str | None = None
    # Preserve the dispatch generation even if input changed before settlement.
    origin: tuple[int, int, int] | None = None


@dataclass(frozen=True)
class StopReceipt:
    gate_closed: bool
    action_id: str | None
    runtime_request: Literal["not_needed", "accepted", "refused", "unsupported",
                             "uncertain", "already_requested"]
    requires_reconciliation: bool


@dataclass(frozen=True)
class IntentReceipt:
    decision: CatalogDecision
    stop: StopReceipt | None = None


class RuntimeDriver:
    """Runtime hooks for the local application (not its own scheduler).

    A owns the stream and physical action guard. D authenticates user input
    and approval. All execution remains in WireSession's single dispatch
    gate. Only a trusted app invokes input/stop, never a model or UI text.
    """
    def __init__(self, session, runtime: RuntimePort,
                 *, request_cancel: Callable[[dict], bool] | None = None,
                 settlement_timeout_s: float = 30.0, clock=monotonic,
                 stop_runtime: Callable[[], None] | None = None):
        self._stop_runtime = stop_runtime
        if not isfinite(settlement_timeout_s) or settlement_timeout_s <= 0:
            raise ValueError("finite positive settlement timeout required")
        self._clock = clock
        self._timeout = settlement_timeout_s
        self._deadline = None
        self._origin = None
        self.session=session
        self.runtime=runtime
        self._request_cancel=request_cancel
        self._cancel_lock=Lock()
        self._cancel_requested: set[str]=set()

    def begin_input(self) -> int:
        """Trusted input onset; call BEFORE ASR/VLM, not after inference.

        Future dispatches are blocked. In-flight effects are retained and
        reconciled; ordinary user input is not a claim of physical rollback.
        """
        return self.session.begin_input()

    def submit_intent(self, payload: dict, *, input_epoch: int) -> IntentReceipt:
        """Use the existing v0.3 validation and revision checks.

        A stale/invalid result cannot reopen the gate. A validated semantic
        cancel follows the same physical-stop request path as the Stop button.
        """
        decision=self.session.submit_intent(payload,input_epoch=input_epoch)
        return IntentReceipt(decision,self.stop() if decision.status=="cancelled" else None)

    def _capture(self) -> Tick:
        before=self.session.snapshot()
        try:
            token=self.session.capture_token()
            obs=self.runtime.capture()
            self.session.observe(obs,capture_token=token)
        except (ValueError,RuntimeError):
            after=self.session.snapshot()
            # A fresh capture racing a new input/stop or state generation is
            # expected. Never reuse its frame or retry execution on that frame.
            if (before.input_epoch!=after.input_epoch or
                before.plan_revision!=after.plan_revision or
                before.intent_revision!=after.intent_revision):
                return Tick("capture_invalidated")
            # Invalid evidence or real runtime error is not a benign race:
            # close the gate and expose the failure for the host.
            self.session.stop()
            raise
        except Exception:
            self.session.stop()
            raise
        return Tick(self.session.snapshot().status)

    def tick(self, *, authorize_learning_storage=False, start_guard=None) -> Tick:
        s=self.session.snapshot()
        # Even if UI says cancelled/grounding, a started effect must settle
        # independently. A missing result never means safe to retry.
        if s.in_flight_action_id:
            settled=self.runtime.poll_result()
            if settled is None:
                if self._deadline is not None and self._clock() >= self._deadline:
                    # Only close the gate. Keep the exact identity alive and
                    # continue polling for the real post-state, even after STOP.
                    self._deadline = None
                    self.stop()
                    return Tick("settlement_overdue", origin=self._origin)
                return Tick("waiting_runtime")
            result,after=settled
            outcome=self.session.settle(result,after,learning_storage_authorized=authorize_learning_storage)
            origin, self._origin, self._deadline = self._origin, None, None
            return Tick(self.session.snapshot().status, outcome=outcome.outcome, origin=origin)
        if s.status=="awaiting_observation":
            return self._capture()
        if s.status not in {"ready","action_pending"}:
            return Tick(s.status)
        proposal=self.session.propose()
        if proposal is None:
            # Distinguish an expired view / unavailable target from terminal
            # search results. Host may refresh a fresh stream frame, not
            # blindly dispatch the old proposal or loop the click.
            current=self.session.snapshot().status
            return Tick("observation_refresh_required" if current in {"ready","action_pending"} else current)
        if start_guard is not None and start_guard() is not True:
            self.stop()
            return Tick("cancelled")
        attempted=False
        def start(action, approval):
            nonlocal attempted
            attempted=True
            return self.runtime.authorize_and_start(action,approval)
        if self.session.dispatch(proposal,authorize_and_start=start):
            self._deadline = self._clock() + self._timeout
            self._origin = (s.input_epoch, proposal["intent_revision"], proposal["plan_revision"])
            return Tick("in_flight", proposal=proposal, origin=self._origin)
        if attempted:
            # False guarantees no start; never auto-retry after denial.
            self.session.stop()
            return Tick("runtime_refused")
        current=self.session.snapshot().status
        if current not in {"ready","action_pending"}:
            return Tick(current)
        return Tick("approval_or_refresh_required",proposal=proposal)

    def refresh(self) -> Tick:
        """Request a new frame, not reuse an old or pre-interruption frame."""
        current=self.session.snapshot()
        if current.in_flight_action_id or current.status not in {
                "awaiting_observation","ready","action_pending","no_plan","budget_exhausted"}:
            return Tick(current.status)
        return self._capture()

    def stop(self) -> StopReceipt:
        """Close C immediately; request exact-action interruption from A.

        UI must show stopping/reconciling while requires_reconciliation is
        true, even though the v0.3 TaskState may already read cancelled.
        No callback success is evidence that a side effect was prevented.
        """
        # A's Explorer port can abort a pre-commit wait while the session
        # start gate is held. Only bind a trusted, idempotent task-scoped hook.
        stop_error = False
        if self._stop_runtime is not None:
            try:
                self._stop_runtime()
            except Exception:
                stop_error = True
        self.session.stop()
        identity=self.session.in_flight_identity()
        if identity is None:
            return StopReceipt(True,None,"uncertain" if stop_error else "not_needed",False)
        action_id=identity["action_id"]
        # Optional for backward compatibility: the production host MUST
        # supply an A adapter. Missing support never reports physical stop.
        hook=self._request_cancel
        if hook is None:
            hook=getattr(self.runtime,"request_cancel",None)
        if not callable(hook):
            return StopReceipt(True,action_id,"unsupported",True)
        with self._cancel_lock:
            if action_id in self._cancel_requested:
                return StopReceipt(True,action_id,"already_requested",True)
            self._cancel_requested.add(action_id)
        try:
            accepted=hook(dict(identity))
            status=("accepted" if accepted is True else "refused" if accepted is False
                    else "uncertain")
        except Exception:
            # Do not retry an uncertain transport request automatically.
            status="uncertain"
        return StopReceipt(True,action_id,status,True)
