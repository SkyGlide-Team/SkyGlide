"""Versioned SQLite repository for symbolic operators; never stores raw media."""
import sqlite3
from pathlib import Path

from .models import Transition
from .experience import Experience, EvidenceSummary, summarize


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
        self._db.execute("""
            CREATE TABLE IF NOT EXISTS experiences (
                application TEXT NOT NULL, scope_id TEXT NOT NULL, window_id TEXT NOT NULL,
                action_id TEXT NOT NULL, before_id TEXT NOT NULL, after_id TEXT NOT NULL,
                pattern_id TEXT NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY (application, scope_id, action_id),
                UNIQUE(application, scope_id, window_id, before_id, after_id)
            )
        """)
        self._db.execute("""
            CREATE INDEX IF NOT EXISTS experiences_pattern ON experiences(pattern_id)
        """)
        self._db.execute("""
            CREATE TABLE IF NOT EXISTS learned_patterns (
                transition_id TEXT PRIMARY KEY, pattern_id TEXT NOT NULL
            )
        """)
        self._db.execute("""
            CREATE TABLE IF NOT EXISTS rule_feedback (
                transition_id TEXT NOT NULL,
                revision INTEGER NOT NULL,
                action_id TEXT NOT NULL UNIQUE,
                outcome TEXT NOT NULL CHECK(outcome IN ('verified','mismatch')),
                PRIMARY KEY(transition_id,revision,action_id),
                FOREIGN KEY(transition_id,revision) REFERENCES transition_versions(transition_id,revision)
            )
        """)
        self._db.commit()

    def record_rule_feedback(self, transition_id: str, revision: int, action_id: str,
                             outcome: str, *, approved_for_storage: bool):
        """Persist observed structural reliability only, never bound values.
        A verified contradiction suspends the particular reviewed revision.
        Repeated evidence is idempotent; explicit review creates a new revision.
        """
        if not approved_for_storage:
            raise PermissionError("rule feedback storage denied")
        if outcome not in {"verified","mismatch"} or not action_id:
            raise ValueError("invalid feedback")
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            item=self._db.execute("SELECT payload FROM transition_versions WHERE transition_id=? AND revision=?",
                                  (transition_id,revision)).fetchone()
            if item is None or Transition.model_validate_json(item[0]).status!="approved":
                raise ValueError("feedback must refer to a reviewed template revision")
            previous=self._db.execute("SELECT transition_id,revision,outcome FROM rule_feedback WHERE action_id=?",
                                      (action_id,)).fetchone()
            if previous is not None and previous!=(transition_id,revision,outcome):
                raise ValueError("feedback action identity collision")
            if previous is None:
                self._db.execute("INSERT INTO rule_feedback VALUES (?,?,?,?)",
                                 (transition_id,revision,action_id,outcome))

    def rule_feedback(self, transition_id: str, revision: int) -> dict:
        rows=self._db.execute("SELECT outcome,COUNT(*) FROM rule_feedback WHERE transition_id=? AND revision=? GROUP BY outcome",
                              (transition_id,revision)).fetchall()
        counts=dict(rows)
        return {"verified":counts.get("verified",0),"mismatch":counts.get("mismatch",0),
                "suspended":counts.get("mismatch",0)>0}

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
        if candidate.transition_id.startswith("exp_"):
            raise ValueError("experience candidates must use publish_experience_candidate")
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
            linked = self._db.execute("SELECT pattern_id FROM learned_patterns WHERE transition_id=?",
                                      (transition_id,)).fetchone()
            if approve and transition_id.startswith("exp_"):
                if not linked:
                    raise ValueError("experience provenance missing")
                summary = self.experience_summary(linked[0])
                if summary.candidate is None or summary.candidate.transition_id != transition_id:
                    raise ValueError("experience lacks consistent support; review rejected")
                if not set(reviewed_evidence_refs) <= set(summary.evidence_refs):
                    raise ValueError("review must reference recorded supporting evidence")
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
        approved = []
        for t in items:
            if t.status != "approved" or (t.application, t.scope_id) != (application, scope_id):
                continue
            if self.rule_feedback(t.transition_id,t.revision)["suspended"]:
                continue
            if t.transition_id.startswith("exp_"):
                linked = self._db.execute("SELECT pattern_id FROM learned_patterns WHERE transition_id=?",
                                          (t.transition_id,)).fetchone()
                if not linked:
                    continue
                summary = self.experience_summary(linked[0])
                if summary.candidate is None or summary.candidate.transition_id != t.transition_id:
                    # Suspend contradictory learned rules; do not erase their history.
                    continue
            approved.append(t)
        return tuple(approved)

    def record_experience(self, experience: Experience, *,
                          approved_for_storage: bool) -> EvidenceSummary:
        """Idempotent evidence ingestion. Replay cannot inflate support."""
        if not approved_for_storage:
            raise PermissionError("experience payload not authorized for persistence")
        experience = Experience.model_validate_json(experience.model_dump_json())
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            existing = self._db.execute(
                "SELECT payload FROM experiences WHERE application=? AND scope_id=? AND action_id=?",
                (experience.application, experience.scope_id, experience.action_id),
            ).fetchone()
            if existing:
                if Experience.model_validate_json(existing[0]).model_dump_json() != experience.model_dump_json():
                    raise ValueError("action ID reused with different evidence")
            else:
                repeated = self._db.execute("""
                    SELECT 1 FROM experiences WHERE application=? AND scope_id=? AND window_id=?
                    AND (before_id=? OR after_id=?) LIMIT 1
                """, (experience.application, experience.scope_id, experience.window_id,
                      experience.before_id, experience.after_id)).fetchone()
                if repeated:
                    raise ValueError("replayed before or after evidence")
                try:
                    self._db.execute("INSERT INTO experiences VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                     (experience.application, experience.scope_id, experience.window_id,
                                      experience.action_id, experience.before_id, experience.after_id,
                                      experience.pattern_id, experience.model_dump_json()))
                except sqlite3.IntegrityError as exc:
                    raise ValueError("same observation pair already recorded") from exc
            return self.experience_summary(experience.pattern_id)

    def experience_summary(self, pattern_id: str) -> EvidenceSummary:
        rows = self._db.execute("SELECT payload FROM experiences WHERE pattern_id=? ORDER BY action_id",
                                (pattern_id,)).fetchall()
        if not rows:
            raise KeyError(pattern_id)
        return summarize(tuple(Experience.model_validate_json(row[0]) for row in rows))

    def publish_experience_candidate(self, pattern_id: str, *,
                                     approved_for_storage: bool) -> Transition:
        """Materialize evidence as a candidate, never auto-approve."""
        if not approved_for_storage:
            raise PermissionError("candidate payload not authorized for persistence")
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            summary = self.experience_summary(pattern_id)
            candidate = summary.candidate
            if candidate is None:
                raise ValueError("experience is inconsistent, unchanged or insufficient")
            try:
                return self.get(candidate.transition_id)
            except KeyError:
                self._db.execute("INSERT INTO transition_versions VALUES (?, ?, ?)",
                                 (candidate.transition_id, 1, candidate.model_dump_json()))
                self._db.execute("INSERT INTO learned_patterns VALUES (?, ?)",
                                 (candidate.transition_id, pattern_id))
                return candidate

