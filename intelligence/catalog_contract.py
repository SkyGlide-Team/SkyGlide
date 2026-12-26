"""Track D's actual catalog v1.0 / shared IntentUpdate v0.3.

This is an adapter to the received contract, not a replacement wire format.
The catalog describes intent classification only. It is not a Skill library
and cannot grant any execution right.
"""
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from collections.abc import Mapping
from typing import Any, Literal
from pydantic import Field, model_validator
from .models import InternalModel
from .intent_adapter import IntentEvent

SLOT = re.compile(r"slot_[A-Za-z0-9_-]{1,128}\Z")


class CatalogSkill(InternalModel):
    skill_id: str
    label_ar: str
    application: str
    parameters: tuple[str, ...]
    fixture_policy: Literal["allow_fixture", "confirm", "block"]
    adapter: Literal["browser_adapter_available", "pending_adapter", "blocked_by_policy"]
    templates: dict[str, str]

    @model_validator(mode="after")
    def check_policy(self):
        if len(set(self.parameters)) != len(self.parameters) or not self.parameters:
            raise ValueError("invalid parameter declaration")
        if (self.fixture_policy == "block") != (self.adapter == "blocked_by_policy"):
            raise ValueError("conflicting catalog policy")
        return self


class Catalog:
    def __init__(self, path: str | Path):
        data = Path(path).read_bytes()
        self.sha256 = hashlib.sha256(data).hexdigest()
        obj = json.loads(data)
        if obj["catalog_version"] != "1.0" or obj["team_schema_version"] != "0.3":
            raise ValueError("unsupported catalog/contract version")
        if obj["project"] != "SkyGlide" or obj["live_execution"] is not False:
            raise ValueError("this adapter supports classification/fixture catalog only")
        self.languages = frozenset(obj["languages"])
        self._skills: dict[str, CatalogSkill] = {}
        for item in obj["intents"]:
            skill = CatalogSkill.model_validate_json(json.dumps(item,ensure_ascii=False))
            if skill.skill_id in self._skills:
                raise ValueError("duplicate skill id")
            self._skills[skill.skill_id] = skill
        self.clarification_examples = tuple(obj["clarification_examples"])
        self.term_variants = obj["term_variants"]

    def __getitem__(self, skill_id: str) -> CatalogSkill:
        return self._skills[skill_id].model_copy(deep=True)

    @property
    def skills(self) -> tuple[CatalogSkill, ...]:
        return tuple(self[k] for k in self._skills)


class IntentReference(InternalModel):
    observation_id: str = Field(pattern=r"^obs_[0-9a-f]{3,32}$")
    element_id: str | None = Field(pattern=r"^el_[0-9a-f]{3,32}$")


class IntentUpdateV03(InternalModel):
    schema_version: Literal["0.3"]
    message_type: Literal["IntentUpdate"]
    session_id: str = Field(min_length=1,max_length=128)
    timestamp: str = Field(min_length=1,max_length=64)
    task_id: str = Field(min_length=1,max_length=128)
    intent_id: str = Field(min_length=1,max_length=128)
    update_type: Literal["new","modify","cancel"]
    base_intent_revision: int = Field(ge=0)
    source: str = Field(min_length=1,max_length=64)
    language: str = Field(min_length=1,max_length=32)
    skill_id: str = Field(min_length=1,max_length=128)
    parameters: dict[str,str]
    references: IntentReference | None
    confidence: float | None = Field(default=None,ge=0,le=1)

    @model_validator(mode="after")
    def check_wire(self):
        parsed = datetime.fromisoformat(self.timestamp.replace("Z","+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        if self.update_type == "cancel":
            if self.parameters:
                raise ValueError("cancel must not contain parameters")
        elif any(not SLOT.fullmatch(v) for v in self.parameters.values()):
            raise ValueError("C accepts opaque slot references only")
        return self

    def event(self) -> IntentEvent:
        return IntentEvent(intent_id=self.intent_id,task_id=self.task_id,
                           update_type="new_task" if self.update_type=="new" else self.update_type,
                           base_intent_revision=self.base_intent_revision)


class CatalogVerdict(InternalModel):
    code: Literal["fixture_only","confirmation_required","adapter_pending","blocked","cancel"]
    skill_id: str
    requires_confirmation: bool = False
    live_execution: Literal[False] = False


def validate_update(catalog: Catalog, payload: Mapping[str,Any]) -> tuple[IntentUpdateV03,CatalogVerdict]:
    event = IntentUpdateV03.model_validate(dict(payload))
    return classify_update(catalog, event)


def classify_update(catalog, event):
    """Policy lookup shared by validated, version-specific intent readers."""
    if event.language not in catalog.languages:
        raise ValueError("unknown catalog language")
    try:
        skill = catalog[event.skill_id]
    except KeyError as exc:
        raise ValueError("skill is not in catalog") from exc
    if event.update_type == "cancel":
        return event,CatalogVerdict(code="cancel",skill_id=skill.skill_id)
    if set(event.parameters) != set(skill.parameters):
        raise ValueError("missing or extra parameter slot")
    if skill.fixture_policy == "block":
        code = "blocked"
    elif skill.adapter == "pending_adapter":
        code = "adapter_pending"
    elif skill.fixture_policy == "confirm":
        code = "confirmation_required"
    else:
        code = "fixture_only"
    return event,CatalogVerdict(code=code,skill_id=skill.skill_id,
                              requires_confirmation=skill.fixture_policy=="confirm")
