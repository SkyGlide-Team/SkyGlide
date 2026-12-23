"""Small contract exercise for D. Semantic inputs are supplied by a fixture.

This module does not claim to understand Arabic or contact a model. It keeps
literal values in memory and emits opaque references for C.
"""
from datetime import datetime, timezone
from uuid import uuid4


class TaskSlots:
    def __init__(self, session_id, task_id, skill_id):
        self.session_id = session_id
        self.task_id = task_id
        self.skill_id = skill_id
        self._values = {}
        self._serial = 0
        self.revision = 0
        self.closed = False

    def update(self, *, update_type, parameters, language="ar-SA"):
        if self.closed:
            raise ValueError("task_closed")
        if update_type not in ("new", "modify", "cancel"):
            raise ValueError("invalid_update_type")
        if update_type == "new" and self.revision != 0:
            raise ValueError("task_already_started")
        if update_type != "new" and self.revision == 0:
            raise ValueError("task_not_started")
        if update_type == "cancel" and parameters:
            raise ValueError("cancel_must_have_no_values")
        if update_type != "cancel" and (not parameters or not all(isinstance(v, str) and v for v in parameters.values())):
            raise ValueError("missing_or_invalid_values")

        refs = {}
        pending = {}
        if update_type != "cancel":
            for name, value in parameters.items():
                self._serial += 1
                ref = f"slot_{self._serial:03d}"
                refs[name] = ref
                pending[ref] = value

        message = {
            "schema_version": "0.3",
            "message_type": "IntentUpdate",
            "session_id": self.session_id,
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "task_id": self.task_id,
            "intent_id": f"intent_{uuid4().hex}",
            "update_type": update_type,
            "base_intent_revision": self.revision,
            "source": "text",
            "language": language,
            "skill_id": self.skill_id,
            "parameters": refs,
            "references": None,
            "confidence": None,
        }
        if update_type == "cancel":
            self._values.clear()
            self.closed = True
        else:
            self._values = pending
            self.revision += 1
        return message

    def owns(self, session_id, task_id, slot_ref):
        return not self.closed and self.session_id == session_id and self.task_id == task_id and slot_ref in self._values

    def resolve(self, slot_ref):
        if self.closed:
            raise ValueError("task_closed")
        return self._values[slot_ref]
