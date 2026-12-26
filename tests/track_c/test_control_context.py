import unittest
from intelligence.control_context import ControlContext, ControlRelation, visual_hint
from intelligence.wire_v03 import control_key
from test_wire_integration import Harness


def link(msg, item, parent, source="accessibility", confidence=.98):
    return ControlRelation(observation_id=msg["observation_id"], window_id=msg["window_id"],
        control_id=item["control_id"], element_id=item["element_id"], role=item["role"],
        source=source, container=parent, confidence=confidence)


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.h = Harness(start="dialog")
        self.addCleanup(self.h.close)
        self.h.env.name = "slot_001"
        self.h.env.duplicate.add("save")
        self.h.session._control_context = ControlContext({"save":"folder_editor"}, lambda msg: self.read(msg))
        self.parents = ("other_editor", "folder_editor")
        self.source, self.confidence = "accessibility", .97

    def read(self, msg):
        buttons = [e for e in msg["elements"] if e["control_id"] == "save"]
        return [link(msg, b, p, self.source, self.confidence) for b,p in zip(buttons,self.parents)]

    def test_semantic_parent_and_attested_reference(self):
        msg = self.h.capture()
        eid = msg["elements"][-1]["element_id"]
        ref = {"observation_id": msg["observation_id"], "element_id": eid}
        self.h.session._reference_authority = lambda event, frame: frame == msg
        wrong = dict(ref, element_id=msg["elements"][-2]["element_id"])
        self.assertEqual(self.h.intent(references=wrong).status, "invalid")
        self.assertEqual(self.h.intent(references=ref).status, "accepted_fixture")
        new = self.h.capture()
        proposal = self.h.session.propose()
        self.assertEqual(proposal["target_element_id"], new["elements"][-1]["element_id"])
        self.assertNotEqual(eid, proposal["target_element_id"])
        fact = self.h.session._world.facts[control_key("save")]
        self.assertEqual((fact.container, fact.modality, fact.confidence), ("folder_editor","accessibility",.97))

    def test_unknown_sibling_confidence_and_duplicate_parents_block(self):
        self.h.intent()
        for parents, confidence in ((("folder_editor",), .99), (("folder_editor","folder_editor"),.99),
                                    (self.parents, .45)):
            self.parents, self.confidence = parents, confidence
            self.h.capture()
            self.assertIsNone(self.h.session.propose())
            self.assertNotIn(control_key("save"), self.h.session._world.known_values())

    def test_visual_only_then_independent_recovery(self):
        self.h.env.duplicate.clear()
        self.h.intent()
        self.read = lambda m: [visual_hint(m, point=(21,21), control_id="save",
                                        container="folder_editor", confidence=1.)]
        old = self.h.capture()
        self.assertIsNone(self.h.session.propose())
        self.assertEqual(self.h.session._world.facts[control_key("save")].modality, "vision")
        self.read = lambda m: [link(old, old["elements"][-1], "folder_editor")]
        with self.assertRaises(ValueError):
            self.h.capture()
        self.read = lambda m: [link(m, m["elements"][-1], "folder_editor", "independent_read")]
        self.h.capture()
        self.assertEqual(self.h.session.propose()["op"], "save")

    def test_overlapping_boxes_abstain(self):
        msg = self.h.env.observe()
        msg["elements"][1]["bbox"] = msg["elements"][2]["bbox"]
        self.assertIsNone(visual_hint(msg, point=(31,21), control_id="save",
                                      container="folder_editor", confidence=1.))
