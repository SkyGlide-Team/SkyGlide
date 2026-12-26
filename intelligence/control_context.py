"""Ephemeral semantic relationships supplied by a trusted local host.

No changes to the team's messages. A visual point can suggest a control
for re-observation, never supply missing identity or grant dispatch.
"""
from dataclasses import dataclass
from typing import Callable, Iterable, Literal
from .models import InternalModel
from pydantic import Field


class ControlRelation(InternalModel):
    observation_id: str
    window_id: str
    element_id: str
    control_id: str
    role: str
    container: str = Field(min_length=1, max_length=128)
    source: Literal["accessibility", "independent_read", "vision"]
    confidence: float = Field(ge=0, le=1)


@dataclass(frozen=True)
class ControlContext:
    """Trusted host config. Only sanitized symbolic container IDs are accepted.

    read returns all relations for a single current observation, including
    non-matches. Missing or conflicting evidence never resolves an ambiguity.
    """
    containers: dict[str, str]
    read: Callable[[dict], Iterable[ControlRelation]]

    def index(self, observation):
        relations = {}
        elements = {e["element_id"]: e for e in observation["elements"]}
        for item in self.read(observation):
            relation = ControlRelation.model_validate(item)
            element = elements.get(relation.element_id)
            if (not element or relation.observation_id != observation["observation_id"]
                    or relation.window_id != observation["window_id"]
                    or relation.control_id != element["control_id"] or relation.role != element["role"]
                    or relation.element_id in relations):
                raise ValueError("stale, conflicting or foreign control relation")
            relations[relation.element_id] = relation
        return relations

    def resolve(self, cid, enabled, relations, threshold):
        parent = self.containers[cid]
        matches, uncertain = [], False
        for element in enabled:
            link = relations.get(element["element_id"])
            if not link or link.source == "vision" or link.confidence < threshold:
                uncertain = True
            elif link.container == parent:
                matches.append(element)
        if uncertain or len(matches) != 1 or matches[0]["confidence"] < threshold:
            return None
        return matches[0]


def visual_hint(observation, *, point, control_id, container, confidence):
    """Map A's approved-window image_point to one box, excluding overlaps."""
    if point is None:
        return None
    x, y = point
    if type(x) is not int or type(y) is not int:
        raise ValueError("invalid image point")
    hits = []
    for e in observation["elements"]:
        left, top, right, bottom = e["bbox"]
        if left <= x < right and top <= y < bottom:
            hits.append(e)
    if len(hits) != 1 or hits[0]["control_id"] != control_id or not hits[0]["enabled"]:
        return None
    return ControlRelation(observation_id=observation["observation_id"], window_id=observation["window_id"],
        element_id=hits[0]["element_id"], control_id=control_id, role=hits[0]["role"],
        container=container, source="vision", confidence=confidence)
