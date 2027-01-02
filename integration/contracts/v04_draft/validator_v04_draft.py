"""Offline draft validator. Never calls an adapter, changes files, or runs actions."""
import importlib.util
import json
from pathlib import Path
import jsonschema
from build_draft import build, build_review, load_base, FILE_SKILL, BLOCKED_KINDS
from explorer_contract_review import FIND, PARTIAL, CREATED

class DraftValidator:
    def __init__(self, base_path, a_root, draft_path=None):
        self.base = load_base(base_path)
        expected = build(self.base)
        path = Path(draft_path or Path(__file__).with_name("SkyGlide_Contracts_v0.4_DRAFT.json"))
        self.draft = json.loads(path.read_text(encoding="utf-8"))
        if self.draft != expected:
            raise ValueError("unreviewed v0.4 draft change")
        jsonschema.Draft7Validator.check_schema(self.draft)
        self.checker = jsonschema.Draft7Validator(self.draft)
        review = build_review(self.base)
        jsonschema.Draft7Validator.check_schema(review)
        self.review_checker = jsonschema.Draft7Validator(review)
        # Reuse A's genuine semantic checks. A's file uses a different byte
        # representation in the inspected checkout, so require structural equality.
        source = Path(a_root) / "skyglide" / "skyglide_contracts.py"
        spec = importlib.util.spec_from_file_location("team_contract_v03", source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if module.SCHEMA != self.base:
            raise ValueError("A and C v0.3 schemas differ; coordinate before continuing")
        self.team = module

    def validate(self, message):
        if not isinstance(message, dict):
            raise ValueError("expected_object")
        version = message.get("schema_version")
        if version == "0.3":
            return self.team.validate_message(message)
        if version != "0.4":
            raise ValueError("unsupported_contract_version")
        if message.get("skill_id") == FILE_SKILL and message.get("message_type") in BLOCKED_KINDS:
            raise ValueError("files_create_folder_blocked_pending_A")
        if message.get("skill_id") == FIND and message.get("message_type") in BLOCKED_KINDS:
            raise ValueError("files_find_file_blocked_pending_A")
        if not self.checker.is_valid(message):
            raise ValueError("draft_schema_mismatch")
        # The draft introduces no new executable operation: run existing semantics.
        self.team.validate_message(dict(message, schema_version="0.3"))
        return message

    def review_shape_only(self, message):
        """Strictly offline shape validation. NEVER grants execution authority."""
        if not isinstance(message,dict) or message.get("schema_version") != "0.4":
            raise ValueError("expected_v04_review_message")
        if not self.review_checker.is_valid(message):
            raise ValueError("review_schema_mismatch")
        if message.get("message_type")=="ActionResult" and message.get("status")==PARTIAL and message["observation_before"]==message["observation_after"]:
            raise ValueError("missing_fresh_observation")
        if message.get("message_type")=="Observation":
            predicates=[f["predicate"] for f in message["facts"]]
            if len(predicates)!=len(set(predicates)):
                raise ValueError("conflicting_evidence")
        ev=message.get("explorer_evidence")
        if ev:
            ref=message.get("last_observation_id",message.get("observation_after",message.get("observation_id")))
            if ref != ev["observation_id"]:
                raise ValueError("evidence_observation_mismatch")
        return message

    def review_approval_identity(self, action, approval, *, current_intent_revision, current_plan_revision):
        """Compare review message identities only. No trusted approval authority."""
        self.review_shape_only(action); self.review_shape_only(approval)
        if action.get("message_type")!="Action" or approval.get("message_type")!="ApprovalDecision":
            raise ValueError("wrong_approval_message_type")
        if not action["requires_approval"] or approval["decision"]!="approved":
            raise ValueError("approval_required")
        keys=("session_id","task_id","action_id","approval_id","observation_id","intent_revision","plan_revision")
        if any(action[k]!=approval[k] for k in keys):
            raise ValueError("approval_binding")
        if action["intent_revision"]!=current_intent_revision or action["plan_revision"]!=current_plan_revision:
            raise ValueError("stale_revision")
        if not (self.team.utc(action["timestamp"]) <= self.team.utc(approval["timestamp"]) <= self.team.utc(action["expires_at"])):
            raise ValueError("approval_expired_or_early")
        return True

    def review_state_evidence(self, state, observation, *, expected_scope_ref):
        """Offline consistency of supplied evidence, not proof of runtime authenticity."""
        self.review_shape_only(state); self.review_shape_only(observation)
        if state.get("message_type")!="TaskState" or observation.get("message_type")!="Observation":
            raise ValueError("wrong_evidence_message_type")
        ev=state.get("explorer_evidence")
        if not ev or ev!=observation.get("explorer_evidence") or state["session_id"]!=observation["session_id"]:
            raise ValueError("missing_or_mismatched_evidence")
        if ev["scope_ref"]!=expected_scope_ref:
            raise ValueError("scope_mismatch")
        if state["status"]==PARTIAL:
            expected={"predicate":CREATED,"arguments":{}}
        elif state["skill_id"]==FILE_SKILL:
            expected={"predicate":"folder_exact_name","arguments":state["parameters"]}
        else:
            expected={"predicate":"document_found","arguments":state["parameters"]}
        if expected not in observation["facts"]:
            raise ValueError("effect_not_verified")
        return True

    def validate_trace(self, messages):
        if not isinstance(messages, list) or not messages:
            raise ValueError("invalid_trace")
        for msg in messages:
            self.validate(msg)
        if len({msg["schema_version"] for msg in messages}) != 1:
            raise ValueError("mixed_contract_versions")
        return self.team.validate_trace([dict(msg, schema_version="0.3") for msg in messages])
