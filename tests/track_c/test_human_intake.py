"""Synthetic software identities only, never evidence of a real human."""
from dataclasses import replace
from hashlib import sha256
import unittest

from intelligence.human_intake import Recording, compile_human_demo
from test_array_skill import example


class HumanIntake(unittest.TestCase):
    def test_distinct_source_and_revocable_media_authority(self):
        payload,cap,review = example()
        data = b"test pixels"
        r = Recording("human","session","demo","window",cap.scope_id,"a"*64,
                      ((12,100,sha256(data).hexdigest()),))
        def run(record=r, grant=lambda *_:True, read=lambda _:data):
            return compile_human_demo(payload,meaning=review,capabilities=cap,
                recording=record,read_frame=read,attest=grant)
        self.assertEqual(run().operators[0].status,"candidate")
        with self.assertRaises(ValueError):
            run(replace(r,demonstrator="computer_use_agent"))
        with self.assertRaises(PermissionError):
            run(grant=lambda *_:False,read=lambda _:self.fail("unauthorized frame access"))
        with self.assertRaises(ValueError):
            run(read=lambda _:b"tampered")
        decisions = iter([True,False])
        with self.assertRaises(PermissionError):
            run(grant=lambda *_:next(decisions))
