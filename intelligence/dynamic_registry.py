"""Local versioned skill registry for the Brain (internal, NOT a wire schema).

A registry entry describes knowledge; it is not a permission or executable
command. The existing v0.3 path does not consume entries from this registry.
The app must supply trusted storage, review and runtime capability authorities.
"""
from collections.abc import Callable
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from typing import Literal

from pydantic import Field, model_validator

from .models import Condition, InternalModel, Transition

_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,127}\Z")
_PARAM = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}\Z")


class SkillTemplate(InternalModel):
    """Normalized candidate from a reviewed B/C adapter, not raw model JSON.

    Only symbolic parameter references may stand for task-specific values.
    Trusted storage policy must independently review any literal constants,
    aliases or evidence identifiers before persistence.
    """
    skill_id: str
    version: int = Field(ge=1)
    application: str
    scope_id: str
    aliases: tuple[str, ...] = Field(min_length=1, max_length=32)
    parameters: dict[str, Literal["string", "integer", "number", "boolean", "string[]"]]
    goal: tuple[Condition, ...] = Field(min_length=1, max_length=32)
    operators: tuple[Transition, ...] = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def check_template(self):
        if not all(_NAME.fullmatch(s) for s in (self.skill_id, self.application, self.scope_id)):
            raise ValueError("invalid symbolic identity")
        if len(self.parameters) > 16 or not all(_PARAM.fullmatch(n) for n in self.parameters):
            raise ValueError("invalid parameter declaration")
        if any(not a.strip() or len(a) > 256 for a in self.aliases):
            raise ValueError("invalid alias")
        if len({c.fact for c in self.goal}) != len(self.goal):
            raise ValueError("duplicate goal fact")
        if len({op.transition_id for op in self.operators}) != len(self.operators):
            raise ValueError("duplicate operator identity")
        used_goal, used_ops = set(), set()

        def ref(value, used):
            if type(value) is str:
                if value.startswith("slot_"):
                    raise ValueError("task-specific slot cannot be persisted")
                if value.startswith("$slot."):
                    name = value[len("$slot."):]
                    if name not in self.parameters:
                        raise ValueError("undeclared parameter reference")
                    used.add(name)

        for c in self.goal:
            ref(c.value, used_goal)
        for op in self.operators:
            if (op.source_skill_id, op.source_skill_version, op.application, op.scope_id) != (
                self.skill_id, self.version, self.application, self.scope_id
            ):
                raise ValueError("operator outside exact skill/version/app/scope")
            if op.status != "candidate" or op.revision != 1 or op.reviewed_by or op.reviewed_evidence_refs:
                raise ValueError("registration requires inert candidate operators")
            for value in op.action.arguments.values():
                ref(value, used_ops)
            for pred in (*op.preconditions, *op.expected_effects, *op.predicted_effects):
                ref(pred.value, used_ops)
        if used_goal != set(self.parameters) or used_ops != set(self.parameters):
            raise ValueError("each parameter must participate in goal and operators")
        return self

    def digest(self) -> str:
        canonical = json.dumps(self.model_dump(mode="json"), sort_keys=True,
                               ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class SkillRecord(InternalModel):
    template: SkillTemplate
    digest: str
    status: Literal["candidate", "reviewed", "rejected", "retired"]
    reviewer: str | None = None
    review_refs: tuple[str, ...] = ()


StorageAuthority = Callable[[SkillTemplate, str], bool]
CapabilityAuthority = Callable[[SkillTemplate], bool]
ReviewAuthority = Callable[[SkillTemplate, str, str, str, tuple[str, ...]], bool]


class DynamicSkillRegistry:
    """Persist immutable definitions; review exact digest, never auto-approve.

    Each operation opens its own SQLite connection. No raw task input or
    observations belong here. Reviewed metadata is discoverable only with the
    current capability authority. No direct action dispatch/approval exists.
    """

    def __init__(self, path: str | Path):
        if str(path) == ":memory:":
            raise ValueError("registry requires a persistent local path")
        self.path = Path(path)
        with self._connection() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS dynamic_skill_versions (
                    scope_id TEXT NOT NULL,
                    application TEXT NOT NULL,
                    skill_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    digest TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('candidate','reviewed','rejected','retired')),
                    reviewer TEXT,
                    review_refs TEXT NOT NULL DEFAULT '[]',
                    PRIMARY KEY(scope_id,application,skill_id,version)
                )
            """)

    @contextmanager
    def _connection(self, *, timeout=5.0):
        db = sqlite3.connect(self.path, timeout=timeout)
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _key(template: SkillTemplate):
        return (template.scope_id, template.application, template.skill_id, template.version)

    @staticmethod
    def _record(row):
        template = SkillTemplate.model_validate_json(row[0])
        digest = row[1]
        if template.digest() != digest:
            raise ValueError("skill record integrity mismatch")
        return SkillRecord(template=template, digest=digest, status=row[2],
                           reviewer=row[3], review_refs=tuple(json.loads(row[4])))

    def _get(self, db, key):
        row = db.execute("""
            SELECT payload,digest,status,reviewer,review_refs FROM dynamic_skill_versions
            WHERE scope_id=? AND application=? AND skill_id=? AND version=?
        """, key).fetchone()
        if row is None:
            raise KeyError("skill version not registered")
        return self._record(row)

    def register(self, template: SkillTemplate, *, storage_authority: StorageAuthority):
        # Round trip rejects invalid nested mutations in Pydantic frozen models.
        template = SkillTemplate.model_validate_json(template.model_dump_json())
        digest = template.digest()
        if not storage_authority(template.model_copy(deep=True), digest):
            raise PermissionError("skill storage not authorized")
        key = self._key(template)
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                old = self._get(db, key)
            except KeyError:
                latest = db.execute("""
                    SELECT MAX(version) FROM dynamic_skill_versions
                    WHERE scope_id=? AND application=? AND skill_id=?
                """, key[:3]).fetchone()[0]
                if latest is not None and template.version <= latest:
                    raise ValueError("new version must increase monotonically")
                db.execute("""
                    INSERT INTO dynamic_skill_versions(
                        scope_id,application,skill_id,version,digest,payload,status
                    ) VALUES(?,?,?,?,?,?,'candidate')
                """, (*key, digest, template.model_dump_json()))
                return self._get(db, key)
            if old.digest != digest:
                raise ValueError("immutable skill version collision")
            return old

    def get(self, *, scope_id: str, application: str, skill_id: str, version: int):
        with self._connection() as db:
            return self._get(db, (scope_id, application, skill_id, version))

    def decide(self, *, scope_id: str, application: str, skill_id: str, version: int,
               digest: str, reviewer: str, decision: Literal["reviewed","rejected","retired"],
               evidence_refs: tuple[str, ...], review_authority: ReviewAuthority,
               capability_authority: CapabilityAuthority | None = None):
        if decision not in {"reviewed", "rejected", "retired"} or not reviewer.strip() or not evidence_refs:
            raise ValueError("explicit decision, reviewer and evidence required")
        if any(not ref.strip() or ref.startswith("slot_") for ref in evidence_refs):
            raise ValueError("invalid review reference")
        key = (scope_id, application, skill_id, version)
        with self._connection() as db:
            old = self._get(db, key)
        if old.digest != digest:
            raise ValueError("review digest mismatch")
        if decision == "reviewed" and (
                capability_authority is None or
                not capability_authority(old.template.model_copy(deep=True))):
            raise PermissionError("active runtime capabilities were not approved")
        if not review_authority(old.template.model_copy(deep=True), digest, reviewer, decision, evidence_refs):
            raise PermissionError("review not authorized")
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            current = self._get(db, key)
            if current != old:
                raise ValueError("registry status changed concurrently")
            allowed = {"candidate": {"reviewed", "rejected"}, "reviewed": {"retired"}}
            if decision not in allowed.get(current.status, set()):
                raise ValueError("invalid skill review transition")
            if decision == "reviewed":
                # A newer reviewed release/retirement cannot be silently rolled back.
                newest = db.execute("""
                    SELECT MAX(version) FROM dynamic_skill_versions
                    WHERE scope_id=? AND application=? AND skill_id=?
                        AND status IN ('reviewed','retired')
                """, key[:3]).fetchone()[0]
                if newest is not None and version <= newest:
                    raise ValueError("cannot approve an older skill release")
            db.execute("""
                UPDATE dynamic_skill_versions SET status=?,reviewer=?,review_refs=?
                WHERE scope_id=? AND application=? AND skill_id=? AND version=?
            """, (decision, reviewer, json.dumps(evidence_refs), *key))
            return self._get(db, key)

    def available(self, *, scope_id: str, application: str,
                  capability_authority: CapabilityAuthority) -> tuple[SkillRecord, ...]:
        """Discovery snapshot for D; capability decision is not dispatch consent.

        Only the latest reviewed release is exposed. Retiring it does not
        resurrect an older release. Recheck scope, version, digest and live
        policy at every eventual runtime binding/dispatch.
        """
        with self._connection() as db:
            rows = db.execute("""
                SELECT v.payload,v.digest,v.status,v.reviewer,v.review_refs
                FROM dynamic_skill_versions v
                JOIN (
                    SELECT skill_id, MAX(version) AS version FROM dynamic_skill_versions
                    WHERE scope_id=? AND application=? AND status IN ('reviewed','retired')
                    GROUP BY skill_id
                ) latest ON latest.skill_id=v.skill_id AND latest.version=v.version
                WHERE v.scope_id=? AND v.application=? AND v.status='reviewed'
                ORDER BY v.skill_id
            """, (scope_id, application, scope_id, application)).fetchall()
        result = []
        for row in rows:
            item = self._record(row)
            if capability_authority(item.template.model_copy(deep=True)):
                result.append(item)
        return tuple(result)

    def current_reviewed(self, record: SkillRecord, *, capability_authority: CapabilityAuthority) -> bool:
        """Revalidate one pinned release, without scanning unrelated skills.

        Runtime readers never wait behind a registry writer: block the
        proposed action instead of delaying the input/stop gate.
        """
        key = self._key(record.template)
        try:
            with self._connection(timeout=0) as db:
                current = self._get(db, key)
                latest = db.execute("""
                    SELECT MAX(version) FROM dynamic_skill_versions
                    WHERE scope_id=? AND application=? AND skill_id=?
                        AND status IN ('reviewed','retired')
                """, key[:3]).fetchone()[0]
            return (current.status == "reviewed" and current.digest == record.digest
                    and current.template.version == latest
                    and capability_authority(current.template.model_copy(deep=True)) is True)
        except (ValueError, KeyError, sqlite3.Error):
            return False

    def start_if_current(self, record: SkillRecord, *, capability_authority: CapabilityAuthority,
                         start: Callable[[], bool]) -> bool:
        """Serialize the short actual-start callback against registry review changes.

        The host must perform all live permission/target checks and actually start,
        not enqueue, in this callback. Authority and start must be local, short,
        non-reentrant and must not write this registry. This is not a substitute
        for the runtime's own atomic authorization or physical stop.
        """
        key = self._key(record.template)
        with self._connection(timeout=0) as db:
            try:
                db.execute("BEGIN IMMEDIATE")
            except sqlite3.OperationalError:
                return False
            try:
                current = self._get(db, key)
            except (KeyError, ValueError, sqlite3.Error):
                return False
            latest = db.execute("""
                SELECT MAX(version) FROM dynamic_skill_versions
                WHERE scope_id=? AND application=? AND skill_id=?
                    AND status IN ('reviewed','retired')
            """, key[:3]).fetchone()[0]
            if (current.status != "reviewed" or current.digest != record.digest
                    or current.template.version != latest
                    or not capability_authority(current.template.model_copy(deep=True))):
                return False
            return start()
