"""Read-only front end for the B research-04.1 compiler.

A pinned package can be inspected even when uncertainty prevents compilation.
A review has no operators, review authority, storage path or execution API.
"""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from .dynamic_skill_adapter import CapabilityProfile, _phrase, canonical_digest, inspect_research_source


@dataclass(frozen=True)
class CandidateReview:
    skill_id: str
    payload_digest: str
    evidence_digest: str
    parameters: tuple[tuple[str, str], ...]
    frame_hashes: tuple[str, ...]
    original_steps: tuple[int, ...]
    verification_frames: tuple[int, ...]
    visual_preconditions: tuple[tuple[str, str, str], ...]
    visual_verification: tuple[tuple[str, str, str], ...]
    expected_effects: tuple[str, ...]
    preconditions: tuple[str, ...]
    verification: tuple[str, ...]
    uncertainties: tuple[str, ...]
    # Untrusted demonstration descriptions, never runtime targets or facts.
    demonstrated: tuple[tuple[str, str, str, str | None, str | None], ...]
    unmapped_steps: tuple[int, ...]
    missing_goal_verifiers: tuple[str, ...]
    required_operations: tuple[str, ...]
    goal_predicates: tuple[str, ...]

    @property
    def execution_allowed(self):
        return False


def _verify_recording(skill_id, recording, evidence_dir):
    records = json.loads((evidence_dir / "recording_index.json").read_bytes())["records"]
    matches = [r for r in records if r["skill"] == skill_id and
               r["demonstration_id"] == recording["demonstration_id"]]
    if len(matches) != 1 or recording["skill_id"] != skill_id:
        raise ValueError("unmatched recording")
    record = matches[0]
    if any(record[k] != recording[k] for k in (
            "demonstrator", "session_id", "session_id_state", "video_sha256", "frame_manifest_sha256")):
        raise ValueError("recording identity mismatch")
    if record["demonstrator"] != "computer_use_agent":
        raise ValueError("unexpected demonstration source")
    raw = (evidence_dir / record["frame_manifest"]).read_bytes()
    # A's Windows index hashes CRLF. Git stores LF. No other changes allowed.
    if record["frame_manifest_sha256"] not in {
            sha256(raw).hexdigest(), sha256(raw.replace(b"\n", b"\r\n")).hexdigest()}:
        raise ValueError("manifest digest mismatch")
    manifest = json.loads(raw)
    frames = manifest["frames"]
    if (manifest["scope"] != "approved_window" or len(frames) != record["frame_count"]
            or len(frames) != recording["original_frame_count"]):
        raise ValueError("recording scope or length mismatch")
    previous = -1
    for linked in recording["linked_frames"]:
        i = linked["frame_index"]
        if (type(i) is not int or not previous < i < len(frames)
                or frames[i]["frame_index"] != i
                or frames[i]["captured_elapsed_ms"] != linked["captured_elapsed_ms"]
                or linked["video_timestamp_sec"] != i / manifest["fps"]):
            raise ValueError("invalid frame link")
        previous = i


def inspect_candidate(payload, evidence, *, skill_id, pin, evidence_dir, contract, profile):
    """Cross-check exact candidate/sidecar, A metadata and D plan, without promotion."""
    recording = evidence["recording_evidence"]
    links = recording["linked_frames"]
    hashes = tuple(link["frame_sha256"] for link in links)
    digest, data = inspect_research_source(payload, frame_hashes=hashes)
    sidecar = canonical_digest(evidence)
    if (digest, sidecar) != (pin["payload_digest"], pin["evidence_digest"]):
        raise ValueError("candidate or evidence digest mismatch")
    if (evidence["skill_id"] != skill_id or evidence["version"] != 1
            or evidence["review_status"] != "pending_team_approval"
            or evidence["execution_allowed"] is not False or evidence["human_demonstration"] is not False
            or evidence["wire_contract_validated"] is not False):
        raise ValueError("unexpected candidate status")
    _verify_recording(skill_id, recording, evidence_dir)
    registry = contract["x-intent-registry"][skill_id]
    plan = contract["x-operation-plans"][skill_id]
    if (data["parameters"] != dict.fromkeys(registry["parameters"], "string")
            or {s["parameter"] for s in data["steps"] if s["parameter"]} != set(data["parameters"])):
        raise ValueError("noncanonical skill parameters")
    unmapped = []
    if registry["application"] == "files":
        if (profile.skill_id != skill_id or evidence["target_scope"] != profile.scope_id
                or tuple(data["parameters"]) != (profile.parameter,)
                or [s.op for s in profile.steps] != [s["op"] for s in plan["steps"]]):
            raise ValueError("wrong file profile")
        # A exposes stable control IDs, no reviewed alias map for B UI labels.
        # Never infer an operation by position, role or translated button text.
        unmapped = list(range(len(data["steps"])))
        missing = list(plan["expected_effects"])  # no wire attestation yet
    else:
        if not isinstance(profile, CapabilityProfile) or profile.application != registry["application"]:
            raise ValueError("wrong browser profile")
        for index, step in enumerate(data["steps"]):
            try:
                profile.map_action(step)
            except ValueError:
                unmapped.append(index)
        verifiers = {f.fact for f in profile.facts if f.goal_verifier}
        missing = [p for p in plan["expected_effects"] if p not in verifiers]
    indices = [link["frame_index"] for link in links]
    original = [indices[step["frame"]] for step in data["steps"]]
    verification = evidence["verification_frame_ids"]
    if (original != evidence["original_step_frame_ids"] or not verification
            or verification != sorted(set(verification)) or verification[0] < original[-1]
            or not set(verification) <= set(indices)):
        raise ValueError("invalid step or verification evidence")
    conditions = evidence.get("runtime_conditions", {})
    pre = conditions.get("preconditions", evidence.get("additional_preconditions", []))
    checks = conditions.get("verification", evidence.get("verification_conditions"))
    if type(pre) is not list or type(checks) is not list or not checks or not all(_phrase(item) for item in [*pre, *checks]):
        raise ValueError("missing runtime verification")
    def visual_conditions(key):
        return tuple((p["target"]["role"], p["target"]["name"], p["state"]) for p in data[key])

    return CandidateReview(
        skill_id, digest, sidecar, tuple(sorted(data["parameters"].items())),
        hashes, tuple(original), tuple(verification),
        visual_conditions("preconditions"), visual_conditions("verification"), tuple(data["expected_effects"]),
        tuple(pre), tuple(checks), tuple(data["uncertainties"]),
        tuple((s["action"], s["target"]["role"], s["target"]["name"], s["parameter"], s["key"])
              for s in data["steps"]),
        tuple(unmapped), tuple(missing),
        tuple(s["op"] for s in plan["steps"]), tuple(plan["expected_effects"]))


def inspect_package(path: Path, *, package_pin, evidence_dir, contract, profiles):
    """Read the pinned archive once. Never extract or execute a member."""
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != package_pin["sha256"]:
        raise ValueError("unexpected B archive")
    reviews = []
    with ZipFile(BytesIO(raw)) as archive:
        if len(set(archive.namelist())) != len(archive.namelist()):
            raise ValueError("duplicate package member")
        for skill_id, pin in package_pin["candidates"].items():
            member = pin["member"]
            payload = json.loads(archive.read(member))
            evidence = json.loads(archive.read(member.replace(".candidate.", ".evidence.")))
            hashes = evidence["raw_prediction_sha256"]
            if not hashes or any(sha256(archive.read(k)).hexdigest() != v for k, v in hashes.items()):
                raise ValueError("raw prediction mismatch")
            reviews.append(inspect_candidate(payload, evidence, skill_id=skill_id, pin=pin,
                                             evidence_dir=evidence_dir, contract=contract,
                                             profile=profiles[skill_id]))
    return tuple(reviews)
