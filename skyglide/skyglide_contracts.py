"""SkyGlide v0.3. Offline contract checks only. No I/O beyond the packaged schema."""
import copy
import json
import math
from datetime import datetime, timezone
from pathlib import Path
import jsonschema


class ContractError(ValueError):
    """Safe to report. Messages never include the offending value."""


def check(condition, code):
    if not condition:
        raise ContractError(code)


def decode(text):
    """Reject duplicate keys, non-finite numbers and malformed documents."""

    def pairs(items):
        out = {}
        for key, value in items:
            check(key not in out, "duplicate_key")
            out[key] = value
        return out

    def finite(token):
        value = float(token)
        check(math.isfinite(value), "nonfinite")
        return value

    try:
        return json.loads(text, object_pairs_hook=pairs, parse_constant=finite, parse_float=finite)
    except ContractError:
        raise
    except (ValueError, TypeError, RecursionError):
        raise ContractError("malformed_json") from None


SCHEMA = decode(
    Path(__file__).with_name("SkyGlide_Contracts_v0.3.json").read_text(encoding="utf-8")
)
REGISTRY = SCHEMA["x-intent-registry"]
PLANS = SCHEMA["x-operation-plans"]
ROLES = SCHEMA["x-control-roles"]
ROUTES = SCHEMA["x-routing"]
CHECKER = jsonschema.Draft7Validator(SCHEMA)


def utc(value):
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        raise ContractError("bad_timestamp") from None


def validate_message(message):
    """Validate one v0.3 message and return it, or raise a code-only error."""
    check(isinstance(message, dict), "expected_object")
    try:
        encoded = json.dumps(message, ensure_ascii=False, allow_nan=False).encode()
    except (TypeError, ValueError, RecursionError):
        raise ContractError("invalid_json_values") from None
    check(len(encoded) <= 512 * 1024, "message_too_large")
    check(b"\\n" not in encoded and b"\\r" not in encoded, "unsafe_linebreak")
    try:
        check(CHECKER.is_valid(message), "schema_mismatch")
    except (OverflowError, RecursionError, TypeError):
        raise ContractError("schema_mismatch") from None
    now = utc(message["timestamp"])
    kind = message["message_type"]
    if kind == "Observation":
        facts = [f["predicate"] for f in message["facts"]]
        check(len(set(facts)) == len(facts), "conflicting_evidence")
        seen = set()
        size = message["screen_size"]
        for element in message["elements"]:
            check(element["element_id"] not in seen, "duplicate_element")
            seen.add(element["element_id"])
            check(ROLES[element["control_id"]] == element["role"], "role_mismatch")
            x1, y1, x2, y2 = element["bbox"]
            check(0 <= x1 < x2 <= size["width"] and 0 <= y1 < y2 <= size["height"], "invalid_bbox")
    elif kind == "Demonstration":
        times = [e["timestamp_ms"] for e in message["events"]]
        check(times == sorted(times), "unordered_events")
    elif kind == "Skill":
        frames = message["evidence"]["frame_indices"]
        check(
            len(frames) == len(message["steps"]) and frames == sorted(frames), "invalid_frame_order"
        )
    elif kind == "IntentUpdate":
        check(
            (message["update_type"] == "new") == (message["base_intent_revision"] == 0),
            "invalid_base",
        )
        refs = list(message["parameters"].values())
        check(len(refs) == len(set(refs)), "ambiguous_slots")
    elif kind == "Action":
        check(0 < (utc(message["expires_at"]) - now).total_seconds() <= 30, "invalid_action_ttl")
    elif kind == "ActionResult":
        check(
            message["observation_before"] != message["observation_after"],
            "missing_fresh_observation",
        )
    elif kind == "TaskState":
        if message["status"] == "completed":
            check(message["completed_steps"] == message["total_steps"], "premature_completion")
    return message


def from_notebook(candidate, demo, timestamp, *, demo_map):
    """Convert a Notebook 02 candidate into a metadata-only Skill for review by B."""
    validate_message(demo)
    check(demo["message_type"] == "Demonstration" and demo["mode"] == "video_only", "wrong_demo")
    check(
        isinstance(candidate, dict) and candidate.get("schema_version") == "0.1",
        "wrong_source_version",
    )
    sid = candidate.get("skill_id")
    check(
        isinstance(sid, str) and sid.startswith("bookmarks.") and sid in PLANS, "unsupported_skill"
    )
    check(
        candidate.get("application") == "chromium_bookmarks" and demo["application"] == "browser",
        "wrong_application",
    )
    plan = PLANS[sid]
    fields = [{"name": p, "type": "string"} for p in REGISTRY[sid]["parameters"]]
    check(candidate.get("parameters") == fields, "notebook_parameters")
    check(
        candidate.get("verification") == {"kind": plan["expected_effects"][0]},
        "notebook_verification",
    )
    check(candidate.get("preconditions") == plan["preconditions"], "notebook_preconditions")
    source = candidate.get("provenance")
    check(
        isinstance(source, dict)
        and source.get("source") == "sampled_video_frames"
        and type(source.get("frame_count")) is int
        and source.get("frame_count") == demo["frame_count"],
        "notebook_provenance",
    )
    alias = source.get("demo_id")
    check(
        isinstance(alias, str)
        and isinstance(demo_map, dict)
        and demo_map.get(alias) == demo["demonstration_id"],
        "wrong_demo_alias",
    )
    stages = candidate.get("stages")
    check(isinstance(stages, list) and len(stages) == len(plan["steps"]), "notebook_step_count")
    frames = []
    for stage, spec in zip(stages, plan["steps"]):
        check(
            isinstance(stage, dict)
            and set(stage) == {"op", "evidence_frame"}
            and stage["op"] == spec["op"],
            "notebook_action",
        )
        index = stage["evidence_frame"]
        check(type(index) is int and 0 <= index < demo["frame_count"], "bad_evidence_index")
        frames.append(index)
    version = candidate.get("version")
    check(type(version) is int and version > 0, "skill_version")
    # Do not copy arbitrary upstream fields, status, screenshots, raw values, paths or prompts.
    out = dict(
        schema_version="0.3",
        message_type="Skill",
        session_id=demo["session_id"],
        timestamp=timestamp,
        skill_id=sid,
        version=version,
        application="browser",
        parameters=[dict(x, required=True) for x in fields],
        **copy.deepcopy(plan),
        evidence=dict(
            demonstration_id=demo["demonstration_id"], frame_indices=frames, confidence=None
        ),
        review_status="candidate"
    )
    check(utc(timestamp) >= utc(demo["timestamp"]), "time_reversal")
    return validate_message(out)


def validate_trace(messages):
    """Validate a single offline trace. Report location without repeating submitted values."""
    cursor = {}
    try:
        return _check_trace(messages, cursor)
    except ContractError as exc:
        exc.message_number = cursor.get("message_number")
        exc.message_type = cursor.get("kind")
        raise


def _check_trace(messages, cursor):
    """Validate a complete, ordered, single-task synthetic transcript. Never executes an action."""
    check(isinstance(messages, list) and 1 <= len(messages) <= 512, "trace_size")
    session = task = demo = skill = current = update = pending = after = None
    last_time = terminal = None
    plans = revisions = completed = 0
    approved = False
    denied = False
    request_shown = False
    observation_required = False
    ids = set()
    evidence = []
    used = set()
    seen_slots = set()
    for index, msg in enumerate(messages):
        cursor["message_number"] = index + 1
        cursor["kind"] = (
            msg.get("message_type")
            if isinstance(msg, dict)
            and isinstance(msg.get("message_type"), str)
            and msg["message_type"] in ROUTES
            else "unknown"
        )
        validate_message(msg)
        k = msg["message_type"]
        when = utc(msg["timestamp"])
        check(terminal is None, "after_terminal")
        check(last_time is None or last_time <= when, "time_reversal")
        last_time = when
        if session is None:
            session = msg["session_id"]
        check(session == msg["session_id"], "session_mismatch")
        if "task_id" in msg:
            if task is None:
                task = msg["task_id"]
            check(task == msg["task_id"], "wrong_task")
        if k in {"Action", "ActionResult", "TaskState", "ApprovalDecision"}:
            check(
                update is not None
                and msg["intent_revision"] == revisions
                and msg["plan_revision"] == plans,
                "stale_revision",
            )
        if k == "Demonstration":
            check(demo is None and current is None, "demo_order")
            check(msg["mode"] == "video_only", "assisted_not_in_replay_profile")
            demo = msg
        elif k == "Skill":
            check(demo is not None and skill is None, "missing_demo")
            ev = msg["evidence"]
            check(
                ev["demonstration_id"] == demo["demonstration_id"]
                and msg["application"] == demo["application"],
                "wrong_demo_link",
            )
            check(max(ev["frame_indices"]) < demo["frame_count"], "frame_out_of_bounds")
            check(msg["review_status"] == "reviewed", "skill_not_reviewed")
            skill = msg
        elif k == "Observation":
            check(skill is not None and msg["active_app"] == skill["application"], "wrong_app")
            check(msg["observation_id"] not in ids, "reused_observation")
            ids.add(msg["observation_id"])
            if current:
                check(msg["window_id"] == current["window_id"], "wrong_window")
            if pending:
                check(after is None and not denied and approved, "unapproved_change")
                check(when <= utc(pending["expires_at"]), "action_expired")
                check(
                    (when - utc(current["timestamp"])).total_seconds() <= 30, "observation_expired"
                )
                after = msg
            else:
                current = msg
                observation_required = False
        elif k == "IntentUpdate":
            check(
                current is not None and msg["skill_id"] == skill["skill_id"],
                "missing_or_wrong_skill",
            )
            check(
                msg["intent_id"] not in ids and msg["base_intent_revision"] == revisions,
                "stale_intent",
            )
            ids.add(msg["intent_id"])
            check(after is None, "resolve_inflight_result")
            refs = msg["references"]
            if refs:
                check(refs["observation_id"] == current["observation_id"], "stale_reference")
                if refs["element_id"]:
                    check(
                        any(x["element_id"] == refs["element_id"] for x in current["elements"]),
                        "invalid_reference",
                    )
            check(not denied, "denial_stops_plan")
            if msg["update_type"] == "cancel":
                terminal = "cancelled"
                pending = None
                continue
            # Only pre-commit folder-name repair is modeled beyond step zero.
            if completed:
                check(
                    skill["skill_id"] == "bookmarks.create_folder"
                    and completed <= 3
                    and (not pending or (pending["requires_approval"] and not approved)),
                    "mid_plan_repair_requires_planner",
                )
                completed = min(completed, 2)
                evidence = evidence[:completed]
            check(not denied, "denial_stops_plan")
            if revisions:
                old = update["parameters"]
                for key, value in msg["parameters"].items():
                    check(value == old[key] or value not in seen_slots, "slot_reuse")
                check(old != msg["parameters"], "unchanged_update")
                observation_required = True
            seen_slots.update(msg["parameters"].values())
            revisions += 1
            plans += 1
            update = msg
            pending = None
            approved = request_shown = False
        elif k == "Action":
            check(not observation_required, "new_observation_required")
            check(
                pending is None and not denied and completed < len(skill["steps"]),
                "out_of_order_action",
            )
            check(msg["action_id"] not in ids, "duplicate_action")
            ids.add(msg["action_id"])
            check(
                msg["skill_id"] == skill["skill_id"] and msg["skill_version"] == skill["version"],
                "wrong_skill_version",
            )
            check(msg["step_index"] == completed, "step_order")
            check(
                msg["window_id"] == current["window_id"]
                and msg["observation_id"] == current["observation_id"],
                "stale_observation",
            )
            check((when - utc(current["timestamp"])).total_seconds() <= 30, "observation_expired")
            if completed == 0:
                check(
                    set(skill["preconditions"]) <= set(current["conditions"]),
                    "missing_precondition",
                )
            step = skill["steps"][completed]
            matched = [
                el
                for el in current["elements"]
                if el["enabled"] and el["control_id"] == step["control_id"]
            ]
            check(
                len(matched) == 1 and matched[0]["element_id"] == msg["target_element_id"],
                "ambiguous_or_wrong_control",
            )
            name = step["parameter"]
            params = update["parameters"]
            check(msg["parameters"] == ({name: params[name]} if name else {}), "wrong_binding")
            check(REGISTRY[skill["skill_id"]]["fixture_policy"] != "block", "blocked_policy")
            pending = msg
            approved = not msg["requires_approval"]
            request_shown = False
            if msg["requires_approval"]:
                check(msg["approval_id"] not in used, "approval_reuse")
                used.add(msg["approval_id"])
        elif k == "ApprovalDecision":
            check(
                pending is not None and request_shown and not approved and not denied,
                "unsolicited_or_replayed_approval",
            )
            check(
                all(
                    msg[key] == pending[key]
                    for key in ("action_id", "observation_id", "approval_id")
                ),
                "approval_binding",
            )
            check(when <= utc(pending["expires_at"]), "approval_expired")
            check((when - utc(current["timestamp"])).total_seconds() <= 30, "observation_expired")
            approved = msg["decision"] == "approved"
            denied = not approved
        elif k == "ActionResult":
            check(
                pending is not None and msg["action_id"] == pending["action_id"], "unlinked_result"
            )
            check(msg["observation_before"] == current["observation_id"], "before_mismatch")
            if msg["status"] != "success":
                check(after is None and msg["observation_after"] is None, "failure_observation")
                if denied:
                    check(msg["status"] in {"blocked", "cancelled"}, "denial_mismatch")
                terminal = msg["status"]
                pending = None
                continue
            check(
                approved and not denied and when <= utc(pending["expires_at"]),
                "unapproved_or_expired",
            )
            check(
                after is not None and after["observation_id"] == msg["observation_after"],
                "after_mismatch",
            )
            last = completed + 1 == len(skill["steps"])
            needed = dict(
                predicate=pending["expected_effect"],
                arguments=update["parameters"] if last else pending["parameters"],
            )
            check(
                needed in after["facts"] and needed not in current["facts"], "effect_not_verified"
            )
            evidence.append(needed)
            current = after
            completed += 1
            pending = after = None
            approved = request_shown = False
        elif k == "TaskState":
            check(
                msg["active_app"] == current["active_app"]
                and msg["last_observation_id"] == current["observation_id"],
                "state_observation",
            )
            check(
                msg["skill_id"] == skill["skill_id"]
                and msg["skill_version"] == skill["version"]
                and msg["parameters"] == update["parameters"]
                and msg["completed_steps"] == completed,
                "state_binding",
            )
            status = msg["status"]
            if status == "awaiting_approval":
                check(
                    pending is not None
                    and not approved
                    and not denied
                    and pending["approval_id"] == msg["pending_approval"],
                    "approval_state",
                )
                check(not request_shown, "duplicate_approval_prompt")
                request_shown = True
            elif status == "completed":
                check(
                    not pending
                    and completed == len(skill["steps"])
                    and evidence[-1] in current["facts"],
                    "missing_final_evidence",
                )
                terminal = status
            elif status == "executing":
                check(pending is None and completed < len(skill["steps"]), "incorrect_progress")
            else:
                raise ContractError("use_terminal_result_or_cancel_event")
    check(terminal is not None and pending is None, "incomplete_trace")
    return {"status": terminal, "verified_steps": completed, "messages": len(messages)}
