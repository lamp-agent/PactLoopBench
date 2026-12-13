import unittest
from itertools import product

from examples.binding_interactions import analyze, classify
from pactloop import consent


class Interactions(unittest.TestCase):
    def test_all_tables(self):
        for four in product((True, False, None), repeat=4):
            if None in four:
                expected = "invalid"
            elif four[0] == four[3] != four[1] == four[2]:
                expected = "inverted" if four[0] else "perfect"
            else:
                expected = "compatible"
            self.assertEqual(classify(four), expected)

    def test_joint_requires_same_title_and_layout(self):
        tape = {
            ("full", sid, role, order, t, f): bool(t ^ f)
            for sid, role, order, t, f in product(
                consent.IDS, consent.ROLES, range(2), range(2), range(2)
            )
        }
        tape["full", consent.IDS[0], "owner", 0, 0, 1] = None
        tape["full", consent.IDS[0], "recipient", 1, 0, 0] = True
        for t, f in product(range(2), repeat=2):
            tape["full", consent.IDS[1], "recipient", 0, t, f] = t == f
        got = analyze(tape)
        self.assertEqual(
            got["owner"], dict(perfect=63, inverted=0, compatible=0, invalid=1)
        )
        self.assertEqual(
            got["recipient"], dict(perfect=62, inverted=1, compatible=1, invalid=0)
        )
        self.assertEqual(got["simultaneous"], 61)
        self.assertEqual(got["both_layouts"], 30)
        self.assertEqual(list(got["layouts_per_pair"].values()), [0, 1] + [2] * 30)
