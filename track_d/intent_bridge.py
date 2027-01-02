"""D-owned literal slots and v0.3 intent messages.

Production callers prepare a candidate, submit it to C, then commit only an
accepted candidate. The update convenience method is for local fixtures only.
"""
from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4
from threading import Lock


class TaskSlots:
    def __init__(self, session_id, task_id, skill_id):
        self.session_id = session_id
        self.task_id = task_id
        self.skill_id = skill_id
        self._refs = {}
        self._values = {}
        self._serial = 0
        self.revision = 0
        self.closed = False
        self._pending = None
        self._lock = Lock()

    def prepare(self, *, update_type, parameters, language="ar-SA", source="text"):
        with self._lock:
            return self._prepare(update_type, parameters, language, source)

    def _prepare(self, update_type, parameters, language, source):
        if self._pending is not None:
            raise ValueError("proposal_pending")
        if self.closed:
            raise ValueError("task_closed")
        if update_type not in ("new", "modify", "cancel"):
            raise ValueError("invalid_update_type")
        if source not in ("voice", "text"):
            raise ValueError("invalid_source")
        if update_type == "new" and self.revision != 0:
            raise ValueError("task_already_started")
        if update_type != "new" and self.revision == 0:
            raise ValueError("task_not_started")
        if update_type == "cancel" and parameters:
            raise ValueError("cancel_must_have_no_values")
        if update_type != "cancel" and (not isinstance(parameters, dict) or not all(isinstance(v, str) and v for v in parameters.values()) or (update_type == "new" and not parameters)):
            raise ValueError("missing_or_invalid_values")

        refs = {} if update_type in ("new", "cancel") else dict(self._refs)
        pending = {} if update_type in ("new", "cancel") else dict(self._values)
        if update_type != "cancel":
            for name, value in parameters.items():
                old_ref = refs.get(name)
                if old_ref is not None and pending[old_ref] == value:
                    continue
                self._serial += 1
                ref = f"slot_{self._serial:03d}"
                if old_ref is not None:
                    pending.pop(old_ref, None)
                refs[name] = ref
                pending[ref] = value

        message = {
            "schema_version": "0.3",
            "message_type": "IntentUpdate",
            "session_id": self.session_id,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "task_id": self.task_id,
            "intent_id": f"intent_{uuid4().hex}",
            "update_type": update_type,
            "base_intent_revision": self.revision,
            "source": source,
            "language": language,
            "skill_id": self.skill_id,
            "parameters": refs,
            "references": None,
            "confidence": None,
        }
        self._pending = (message, refs, pending)
        return deepcopy(message)

    def commit(self, message, *, accepted):
        with self._lock:
            if self.closed:
                return False  # STOP won the race; never restore revoked values.
            if self._pending is None or self._pending[0] != message:
                raise ValueError("unknown_proposal")
            candidate, refs, values = self._pending
            self._pending = None
            if not accepted:
                return False
            if candidate["update_type"] == "cancel":
                self._refs = {}
                self._values = {}
                self.closed = True
            else:
                self._refs = refs
                self._values = values
                self.revision += 1
            return True

    def update(self, *, update_type, parameters, language="ar-SA", source="text"):
        """Local fixture acceptance only; never use for a production C receipt."""
        message = self.prepare(update_type=update_type, parameters=parameters,
                               language=language, source=source)
        self.commit(message, accepted=True)
        return message

    def close(self):
        """Invalidate all values after an authenticated hard stop."""
        with self._lock:
            self._pending = None
            self._refs = {}
            self._values = {}
            self.closed = True

    def owns(self, session_id, task_id, slot_ref):
        with self._lock:
            if self.closed or self.session_id != session_id or self.task_id != task_id:
                return False
            return (slot_ref in self._values or
                    self._pending is not None and slot_ref in self._pending[2])

    def resolve(self, slot_ref):
        with self._lock:
            if self.closed:
                raise ValueError("task_closed")
            return self._values[slot_ref]

    def current_value(self, name):
        """Read the active literal locally; it is never sent to C."""
        with self._lock:
            ref = self._refs.get(name)
            return self._values.get(ref) if ref is not None and not self.closed else None
