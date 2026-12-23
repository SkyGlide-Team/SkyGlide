"""Nonblocking, host-driven bridge to A/D. No fake desktop, no automatic consent.

WireSession is the only planner/dispatch gate. A supplies a trusted observation
and authorized immediate start; D supplies authenticated intent and approval.
Call tick from one local worker, not a UI event thread or multiple schedulers.
"""
from dataclasses import dataclass
from typing import Protocol, Mapping, Any


class RuntimePort(Protocol):
    def capture(self) -> dict:
        """Capture a new, approved-window, privacy-filtered Observation."""
    def authorize_and_start(self, action: dict, approval: dict | None) -> bool:
        """Re-ground, validate permissions/slot ownership at time of use and
        synchronously start exactly one operation; never independently enqueue.
        False guarantees no side effect. On uncertainty raise and reconcile."""
    def poll_result(self) -> tuple[dict, dict] | None:
        """Nonblocking: ActionResult and genuinely fresh after Observation, or None.
        Even on error/cancel, return an actual observation when reconciled."""


@dataclass(frozen=True)
class Tick:
    status: str
    proposal: dict | None = None
    outcome: str | None = None


class RuntimeDriver:
    """Runtime hooks, compatible with an event loop, no repeated screenshots
    forced by this module: A can use a recent *new* frame from approved stream.
    The actual A adapter and v0.3 production authorization remain to integrate.
    """
    def __init__(self, session, runtime: RuntimePort):
        self.session=session
        self.runtime=runtime

    def tick(self, *, authorize_learning_storage=False) -> Tick:
        s=self.session.snapshot()
        # Reconcile started effects before doing anything else, including when
        # a new input was received during execution or stop was pressed.
        if s.in_flight_action_id:
            settled=self.runtime.poll_result()
            if settled is None:
                return Tick("waiting_runtime")
            result,after=settled
            outcome=self.session.settle(result,after,learning_storage_authorized=authorize_learning_storage)
            return Tick(self.session.snapshot().status,outcome=outcome.outcome)
        if s.status=="awaiting_observation":
            token=self.session.capture_token()
            obs=self.runtime.capture()
            self.session.observe(obs,capture_token=token)
            return Tick(self.session.snapshot().status)
        if s.status not in {"ready","action_pending"}:
            return Tick(s.status)
        proposal=self.session.propose()
        if proposal is None:
            # Requires a new evidence capture if still pending or no current
            # view, not an attempt to bypass the gate or repeat a click.
            return Tick(self.session.snapshot().status)
        attempted=False
        def start(action, approval):
            nonlocal attempted
            attempted=True
            return self.runtime.authorize_and_start(action,approval)
        if self.session.dispatch(proposal,authorize_and_start=start):
            return Tick("in_flight",proposal=proposal)
        if attempted:
            # Runtime refusal can mean policy denial or a changed target; it
            # is never proof that an automatic retry is permitted.
            self.session.stop()
            return Tick("runtime_refused")
        # A denial or stale action never triggers another start in this tick.
        # If the UI requires consent it displays this exact proposal.
        return Tick("approval_or_refresh_required",proposal=proposal)

    def refresh(self):
        """A observed a change / UI asks to refresh an expired view."""
        token=self.session.capture_token()
        self.session.observe(self.runtime.capture(),capture_token=token)

    def stop(self):
        self.session.stop()
