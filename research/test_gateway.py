import asyncio, json, tempfile, unittest, time
from pathlib import Path
from novel_gateway import *

def t(role,name): return {"role":role,"name":name}
def sample():
    # AUTHORED smoke fixture only. Never supplied to Qwen.
    return {"objective":"Set review status","description":"Choose a status",
            "parameters":{"status":"string"},"preconditions":[{"target":t("combobox","Review status"),"state":"visible"}],
            "steps":[{"action":"select","target":t("combobox","Review status"),"parameter":"status","key":None,"frame":0},
                     {"action":"click","target":t("button","Apply"),"parameter":None,"key":None,"frame":1}],
            "expected_effects":["Status applied"],"verification":[{"target":t("button","Applied"),"state":"visible"}],"uncertainties":[]}

class FakeAdapter:
    scope="fixture"; isolated=True
    def __init__(self): self.value=None; self.applied=False
    async def condition(self,c): return c["target"]["name"]=="Review status" or self.applied
    async def act(self,s,slots):
        if s["action"]=="select": self.value=slots[s["parameter"]]
        elif s["action"]=="click": self.applied=True
    async def observe(self): return "fixture@example.invalid"

class Tests(unittest.TestCase):
    def test_scope(self):
        with self.assertRaises(Blocked): Gate("fixture").text("safe","other","local")
    def test_local_egress(self):
        with self.assertRaises(Blocked): Gate("fixture").text("safe","fixture","network")
    def test_colab_requires_review(self):
        with self.assertRaises(Blocked): Gate("fixture","colab_synthetic").text("safe","fixture","colab_runtime")
    def test_secure_field(self):
        self.assertEqual(Gate("fixture").text("unknown secret","fixture","local",secure_field=True),"[REDACTED_SECURE_FIELD]")
    def test_frame_review(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.png";p.write_bytes(b"synthetic bytes only")
            g=Gate("fixture")
            self.assertEqual(g.reviewed_frames([p],[digest(p.read_bytes())],"fixture","local"),[p.read_bytes()])
            p.write_bytes(b"changed")
            with self.assertRaises(Blocked): g.reviewed_frames([p],["wrong"],"fixture","local")
    def test_json(self):
        c=parse(json.dumps(sample()),2)
        self.assertFalse(c["execution_allowed"])
    def test_literal_leak(self):
        c=sample();c["description"]="Contact user@example.invalid"
        with self.assertRaises(Blocked): validate(c,2)
    def test_no_fixed_coordinates(self):
        c=sample();c["steps"][0]["target"]["x"]=20
        with self.assertRaises(Blocked): validate(c,2)
    def test_invalid_frame(self):
        c=sample();c["steps"][0]["frame"]=2
        with self.assertRaises(Blocked): validate(c,2)
    def test_dry_run(self):
        a=FakeAdapter()
        r=asyncio.run(run_candidate(validate(sample(),2),a,{"status":"Ready"},Gate("fixture")))
        self.assertEqual(r["status"],"dry_run");self.assertIsNone(a.value)
    def test_unapproved_execution(self):
        with self.assertRaises(Blocked):
            asyncio.run(run_candidate(validate(sample(),2),FakeAdapter(),{"status":"Ready"},Gate("fixture"),dry_run=False))
    def test_stop(self):
        a=FakeAdapter()
        with self.assertRaises(Blocked):
            asyncio.run(run_candidate(validate(sample(),2),a,{"status":"Ready"},Gate("fixture"),dry_run=False,authorized_fixture=True,stop=lambda:True))
        self.assertIsNone(a.value)
    def test_generic_slot(self):
        a=FakeAdapter()
        r=asyncio.run(run_candidate(validate(sample(),2),a,{"status":"Ready"},Gate("fixture"),dry_run=False,authorized_fixture=True))
        self.assertEqual(a.value,"Ready");self.assertTrue(a.applied);self.assertIsNone(r["independent_success"])
    def test_exact_arabic(self):
        a=FakeAdapter()
        asyncio.run(run_candidate(validate(sample(),2),a,{"status":"دراستي"},Gate("fixture"),dry_run=False,authorized_fixture=True))
        self.assertEqual(a.value,"دراستي")
    def test_duplicate(self):
        with self.assertRaises(Blocked): parse('{"objective":"a","objective":"b"}',2)

def benchmark():
    # One labeled span per authored string, no real private data. Not held-out.
    cases=[("fake@example.invalid",True),("password: FAKE-ONLY",True),("hf_FAKEONLY12345678",True),
           ("+966 555 000 000",True),("1234567890",True),("https://example.invalid",True),
           ("Review status",False),("Amount 500",False),("Projects",False),("دراستي",False),
           ("1234567",False),("Confidential fictional person name",True)]
    # The last example deliberately exposes semantic PII detector limitations.
    rows=[]; start=time.perf_counter()
    for value, expected in cases:
        result=redact(value); predicted=result!=value
        rows.append((expected,predicted))
    elapsed=time.perf_counter()-start
    tp=sum(a and b for a,b in rows);fp=sum(not a and b for a,b in rows)
    fn=sum(a and not b for a,b in rows);tn=sum(not a and not b for a,b in rows)
    return {"scope":"authored synthetic single-span text cases; no OCR, network or image leakage measurement",
            "n":len(rows),"tp":tp,"fp":fp,"fn":fn,"tn":tn,"precision":tp/(tp+fp),"recall":tp/(tp+fn),
            "raw_baseline_leakage":1.0,"gateway_text_leakage":fn/(tp+fn),"total_redaction_seconds":elapsed}

if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    evidence={"unit_tests":result.testsRun,"failed":len(result.failures)+len(result.errors),"privacy_text_smoke":benchmark(),
              "model_run":False,"browser_run":False,"autonomous_success":None}
    print(json.dumps(evidence,ensure_ascii=False,indent=2))
    Path("nb04_evidence.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
    raise SystemExit(not result.wasSuccessful())
