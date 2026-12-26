"""Local negative and persistence checks against an extracted package. No desktop actions."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

root = Path(sys.argv.pop(1)).resolve()
sys.path[:0] = [str(root/p) for p in ("app","c","c/integration/track_c_review",
                    "c/evaluation/track_c/live","d","rename","a","a/vendor/localdive/src")]
from desktop import text_proposal, Folder
from skills import Library, select, RELEASE
from server import Session


class Checks(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.lib = Library(root,self.home)

    def approved(self):
        self.lib.change("import",RELEASE)
        return self.lib.change("review", RELEASE, "ترتيب كتبي")

    def test_separate_decisions(self):
        self.assertEqual(self.lib.change("import",RELEASE).status,"candidate")
        with self.assertRaises(ValueError):
            self.lib.lookup("ترتيب كتبي")
        with self.assertRaises(ValueError):
            self.lib.change("review","0"*64,"ترتيب كتبي")
        with self.assertRaises(ValueError):
            self.lib.change("review",RELEASE,"إلغاء المهمة")

    def test_restart_and_ambiguity(self):
        row = self.approved()
        reopened = Library(root,self.home)
        self.assertEqual(reopened.lookup("ترتيب كتبي"),row)
        second = row.model_copy(update={"digest":"a"*64})
        with self.assertRaises(ValueError):
            select(row.template.aliases[0],(row,second),"ترتيب كتبي")
        with self.assertRaises(ValueError):
            reopened.lookup("ترتيب كتبي الآن")

    def test_revoked_snapshot(self):
        row = self.approved()
        self.lib.change("revoke",RELEASE)
        with self.assertRaises(ValueError):
            self.lib.lookup("ترتيب كتبي")
        self.assertFalse(self.lib.registry.start_if_current(row,
            capability_authority=self.lib.caps.supports,start=lambda:self.fail("retired skill started")))
        with self.assertRaises(ValueError):
            self.lib.change("review",RELEASE,"ترتيب كتبي")

    def test_unknown_capability(self):
        row = self.approved()
        missing = self.lib.caps.model_copy(update={"actions":self.lib.caps.actions[:-1]})
        self.assertFalse(self.lib.registry.start_if_current(row,
            capability_authority=missing.supports,start=lambda:self.fail("missing capability started")))

    def test_old_session_and_consent(self):
        session = Session(root,self.home)
        stale = session.id
        session.reset()
        for key,consent in ((stale,True),(session.id,False),(session.id,1)):
            with self.assertRaises(ValueError):
                session.command("import",dict(id=key,digest=RELEASE,consent=consent))
        self.assertIsNone(self.lib.record())

    def test_literal_not_inferred(self):
        for bad in ("لا تسوي مجلد في المفضلة اسمه خاص", "سمّه السابق", "أرسل البريد", "سوي مجلد"):
            with self.assertRaises(ValueError):
                text_proposal(bad)
        self.assertEqual(text_proposal("لا، سمّه موضوع جديد")["folder_name"],"موضوع جديد")
        self.assertEqual(text_proposal("ألغ المهمة")["update_type"],"cancel")

    def test_text_to_replayed_voice_same_host(self):
        sys.path.insert(0,str(root/"a/tests"))
        sys.path.insert(0,str(root/"d/tests/track_d"))
        from test_runtime import MockBookmarks
        from track_d.shared_voice import compose
        from track_d.local_control import APPROVAL_IDENTITY
        from check_shared_voice import wait
        backend = MockBookmarks()
        voice, starts, brain = compose(root/"a",root/"c",backend,self.home/"task.sqlite")
        if hasattr(brain,"close"):
            self.addCleanup(brain.close)
        self.addCleanup(voice.close)
        folder = Folder.__new__(Folder)
        folder.voice = voice
        folder.stage("سوي مجلد في المفضلة اسمه مسودة")
        voice.commit(voice.status()["candidate"]["id"])
        prior = wait(voice,"approval")
        epoch = voice.arm()["epoch"]
        with self.assertRaises(ValueError):
            voice.approve({k:prior[k] for k in APPROVAL_IDENTITY},True)
        voice.claim("synthetic")
        voice.stage("synthetic",epoch,dict(update_type="modify",skill_id="bookmarks.create_folder",
            folder_name="تجربة"),"لا، سمّه تجربة")
        voice.commit(voice.status()["candidate"]["id"])
        new = wait(voice,"approval")
        self.assertEqual(new["task_id"],prior["task_id"])
        self.assertEqual(new["intent_revision"],2)
        self.assertTrue(voice.approve({k:new[k] for k in APPROVAL_IDENTITY},True)["accepted"])
        wait(voice,"succeeded")
        self.assertEqual([rev for op,rev,ok in starts if ok and op=="save"],[2])
        self.assertEqual(backend.read().folder_names.count("تجربة"),1)
        self.assertTrue(voice.stop_from_control()["verified_before_stop"])

    def test_research_is_inert(self):
        self.approved()
        evidence = self.lib.evidence
        self.assertEqual(len(evidence["pending"]),5)
        for skill, review in evidence["pending"].items():
            self.assertFalse(review["executable"])
            with self.assertRaises(ValueError):
                self.lib.lookup(skill)
        self.assertEqual(evidence["human"]["NB21"]["skill"],"bookmarks.create_folder")
        self.assertIsNone(evidence["human"]["NB20"]["session"])


if __name__=="__main__":
    unittest.main()
