"""D-only trusted controls over C's published EventHost interface.

No separate runtime, model, cloud call, action execution or fabricated TaskState.
The shared host owner must supply the same EventHost and TaskSlots used by A/C.
"""
from threading import Lock

from track_d.live_bridge import EventHostPort, LiveBridge

APPROVAL_IDENTITY = ("session_id", "task_id", "intent_revision", "plan_revision",
                     "action_id", "observation_id", "approval_id")


def stop_message(*, gate_closed, reconciliation, verified_before, faulted):
    if not gate_closed:
        return "لم يتأكد إغلاق بوابة التنفيذ؛ أعيدي المحاولة."
    if reconciliation or faulted:
        return "أُغلقت بوابة التنفيذ؛ نتيجة الحفظ غير مؤكدة وتحتاج تحققًا."
    if verified_before:
        return "تم الحفظ قبل الإيقاف"
    return "أُغلقت بوابة التنفيذ؛ لا يوجد تأكيد للحفظ قبل الإيقاف."


class LocalControl:
    def __init__(self, bridge):
        if not isinstance(bridge.c, EventHostPort):
            raise TypeError("event_host_port_required")
        self.bridge = bridge
        self._stop_lock = Lock()
        self._last_stop = None

    def status(self):
        view = self.bridge.c.view()
        action = view.approval_proposal
        approval = None
        if action and not self.bridge.slots.closed and not view.faulted:
            if (action["session_id"], action["task_id"]) == (
                    self.bridge.slots.session_id, self.bridge.slots.task_id):
                approval = {key: action[key] for key in APPROVAL_IDENTITY}
                approval.update(op=action["op"], expires_at=action["expires_at"],
                                skill_id=action["skill_id"], window_id=action["window_id"],
                                target_element_id=action["target_element_id"])
                # Local-only literal; don't allow approval of a different skill or unknown value.
                approval["folder_name"] = self.bridge.slots.current_value("folder_name")
                approval["can_approve"] = (
                    action["skill_id"] == self.bridge.slots.skill_id == "bookmarks.create_folder"
                    and action["op"] == "save"
                    and bool(approval["folder_name"])
                    and view.intent_revision == self.bridge.slots.revision
                )
        stop = self._last_stop
        if stop and stop["gate_closed"]:
            # Retain the before-STOP proof. A later cancelled state is not rollback.
            stop = {**stop, "requires_reconciliation":
                    bool(stop["requires_reconciliation"] or view.requires_reconciliation),
                    "faulted": bool(stop["faulted"] or view.faulted)}
            stop["message"] = stop_message(
                gate_closed=True, reconciliation=stop["requires_reconciliation"],
                verified_before=stop["verified_before_stop"], faulted=stop["faulted"])
        return {"host_connected": True, "status": view.status,
                "intent_revision": view.intent_revision, "plan_revision": view.plan_revision,
                "requires_reconciliation": view.requires_reconciliation,
                "faulted": view.faulted, "approval": approval, "stop": stop}

    def stop(self):
        # Serialize only repeated STOP controls; do not queue behind model/approval work.
        with self._stop_lock:
            if self._last_stop and self._last_stop["gate_closed"]:
                return self._last_stop
            try:
                before = self.bridge.c.view()
            except Exception:
                before = None  # Still call the real STOP if display state failed.
            slots_revision = self.bridge.slots.revision
            receipt = self.bridge.stop_button()
            try:
                after = self.bridge.c.view()
            except Exception:
                after = None
            gate = receipt.gate_closed
            reconciliation = bool(receipt.requires_reconciliation or
                                  after is None or after.requires_reconciliation)
            faulted = bool(before is None or after is None or before.faulted or after.faulted)
            # C's succeeded means all stages/effects of its pinned bookmark task verified.
            # Never infer a save merely from cancelled, a completed HTTP request, or an ACK.
            verified = bool(before and after and gate and not reconciliation and not faulted
                            and self.bridge.slots.skill_id == "bookmarks.create_folder"
                            and before.status == "succeeded"
                            and not before.requires_reconciliation
                            and before.intent_revision > 0
                            and before.intent_revision == slots_revision
                            # C emergency_stop at the inspected revision increments
                            # all three generations once. Extra input/revisions
                            # between the snapshots make the save claim ambiguous.
                            and after.intent_revision == before.intent_revision + 1
                            and after.input_epoch == before.input_epoch + 1
                            and after.plan_revision == before.plan_revision + 1
                            and after.status == "cancelled")
            self._last_stop = {
                "gate_closed": gate, "requires_reconciliation": reconciliation,
                "verified_before_stop": verified, "faulted": faulted,
                "runtime_request": receipt.runtime_request,
                "before_status": before.status if before else None,
                "after_status": after.status if after else None,
                "before_intent_revision": before.intent_revision if before else None,
                "after_intent_revision": after.intent_revision if after else None,
                "message": stop_message(gate_closed=gate, reconciliation=reconciliation,
                                        verified_before=verified, faulted=faulted),
            }
            return self._last_stop

    def approve(self, identity, *, approved):
        if type(approved) is not bool or not isinstance(identity, dict) or set(identity) != set(APPROVAL_IDENTITY):
            raise ValueError("invalid_approval")
        shown = self.status()["approval"]
        if not shown or any(shown[key] != identity[key] for key in APPROVAL_IDENTITY):
            raise ValueError("stale_approval")
        if approved and not shown["can_approve"]:
            raise ValueError("unverified_approval_context")
        current = self.bridge.c.view().approval_proposal
        if not current or any(current[key] != identity[key] for key in APPROVAL_IDENTITY):
            raise ValueError("stale_approval")
        # C independently rechecks expiry, exact identity, authority and current target.
        accepted = self.bridge.user_approval(current, approved=approved)
        if accepted is True and not approved:
            self.bridge.slots.close()
        return {"accepted": accepted is True}
