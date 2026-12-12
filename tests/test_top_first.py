import json
import unittest
from pathlib import Path

from pactloop import top_first
from pactloop.data import digest

CHOICES = Path(__file__).resolve().parents[1] / "results" / "optimal" / "choices.json"


class TopFirstTests(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads(CHOICES.read_text(encoding="utf-8"))
        self.left, self.right = top_first.WITNESSES[0]

    def set_cell(self, i, j, x):
        row = self.rows[i]
        self.rows[i] = row[:j] + x + row[j + 1 :]

    def test_three_disjoint_obstructions(self):
        report = top_first.verify(self.rows)
        self.assertEqual(report["choice_sha256"], digest(self.rows))
        self.assertEqual(report["turn_lower_bound"], 7)
        self.assertEqual(report["pairs_requiring_over_six_at_least"], 3)
        evidence = report["witnesses"]
        self.assertEqual([w["prefix"] for w in evidence], ["ba", "ca", "da"])
        for witness in evidence:
            self.assertEqual(witness["shared_third_offers_checked"], 32)
            self.assertEqual(witness["min_fourth_offers_needed"], 5)

    def test_rejects_walk_or_unauthorized_deal(self):
        for value, message in (("-", "exit"), ("b", "unauthorized")):
            self.set_cell(65, 25, value)
            with self.assertRaisesRegex(ValueError, message):
                top_first.verify(self.rows)

    def test_rejects_early_acceptance(self):
        for i in self.left:
            self.set_cell(i, 143, "b")
        with self.assertRaisesRegex(ValueError, "Turn two"):
            top_first.verify(self.rows)
        for j in self.right:
            self.set_cell(65, j, "a")
        with self.assertRaisesRegex(ValueError, "Turn three"):
            top_first.verify(self.rows)

    def test_rejects_insufficiently_distinct_vectors(self):
        for j in self.right:
            self.set_cell(74, j, self.rows[75][j])
        with self.assertRaisesRegex(ValueError, "fourth-offer"):
            top_first.verify(self.rows)

    def test_rejects_incomplete_table(self):
        with self.assertRaisesRegex(ValueError, "choice table"):
            top_first.verify(self.rows[:-1])
