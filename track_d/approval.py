"""Build a v0.3 decision from an explicit user choice on C's pending action."""
from datetime import datetime, timezone


def approval_decision(action, *, approved):
    if type(approved) is not bool or action.get("message_type") != "Action" or not action.get("requires_approval"):
        raise ValueError("no_approvable_action")
    fields = ("schema_version", "session_id", "task_id", "intent_revision",
              "plan_revision", "action_id", "observation_id", "approval_id")
    if any(key not in action or action[key] is None for key in fields):
        raise ValueError("missing_action_identity")
    return {**{key: action[key] for key in fields},
            "message_type": "ApprovalDecision",
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "decision": "approved" if approved else "denied"}
