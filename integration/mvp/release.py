"""Build a private Mac application from reviewed Git objects. No blind inputs."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "track_c_review"))
import make_release
from make_windows_kit import git, REVIEW

CORE = "1afb4c61ff1457ef0a6836e32dde2f657e7394f3"
INDEX = "304dc819d7fc8c294caf1c7b5a58bb7a104aff8f"
FREEZE = "ab0826b387abd05154e7180f54ae2eb37c9337b4"


def check(value):
    if not value:
        raise ValueError("Incompatible release input")


def digest(raw):
    return sha256(raw).hexdigest()


def review():
    pins = json.loads(git("show", CORE + ":" + REVIEW + "pins.json"))
    b = pins["refs"]["skyglide/track-b-research-v06"]
    a = pins["refs"]["review/3"]

    def archive(name, rev=b):
        raw = git("show", rev + ":research/" + name)
        expected = pins["research"][name] if rev == b else "2931857b8b84332722453069e95c774982f0ca0242b173968f119af03baa8a8b"
        check(digest(raw) == expected)
        z = ZipFile(BytesIO(raw))
        if "SHA256SUMS.txt" in z.namelist():
            sums = {f: h for h, f in (line.split() for line in z.read("SHA256SUMS.txt").decode().splitlines())}
            check(set(sums) == set(z.namelist()) - {"SHA256SUMS.txt"})
            check(all(digest(z.read(f)) == h for f, h in sums.items()))
        return z

    def read(z, name):
        return json.loads(z.read(name + ".json"))

    receipt = json.loads(git("show", FREEZE + ":research/nb18_final_freeze_receipt.json"))
    check(receipt["team_confirmation_reference"] == "sha256:" + digest(
        git("show", FREEZE + ":research/nb18_joint_freeze_confirmation.json")))
    frozen = read(archive("SkyGlide_NB18_Freeze_Evidence.zip"), "nb18_freeze_manifest")
    locks = json.loads(git("show", CORE + ":" + REVIEW + "decision_lock.json"))["files"]
    check(receipt["status"] == "approved_final_freeze" and frozen["files"] == receipt["files"]
          and len(frozen["files"]) == 11 and len(locks) == 9 and locks.items() <= frozen["files"].items())
    source = archive("SkyGlide_TrackB_FINAL_ACCEPTANCE_Source_Index.zip", INDEX)
    index = read(source, "source_evidence_index")
    legacy = {x["skill_id"]: x for x in index["legacy_recordings"]}
    nb19 = archive("SkyGlide_NB19_Candidate_Correction_Draft.zip")
    check(len(nb19.namelist()) == 14)
    addenda = archive("SkyGlide_TrackB_Closeout_Evidence_Addenda.zip")
    chrome = json.loads(git("show", a + ":docs/chrome_bookmarks_capabilities.json"))
    explorer = json.loads(git("show", a + ":docs/explorer_capabilities.json"))["skills"]
    mapping = {"open_organize": "organize", "choose_add_folder": "add_folder",
               "fill_name": "name_input", "save": "save"}
    check(set(mapping.values()) == {r["target"] for r in chrome["actions"]})
    pending = {}
    for row in read(source, "candidate_acceptance_matrix")["candidates"]:
        skill = row["skill_id"]
        item = read(nb19, "candidates/" + skill)
        orig = legacy[skill]
        check(not row["execution_allowed"] and not item["execution_allowed"] and not row["reviewed_meaning_approved"])
        check(item["source_video_sha256"] == orig["video_sha256"] and item["demonstration_id"] == orig["demonstration_id"])
        check(digest(nb19.read("candidates/" + skill + ".json")) == row["candidate_sha256"])
        check(digest(nb19.read("semantic_reviews/" + skill + ".json")) == row["semantic_review_draft_sha256"])
        ops = [s["operation"] for s in item["steps"]]
        targets = {}
        if skill == "bookmarks.create_folder":
            check(ops == list(mapping))
            targets = mapping
        elif skill in explorer:
            targets = {s["op"]: s["target"] for s in explorer[skill]["operations"]}
            check([op for op in ops if op != "verify_read_only"] == list(targets))
        pending[skill] = dict(version=item["version"], candidate=row["candidate_sha256"],
            parameters=list(item["canonical_parameters"]), missing=row["remaining"], executable=False,
            steps=[dict(op=s["operation"], target=targets.get(s["operation"]), observed=s["action_observed"],
                        frames=[f["frame_index"] for f in s["frame_evidence"]]) for s in item["steps"]])
    check(len(pending) == 5)
    evidence = {}
    for label, prefix in (("NB20","nb20_"), ("NB21","")):
        entry = index["separate_human_experiments"][label]
        z = archive(entry["archive"])
        check(entry["archive_sha256"] == pins["research"][entry["archive"]] and not entry["included_in_nb18"])
        frame = prefix + "frame_manifest"
        check(digest(z.read(frame + ".json")) == entry["manifest_sha256"] and read(z, frame) == entry["manifest"])
        artifacts = read(z, prefix + "export_manifest")["artifacts"]
        check(all(digest(z.read(f)) == h for f,h in artifacts.items()))
        item = read(z, prefix + "reviewed_candidate")
        ids = {f["frame_index"] for f in entry["manifest"]["selected_frames"]}
        check(all(int(i) in ids for s in item["steps"] for i in s["evidence_frames"]))
        if label == "NB20":
            check(read(addenda, "nb20_independent_evidence_addendum")["original_B_candidate_sha256"]
                  == artifacts["nb20_reviewed_candidate.json"])
        else:
            check(entry["transfer_report"]["status"] == "computer_use_assisted_transfer_passed")
        evidence[label] = dict(video=entry["manifest"]["video_sha256"], frames=len(ids),
            manifest=entry["manifest_sha256"], skill=item["skill_id"], session=entry["session_id"])
    return dict(pending=pending, human=evidence, verified=dict(nb19_files=13, freeze_refs=11, c_locks=9))


def build(source, output):
    evidence = review()
    head = git("rev-parse", "HEAD").decode().strip()
    with TemporaryDirectory() as temp:
        path = Path(temp) / "base.zip"
        make_release.build(source, path)
        with ZipFile(path) as z:
            files = {k:z.read(k) for k in z.namelist() if k not in ("README.md","launch.py")}
    receipt = json.loads(files.pop("manifest.json"))
    for name in list(files):
        if name == "c/" + REVIEW + "mac_acceptance.py":
            receipt["commits"]["mac_window"] = head
        elif name.startswith("c/"):
            check(files[name] == git("show", CORE + ":" + name[2:]))
        # Only the reviewed rename extension overrides the base A namespace.
        if name.startswith("rename/") and not (name.startswith("rename/integration/") or
                                               name == "rename/skyglide/bookmarks_rename.py"):
            del files[name]
    receipt["commits"].update(c=CORE, app=head, b_index=INDEX, b_freeze=FREEZE)
    files["app/review.json"] = json.dumps(evidence, indent=2, sort_keys=True).encode()
    for name in ("start.py","SkyGlide.command","README.md","server.py","skills.py","desktop.py",
                 "index.html","app.js","style.css"):
        target = name if name in ("start.py","SkyGlide.command","README.md") else "app/" + name
        files[target] = git("show", head + ":integration/mvp/" + name)
    receipt["files"] = {k:digest(v) for k,v in files.items()}
    files["manifest.json"] = json.dumps(receipt, sort_keys=True, indent=2).encode()
    with ZipFile(output,"x") as z:
        for name, data in sorted(files.items()):
            info = ZipInfo(name)
            info.external_attr = (0o100755 if name.endswith(".command") else 0o100600) << 16
            z.writestr(info, data, compress_type=ZIP_DEFLATED)
    print(digest(output.read_bytes()), output)


if __name__ == "__main__":
    build(*map(Path,sys.argv[1:]))
