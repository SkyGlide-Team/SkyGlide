"""Verify public evidence only, including the exact policy D copied from C."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys
from zipfile import ZipFile
from supervised_v04 import verify_a
from score_v3 import verify_pinned_policy


def archive(tag):
    src=Path(os.environ["SKYGLIDE_RESEARCH"])
    path,=src.glob("SkyGlide_*"+tag+"*.zip")
    pins=json.loads(Path(__file__).with_name("pins.json").read_bytes())
    assert sha256(path.read_bytes()).hexdigest()==pins["research"][path.name]
    with ZipFile(path) as z:
        assert len(z.namelist())==len(set(z.namelist()))
        return {n:z.read(n) for n in z.namelist()}


def main(previous, alignment, rename):
    assert __debug__, "run without optimization"
    try:
        verify_a(previous)
    except ValueError as error:
        assert "unexpected_A_source:skyglide/explorer.py" in str(error)
    else:
        raise RuntimeError("recheck the supervised compatibility pin")
    verify_a(Path(os.environ["SKYGLIDE_A_ROOT"]))
    lock=json.loads(Path(__file__).with_name("decision_lock.json").read_bytes())
    manifest=json.loads((alignment/"manifest_v3.json").read_bytes())
    verify_pinned_policy(Path(os.environ["SKYGLIDE_C_ROOT"]),manifest)
    closeout=archive("Closeout")
    readiness=json.loads(closeout["freeze_readiness.json"])
    raw=archive("NB18_Freeze")["nb18_freeze_manifest.json"]
    assert sha256(raw).hexdigest()==readiness["nb18_manifest_sha256"]
    freeze=json.loads(raw)
    assert freeze["status"]=="pending_joint_freeze_approval" and not freeze["independent_data_seen"]
    for key in ("generation","predictor","model_id","model_revision"):
        assert freeze[key]==lock[key]
    assert freeze["output_columns"]==lock["output_columns_proposed"]
    assert freeze["files"]["known_development_hashes.json"]==manifest["b_exclusion_sha256"]
    pkg=archive("NB18_Pre")
    for file,digest in freeze["files"].items():
        assert sha256(pkg[file]).hexdigest()==digest
    for file in ("prompt_v4.txt","catalog.json","recognition_v4.py"):
        assert freeze["files"][file]==lock["files"][file]
    old,fix=archive("NB16"),archive("NB19")
    for skill,names in manifest["catalog"].items():
        file="candidates/"+skill+".json"
        candidate=json.loads(fix[file])
        review=fix["semantic_reviews/"+skill+".json"]
        side=json.loads(closeout["nb19_evidence_updates/"+skill+".json"])
        assert sha256(old[file]).hexdigest()==candidate["parent_candidate_sha256"]
        assert sha256(fix[file]).hexdigest()==json.loads(review)["candidate_sha256"]==side["candidate_sha256"]
        assert sha256(review).hexdigest()==side["review_draft_sha256"]
        assert candidate["skill_id"]==skill==side["skill_id"]==json.loads(review)["skill_id"]
        assert set(names)==set(candidate["canonical_parameters"])
        assert candidate["execution_allowed"] is False and side["remaining_limits"]
        for entry in (side,json.loads(review)):
            for flag in ("execution_allowed","compiler_accepted","reviewed_meaning_approved"):
                assert entry[flag] is False
        print(skill,"v3 linked, still inert")
    human=archive("NB20")
    assert not json.loads(human["nb20_reviewed_candidate.json"])["ready_for_execution"]
    assert json.loads(human["nb20_final_transfer_report.json"])["execution_mode"]=="human_assisted"
    second=archive("NB21")
    assert not json.loads(second["reviewed_candidate.json"])["automatic_execution_allowed"]
    report=json.loads(second["transfer_execution_report.json"])
    assert not report["autonomous_execution"] and report["session_id"] is None
    native=json.loads((rename/"integration/nb20_rename/windows_acceptance_report.json").read_bytes())
    assert native["automated_test_approval"] and native["native"] and native["passed"]
    assert native["stale_approval"]=="rejected" and native["stop_before_save"]=="no_write"
    assert all(native["correction"][k] for k in ("same_identity","same_parent","same_ordered_children"))
    print("Public NB18–21 evidence checked. No gold access or authorization.")


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
