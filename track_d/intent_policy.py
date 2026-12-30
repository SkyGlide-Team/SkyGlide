"""State-aware guard for a model's proposed intent update."""


def apply_task_state(prediction, *, active_task):
    """A first request cannot be a modification of a nonexistent task.

    This corrects only the update type. It never changes a skill ID or a
    parameter value, and the caller must retain the raw model prediction.
    """
    result = dict(prediction)
    if (not active_task and result.get("status") == "resolved"
            and result.get("update_type") == "modify"
            and result.get("skill_id") and isinstance(result.get("parameters"), dict)
            and result["parameters"]):
        result["update_type"] = "new"
    return result
