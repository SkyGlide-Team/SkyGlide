"""Offline draft validator. Never calls an adapter, changes files, or runs actions."""
import importlib.util
import json
from pathlib import Path
import jsonschema
from build_draft import build, load_base, FILE_SKILL, BLOCKED_KINDS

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
        if not self.checker.is_valid(message):
            raise ValueError("draft_schema_mismatch")
        # The draft introduces no new executable operation: run existing semantics.
        self.team.validate_message(dict(message, schema_version="0.3"))
        return message

    def validate_trace(self, messages):
        if not isinstance(messages, list) or not messages:
            raise ValueError("invalid_trace")
        for msg in messages:
            self.validate(msg)
        if len({msg["schema_version"] for msg in messages}) != 1:
            raise ValueError("mixed_contract_versions")
        return self.team.validate_trace([dict(msg, schema_version="0.3") for msg in messages])
