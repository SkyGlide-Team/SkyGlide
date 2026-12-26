"""Adapt a sanitized Observation to internal state, without retaining raw media."""
from collections.abc import Iterable, Mapping
from typing import Any
from .models import EvidenceFact, WorldState


def build_world_state(observation: Mapping[str, Any], *, scope_id: str,
                      grounded_facts: Iterable[EvidenceFact]) -> WorldState:
    """Only accept A's sanitized observation. Facts must cite this observation.

    This validates evidence references, NOT the semantic truth of an assertion.
    The caller must derive observed facts from reliable, sanitized UI evidence;
    model guesses must be tagged inferred until independently verified.
    """
    if observation.get("sanitized") is not True:
        raise ValueError("unsanitized observation rejected")
    obs_id = observation["observation_id"]
    ids = [e["element_id"] for e in observation.get("elements", [])]
    if any(type(e) is not str or not e for e in ids) or len(set(ids)) != len(ids):
        raise ValueError("invalid or ambiguous element identity")
    elements = set(ids)
    result = {}
    for f in grounded_facts:
        if f.observation_id != obs_id or not set(f.element_ids) <= elements:
            raise ValueError("fact references an unknown or stale observation/element")
        if f.key in result:
            raise ValueError(f"duplicate fact: {f.key}")
        result[f.key] = f
    return WorldState(application=observation["application"], scope_id=scope_id,
                      window_id=observation["window_id"], observation_id=obs_id,
                      timestamp_ms=observation["timestamp_ms"], facts=result)
