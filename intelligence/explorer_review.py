"""Offline compatibility between A's local Explorer host and D's gated draft.

No action dispatch, wire authorization or synthetic evidence. The A adapter
owns window, filesystem, query and UIA checks. This module only reads results.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from skyglide.explorer import ExplorerObservation

CREATE = "files.create_folder"
FIND = "files.find_file"

# C requires the stricter boundary where A and D disagree. Expected effects
# have different names and sometimes different strengths on each side.
_APPROVALS = {"choose_new_folder", "fill_folder_name", "confirm_folder_name", "submit_search"}


@dataclass(frozen=True)
class ReviewStep:
    op: str
    target: str
    local_effect: str
    wire_effect: str
    requires_approval: bool
    optional: bool


@dataclass(frozen=True)
class ExplorerProfile:
    skill_id: str
    scope_id: str
    parameter: str
    steps: tuple[ReviewStep, ...]

    @classmethod
    def from_sources(cls, skill_id, *, manifest, operations, draft):
        """Compare A's JSON to its Python OPERATIONS and D's actual plan."""
        if (skill_id not in (CREATE, FIND) or manifest["application"] != "files"
                or manifest["schema"] != "skyglide.track-a.explorer-capabilities.1"
                or draft["x-explorer-contract-review"]["execution_enabled"] is not False):
            raise ValueError("unsupported Explorer review")
        local = manifest["skills"][skill_id]
        plan = draft["x-operation-plans"][skill_id]
        scope, parameter = local["scope_id"], local["local_slot"]
        if (scope not in draft["x-explorer-contract-review"]["scope_aliases"]
                or draft["x-intent-registry"][skill_id]["parameters"] != [parameter]
                or [s["parameter"] for s in plan["steps"] if s["parameter"]] != [parameter]):
            raise ValueError("incompatible scope or parameters")
        steps = []
        for i, (a, d) in enumerate(zip(local["operations"], plan["steps"], strict=True)):
            op = a["op"]
            cap = operations[op]
            optional = i in plan.get("optional_step_indices", ())
            if (op != d["op"] or a["target"] != cap.target or cap.target != d["control_id"]
                    or a["role"] != cap.role or cap.role != draft["x-control-roles"][cap.target]
                    or a["expected_effect"] != cap.effect or a["requires_approval"] is not cap.approval
                    or a.get("wire_expected_effect", cap.effect) != d["expected_effect"]
                    or a.get("wire_requires_approval", cap.approval) is not (op in _APPROVALS)
                    or a.get("optional", False) is not optional
                    or a.get("first_filesystem_mutation", False) is not (op == "choose_new_folder")):
                raise ValueError("incompatible Explorer operation")
            steps.append(ReviewStep(op, cap.target, cap.effect, d["expected_effect"],
                                    cap.approval or op in _APPROVALS, optional))
        if skill_id == FIND and (plan.get("completion_evidence_after_steps") != [2, 3]
                                 or not steps[-1].optional or steps[-1].op != "submit_search"):
            raise ValueError("incompatible search completion")
        return cls(skill_id, scope, parameter, tuple(steps))

    def optional_submission(self, observed: ExplorerObservation, *, revision: int, slot: str,
                            already_submitted: bool) -> ReviewStep | None:
        """Identify a reviewable Enter only after a scoped, settled zero-hit read.

        An incomplete read calls for observation, never an implicit keypress.
        This returns metadata for review only. A must recheck before dispatch.
        """
        if self.skill_id != FIND:
            raise ValueError("not a file search")
        outcome = self.assess(observed, revision=revision, slot=slot)
        step = self.steps[-1]
        if (outcome == "unverified" and already_submitted is False and observed.stopped is False
                and observed.search_focused is True and observed.search_query_entered is True
                and step.target in observed.controls and observed.search_result_count is not None
                and observed.search_exact_count == 0 and observed.disk_exact_count is not None):
            return step
        return None

    def assess(self, observed: ExplorerObservation, *, revision: int, slot: str,
               mutation_attempted=False) -> str:
        """Classify a fresh A read in a trusted local context, never an approval.

        Pass mutation_attempted if dispatch is possible but unconfirmed. A stop
        cannot erase a prior artifact. A renamed artifact belongs to a prior slot.
        """
        if (type(revision) is not int or observed.scope_id != self.scope_id or type(observed.revision) is not int
                or observed.revision != revision or type(slot) is not str or not slot):
            raise ValueError("wrong scope, revision or slot")
        if self.skill_id == FIND:
            counts = observed.search_exact_count, observed.disk_exact_count
            if any(n is not None and (type(n) is not int or n < 0)
                   for n in (*counts, observed.search_result_count)):
                return "needs_reconciliation"
            if any(n is not None and n > 1 for n in counts):
                return "ambiguous"
            if observed.file_exact_match is True:
                if (observed.search_query_entered is True and counts == (1, 1)
                        and observed.search_result_count and observed.search_result_count >= 1):
                    return "search_verified"
                return "needs_reconciliation"
            if observed.stopped:
                return "cancelled"
            # Query entry and a dispatched Enter never establish document_found.
            return "unverified"
        state = observed.folder_state
        if state == "none" and observed.artifact_present is None and observed.new_directory_count is None:
            if (mutation_attempted or observed.in_directory is not True
                    or type(observed.folder_exact_count) is not int):
                return "needs_reconciliation"
            if observed.duplicate_name or observed.folder_exact_count != 0:
                return "duplicate"
            return "cancelled" if observed.stopped else "unverified"
        if (observed.artifact_present is not True or type(observed.new_directory_count) is not int
                or observed.new_directory_count != 1 or observed.duplicate_name
                or type(observed.folder_exact_count) is not int):
            return "needs_reconciliation"
        if (state == "partial" and observed.folder_exact_count == 0
                and observed.artifact_slot_ref is None):
            return "partial_creation"
        if (state == "exact" and observed.folder_exact_count == 1
                and observed.artifact_slot_ref == slot):
            return "folder_final"
        return "needs_reconciliation"


def check_evidence(profile, *, validator, state, observation, observed, scope_ref,
                   session_id, task_id, window_id, skill_version, intent_revision, plan_revision,
                   slot, attests, action=None, result=None):
    """Join D's offline pair to a trusted A read and independent host references.

    The callback must bind *all* opaque refs, freshness, slot and local identity
    to this exact context. Today's A public observation cannot supply these.
    Never manufacture them from a scope alias, task slot or filename.
    """
    from .wire_v03 import utc

    if validator.review_state_evidence(state, observation, expected_scope_ref=scope_ref) is not True:
        raise ValueError("draft evidence rejected")
    evidence = state["explorer_evidence"]
    if (state["skill_id"] != profile.skill_id or state["skill_version"] != skill_version
            or state["parameters"] != {profile.parameter: slot}
            or (state["session_id"], state["task_id"]) != (session_id, task_id)
            or (state["intent_revision"], state["plan_revision"]) != (intent_revision, plan_revision)
            or observation["window_id"] != window_id or observation["active_app"] != "files"
            or utc(observation["timestamp"]) > utc(state["timestamp"])
            or type(evidence["independent_match_count"]) is not int):
        raise ValueError("wrong evidence binding")
    outcome = profile.assess(observed, revision=intent_revision, slot=slot)
    stage = {"partial_creation": "created_pending_name", "folder_final": "folder_final",
             "search_verified": "search_verified"}.get(outcome)
    if not stage or stage != evidence["stage"]:
        raise ValueError("local observation does not support wire evidence")
    if outcome == "partial_creation":
        if state["status"] != outcome or state["completed_steps"] not in (2, 3):
            raise ValueError("inconsistent partial progress")
    elif state["status"] != "completed":
        raise ValueError("inconsistent final progress")
    if result is not None or action is not None:
        if result is None or action is None or outcome != "partial_creation":
            raise ValueError("expected a linked partial action result")
        validator.review_shape_only(action)
        validator.review_shape_only(result)
        if (action["message_type"] != "Action" or result["message_type"] != "ActionResult"
                or action["skill_id"] != CREATE or action["window_id"] != window_id
                or action["skill_version"] != state["skill_version"]
                or action["op"] not in {"choose_new_folder", "fill_folder_name", "confirm_folder_name"}
                or (action["parameters"] and action["parameters"] != state["parameters"])
                or state["completed_steps"] not in {
                    "choose_new_folder": (2,), "fill_folder_name": (2, 3), "confirm_folder_name": (3,)
                }[action["op"]]
                or result["status"] != outcome or result["explorer_evidence"] != evidence
                or result["action_id"] != action["action_id"]
                or result["observation_before"] != action["observation_id"]
                or not (utc(action["timestamp"]) <= utc(observation["timestamp"])
                        <= utc(result["timestamp"]) <= utc(state["timestamp"]))
                or any(action[k] != state[k] or result[k] != state[k]
                       for k in ("task_id", "session_id", "intent_revision", "plan_revision"))):
            raise ValueError("unlinked partial creation")
    if attests is None or attests(state, observation, observed) is not True:
        raise PermissionError("missing independent Explorer attestation")
    return outcome
