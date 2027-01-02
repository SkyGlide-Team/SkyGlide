"""D-side boundary for a Live session. No Gemini SDK or desktop executor here.

The UI calls input_started as soon as the user starts speaking, before a
transcript arrives. Only a final user transcript is eligible for an intent.
The narrow parser below supports the first bookmark-folder acceptance task;
everything else asks for clarification instead of guessing.
"""
import re
from threading import Lock

from track_d.intent_bridge import TaskSlots
from track_d.approval import approval_decision


class RuntimeDriverPort:
    """Map D's callbacks to C's existing RuntimeDriver and WireSession APIs.

    The trusted Shared Host constructs this object. Gemini never receives it.
    WireSession.approve is the current C approval method; RuntimeDriver has
    no submit_approval method.
    """

    def __init__(self, driver):
        self.driver = driver

    def begin_input(self):
        return self.driver.begin_input()

    def submit_intent(self, message, *, input_epoch):
        return self.driver.submit_intent(message, input_epoch=input_epoch)

    def stop(self):
        return self.driver.stop()

    def submit_approval(self, message):
        return self.driver.session.approve(message)


class EventHostPort:
    """Use the *existing* C EventHost, never a second driver or worker."""

    def __init__(self, host):
        self.host = host

    def begin_input(self):
        return self.host.begin_input()

    def submit_intent(self, message, *, input_epoch):
        return self.host.submit_intent(message, input_epoch=input_epoch)

    def stop(self):
        return self.host.stop()

    def submit_approval(self, message):
        return self.host.approve(message)

    def view(self):
        return self.host.view()


class LiveBridge:
    def __init__(self, c_port, *, session_id, task_id, slots=None):
        self.c = c_port
        self.slots = slots if slots is not None else TaskSlots(session_id, task_id, "bookmarks.create_folder")
        if (self.slots.session_id, self.slots.task_id) != (session_id, task_id):
            raise ValueError("wrong_task_identity")
        self.epoch = None
        self._epoch_lock = Lock()

    def input_started(self):
        if self.slots.closed:
            raise ValueError("task_closed")
        epoch = self.c.begin_input()
        with self._epoch_lock:
            if self.epoch is None or epoch > self.epoch:
                self.epoch = epoch
        return epoch

    def stop_button(self):
        # Trusted UI path: never wait for a transcript or a model decision.
        receipt = self.c.stop()
        if getattr(receipt, "gate_closed", False):
            self.slots.close()
        return receipt

    def user_approval(self, action, *, approved):
        """Only a trusted explicit approve/deny UI event may invoke this."""
        if (action.get("session_id"), action.get("task_id")) != (self.slots.session_id, self.slots.task_id):
            raise ValueError("wrong_task_identity")
        return self.c.submit_approval(approval_decision(action, approved=approved))

    def submit_proposal(self, *, update_type, parameters, epoch, source="voice"):
        if epoch is None or epoch != self.epoch or self.slots.closed:
            return {"status": "ignored_stale_or_closed"}
        message = self.slots.prepare(update_type=update_type, parameters=parameters, source=source)
        try:
            receipt = self.c.submit_intent(message, input_epoch=epoch)
        except Exception:
            self.slots.commit(message, accepted=False)
            raise
        decision = getattr(receipt, "decision", receipt)
        accepted = getattr(decision, "status", None) in (
            {"cancelled"} if update_type == "cancel" else {"accepted_fixture", "accepted"})
        committed = self.slots.commit(message, accepted=accepted)
        if self.slots.closed and update_type != "cancel":
            return {"status": "ignored_stale_or_closed"}
        return {"status": "submitted" if committed else "rejected", "message": message, "receipt": receipt}

    def final_user_transcript(self, text, *, epoch):
        if epoch is None or epoch != self.epoch or self.slots.closed:
            return {"status": "ignored_stale_or_closed"}
        phrase = text.strip()
        if re.fullmatch(r"(?:وقف|توقف|خلاص وقف)[،.! ]*", phrase):
            return {"status": "stopping", "receipt": self.stop_button()}
        if re.fullmatch(r"(?:ألغ المهمة|الغ المهمة)[،.! ]*", phrase):
            return self.submit_proposal(update_type="cancel", parameters={}, epoch=epoch)

        if self.slots.revision == 0:
            match = re.fullmatch(
                r"(?:سوّي|سوي|سو|أنشئ|انشئ) مجلد(?:ًا)? (?:في |ب)المفضلة اسمه (.+)", phrase
            )
            kind = "new"
        else:
            match = re.fullmatch(r"(?:لا[،,]? )?(?:سمّه|سميه|خل اسمه) (.+)", phrase)
            kind = "modify"
        if not match or not match.group(1).strip():
            return {"status": "clarify"}
        value = match.group(1)  # Never normalize a task value.
        return self.submit_proposal(update_type=kind, parameters={"folder_name": value}, epoch=epoch)
