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
    path,=src.glob("SkyGlide*"+tag+"*.zip")
    pins=json.loads(Path(__file__).with_name("pins.json").read_bytes())
    assert sha256(path.read_bytes()).hexdigest()==pins["research"][path.name]
    with ZipFile(path) as z:
        assert len(z.namelist())==len(set(z.namelist()))
        return {n:z.read(n) for n in z.namelist()}


def main(previous, alignment, rename, receipt):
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
    assert sha256(receipt.read_bytes()).hexdigest()=="7d31e909f1525f8d616f964b6dc30f9a37e73c1a4df5614f3572ed82aa8effd4"
    d=json.loads(receipt.read_bytes())
    assert d["b_archive_commit"]=="947ec3e7289e24f6fb4f9f36c20bc24203154498"
    assert d["c_reference_commit"]=="e4023a65037933a278da777f41bf75c66db6f5be"
    assert d["b_manifest_artifact_commit"]==freeze["artifact_commit"]
    assert d["freeze_manifest_sha256"]==sha256(raw).hexdigest()
    for key in ("model_id","model_revision","predictor","retrieval","generation","python_version","runtime_versions"):
        assert d[key]==freeze[key], key
    assert d["prediction_columns"]==freeze["output_columns"]
    assert d["prediction_decisions"]==lock["decision_values_proposed"]
    assert d["approval_status"]==freeze["status"] and d["release_authorized"] is False
    assert d["manifest_files_verified"]==len(freeze["files"])==11
    assert d["common_c_lock_files_verified"]==len(lock["files"])==9
    assert d["exclusion_unique_count"]==179 and d["exact_normalized_overlap"]==0
    for file in lock["files"]:
        assert freeze["files"][file]==lock["files"][file]
    old,fix=archive("NB16"),archive("NB19")
    media=archive("Five")
    records=json.loads(media["recording_index.json"])["records"]
    docs=Path(os.environ["SKYGLIDE_A_ROOT"])/"docs"
    files=json.loads((docs/"explorer_capabilities.json").read_bytes())["skills"]
    chrome=json.loads((docs/"chrome_bookmarks_capabilities.json").read_bytes())
    fixture=Path(os.environ["SKYGLIDE_C_ROOT"])/"tests/track_c/fixtures/pre_save_correction.json"
    wire,=[x for x in json.loads(fixture.read_bytes()) if x["message_type"]=="Skill"]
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
        record,=[x for x in records if x["demonstration_id"]==candidate["demonstration_id"]]
        frame_data=media[record["frame_manifest"]]
        assert sha256(frame_data).hexdigest()==record["frame_manifest_sha256"]==candidate["source_frame_manifest_sha256"]
        assert record["video_sha256"]==candidate["source_video_sha256"]
        timeline=json.loads(frame_data)
        for rows in [candidate["verification_frame_evidence"],*(step["frame_evidence"] for step in candidate["steps"])]:
            for row in rows:
                i=row["frame_index"]
                assert row["demonstration_id"]==candidate["demonstration_id"]
                assert 0<=i<len(timeline["frames"]) and timeline["frames"][i]["frame_index"]==i
                assert row["captured_elapsed_ms"]==timeline["frames"][i]["captured_elapsed_ms"]
                assert row["video_timestamp_sec"]==i/timeline["fps"]
        ops=[s["operation"] for s in candidate["steps"]]
        # Check alignment without fabricating missing pixel hashes, authorizing
        # draft meanings, or treating a verification as an additional click.
        if skill==wire["skill_id"]:
            assert ops==[s["op"] for s in wire["steps"]]
            assert [s["control_id"] for s in wire["steps"]]==[a["target"] for a in chrome["actions"]]
            assert [s["action_type"] for s in wire["steps"]]==[a["operation"] for a in chrome["actions"]]
        elif skill in files:
            spec=files[skill]
            assert set(names)=={spec["local_slot"]}
            expected=[a["op"] for a in spec["operations"]]
            search=skill=="files.find_file"
            assert ops==expected+(["verify_read_only"] if search else [])
            approvals=[a["op"] for a in spec["operations"] if a["requires_approval"] or a.get("wire_requires_approval")]
            if search:
                assert approvals==["submit_search"] and spec["operations"][-1]["optional"]
            else:
                assert approvals==expected[1:] and spec["operations"][1]["first_filesystem_mutation"]
        else:
            assert skill in {"bookmarks.add_bookmark","bookmarks.search"}
        print(skill,"NB19 evidence and mapping checked, no release")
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
