"""Host-attested human intake. No candidate approval, registration or playback."""
from dataclasses import dataclass
from hashlib import sha256

from .dynamic_skill_adapter import compile_research_candidate, canonical_digest


@dataclass(frozen=True, slots=True)
class Recording:
    demonstrator: str
    session_id: str
    demonstration_id: str
    window_id: str
    scope_id: str
    video_digest: str
    # Ordered sanitized samples, not necessarily contiguous original frames.
    samples: tuple[tuple[int, int, str], ...]


def compile_human_demo(payload, *, meaning, capabilities, recording, read_frame, attest):
    """Attest checks live consent, provenance and reviewed binding in trusted storage.

    The local host must match the original media digest and an independent
    human witness record. Never derive that authority from candidate fields.
    """
    if (type(recording) is not Recording or recording.demonstrator != "human"
            or recording.scope_id != capabilities.scope_id
            or not all(type(s) is str and s.strip() for s in (
                recording.session_id,recording.demonstration_id,recording.window_id))
            or len(recording.video_digest)!=64 or any(c not in "0123456789abcdef" for c in recording.video_digest)
            or type(recording.samples) is not tuple or not 1 <= len(recording.samples) <= 256):
        raise ValueError("missing human provenance")
    expected = []
    last_i = last_ms = -1
    for i,ms,digest in recording.samples:
        if (type(i) is not int or type(ms) is not int or i<=last_i or ms<=last_ms or type(digest) is not str):
            raise ValueError("invalid human sample")
        last_i,last_ms = i,ms
        expected.append(digest)
    template = compile_research_candidate(payload,frame_hashes=tuple(expected),
        meaning=meaning,capabilities=capabilities)
    binding = (recording,canonical_digest(payload),capabilities.digest(),template.digest())
    for i,_,digest in recording.samples:
        if attest(*binding) is not True:
            raise PermissionError("human evidence access denied")
        if sha256(read_frame(i)).hexdigest()!=digest:
            raise ValueError("frame differs from attested media")
    if attest(*binding) is not True:
        raise PermissionError("review revoked")
    return template
