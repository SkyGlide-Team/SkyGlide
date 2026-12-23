"""Integration with the real SQLite registry. No GUI/model execution claims."""
from pathlib import Path
import tempfile
import unittest

from intelligence import SkyGlideBrain, SkillTemplate, Condition, Effect, Transition, ActionTemplate


def template(version=1, scope="team.local", name="reports.export_csv"):
    # Synthetic shape is not a video demonstration; proves no fixed ID list.
    args = {
        "skill_id": name, "version": version, "application": "reports",
        "scope_id": scope, "aliases": ("طلعي التقرير", "export report"),
        "parameters": {"report_name": "string"},
        "goal": (Condition(fact="artifact.report_name", value="$slot.report_name"),),
        "operators": (Transition(transition_id=f"export_{version}", application="reports",
            scope_id=scope, action=ActionTemplate(type="type_text", target="report.name",
                arguments={"text": "$slot.report_name"}),
            expected_effects=(Effect(fact="artifact.report_name", value="$slot.report_name"),),
            evidence_refs=("demo_segment_1",), source_skill_id=name, source_skill_version=version),)
    }
    return SkillTemplate(**args)


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "brain.sqlite"
        self.brain = SkyGlideBrain(self.path)
        self.r = self.brain.dynamic_skills

    def add(self, t):
        return self.r.register(t, storage_authority=lambda t, d: True)

    def decide(self, t, decision="reviewed", review=True, capability=True, digest=None):
        return self.r.decide(scope_id=t.scope_id, application=t.application, skill_id=t.skill_id,
            version=t.version, digest=digest or t.digest(), reviewer="test_reviewer",
            decision=decision, evidence_refs=("independent_review",),
            review_authority=lambda *args: review, capability_authority=lambda t: capability)

    def available(self, scope="team.local", capability=True, r=None):
        return (r or self.r).available(scope_id=scope, application="reports",
                                       capability_authority=lambda t: capability)

    def test_new_skill_candidate_persists_and_does_not_grant_execution(self):
        t = template()
        self.assertEqual(self.add(t).status, "candidate")
        self.assertEqual(self.available(), ())
        self.decide(t)
        restarted = SkyGlideBrain(self.path)
        self.assertEqual(self.available(r=restarted.dynamic_skills)[0].digest, t.digest())
        self.assertEqual(restarted.approved_operators("reports", "team.local"), ())
        self.assertEqual(self.available(scope="other.scope"), ())
        self.assertEqual(self.available(capability=False), ())

    def test_review_permissions_and_digest(self):
        t = template()
        with self.assertRaises(PermissionError):
            self.r.register(t, storage_authority=lambda *args: False)
        self.add(t)
        with self.assertRaises(PermissionError):
            self.decide(t, review=False)
        with self.assertRaises(PermissionError):
            self.decide(t, capability=False)
        with self.assertRaises(ValueError):
            self.decide(t, digest="bad")
        self.assertEqual(self.available(), ())

    def test_new_version_and_retirement_do_not_resurrect_old(self):
        a, b = template(), template(2)
        self.add(a); self.decide(a)
        self.add(b)
        self.assertEqual(self.available()[0].template.version, 1)
        self.decide(b)
        self.assertEqual(self.available()[0].template.version, 2)
        self.decide(b, "retired")
        self.assertEqual(self.available(), ())
        with self.assertRaises(ValueError):
            self.decide(b)
        with self.assertRaises(ValueError):
            self.add(template(1).model_copy(update={"aliases": ("different",)}))

    def test_idempotence_collision_and_no_out_of_order_review(self):
        a, b = template(), template(2)
        self.assertEqual(self.add(a), self.add(a))
        self.add(b); self.decide(b)
        with self.assertRaises(ValueError):
            self.decide(a)
        with self.assertRaises(ValueError):
            self.add(a.model_copy(update={"aliases": ("new alias",)}))

    def test_slot_and_scope_validation(self):
        t = template()
        bad_goal = (Condition(fact="artifact.report_name", value="slot_private_42"),)
        with self.assertRaises(ValueError):
            self.add(t.model_copy(update={"goal": bad_goal}))
        with self.assertRaises(ValueError):
            self.add(t.model_copy(update={"scope_id": "other.scope"}))
        with self.assertRaises(ValueError):
            self.add(t.model_copy(update={"parameters": {"different": "string"}}))
        # Actual storage contains only the template, not bound input.
        self.add(t)
        self.assertNotIn(b"slot_private_42", self.path.read_bytes())

    def test_unapproved_and_rejected_not_available(self):
        t = template()
        self.add(t); self.decide(t, "rejected")
        self.assertEqual(self.available(), ())
        with self.assertRaises(ValueError):
            self.decide(t)


if __name__ == "__main__":
    unittest.main()
