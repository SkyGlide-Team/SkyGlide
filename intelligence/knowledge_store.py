"""Versioned SQLite repository for symbolic operators; never stores raw media."""
import sqlite3
from pathlib import Path

from .models import Transition


class KnowledgeStore:
    def __init__(self, path: str | Path):
        self._db = sqlite3.connect(str(path))
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.execute("""
            CREATE TABLE IF NOT EXISTS transition_versions (
                transition_id TEXT NOT NULL,
                revision INTEGER NOT NULL,
                payload TEXT NOT NULL,
                PRIMARY KEY (transition_id, revision)
            )
        """)
        self._db.commit()

    def close(self):
        self._db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def get(self, transition_id: str) -> Transition:
        row = self._db.execute(
            "SELECT payload FROM transition_versions WHERE transition_id=? ORDER BY revision DESC LIMIT 1",
            (transition_id,),
        ).fetchone()
        if not row:
            raise KeyError(transition_id)
        return Transition.model_validate_json(row[0])

    def add_candidate(self, candidate: Transition, *, approved_for_storage: bool) -> Transition:
        # The trusted caller must apply local redaction/storage policy upstream.
        if not approved_for_storage:
            raise PermissionError("knowledge payload not authorized for persistence")
        if candidate.status != "candidate" or candidate.revision != 1:
            raise ValueError("only a new candidate can be inserted")
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                existing = self.get(candidate.transition_id)
            except KeyError:
                self._db.execute("INSERT INTO transition_versions VALUES (?, ?, ?)",
                                 (candidate.transition_id, 1, candidate.model_dump_json()))
                return candidate
            # Same ID must not silently overwrite a different operator or status.
            previous = existing.model_dump(exclude={"status", "revision", "reviewed_by", "reviewed_evidence_refs"})
            incoming = candidate.model_dump(exclude={"status", "revision", "reviewed_by", "reviewed_evidence_refs"})
            if previous != incoming:
                raise ValueError("transition ID collision or conflicting evidence")
            return existing

    def review(self, transition_id: str, *, reviewer: str, approve: bool,
               reviewed_evidence_refs: tuple[str, ...], expected_revision: int) -> Transition:
        if not reviewer.strip() or not reviewed_evidence_refs:
            raise ValueError("explicit reviewer and supporting evidence required")
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            current = self.get(transition_id)
            if current.revision != expected_revision:
                raise ValueError("concurrent revision changed; reload before review")
            if current.status == "retired":
                raise ValueError("retired operator cannot be silently reactivated")
            updated = Transition.model_validate({
                **current.model_dump(),
                "revision": current.revision + 1,
                "status": "approved" if approve else "retired",
                "reviewed_by": reviewer,
                "reviewed_evidence_refs": reviewed_evidence_refs,
            })
            self._db.execute("INSERT INTO transition_versions VALUES (?, ?, ?)",
                             (transition_id, updated.revision, updated.model_dump_json()))
            return updated

    def active(self, *, application: str, scope_id: str) -> tuple[Transition, ...]:
        rows = self._db.execute("""
            SELECT t.payload FROM transition_versions t
            JOIN (SELECT transition_id, MAX(revision) AS rev FROM transition_versions GROUP BY transition_id) v
              ON t.transition_id=v.transition_id AND t.revision=v.rev
            ORDER BY t.transition_id
        """).fetchall()
        items = (Transition.model_validate_json(row[0]) for row in rows)
        return tuple(t for t in items if t.status == "approved" and
                      t.application == application and t.scope_id == scope_id)
