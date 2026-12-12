import json
import unittest
from pathlib import Path

from pactloop import certificate, contrast, incentives
from pactloop.ordinal import profiles

ROOT = Path(__file__).resolve().parents[1] / "results"
PROOF = ROOT / "optimal"


class OptimalOmissions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.domain = certificate.Domain()
        cls.rows = json.loads((PROOF / "choices.json").read_text(encoding="utf-8"))
        cls.conflicts = json.loads((PROOF / "conflicts.json").read_text(encoding="utf-8"))

    def test_unrestricted_lower_and_symmetric_upper_meet(self):
        proof = certificate.check(PROOF)
        self.assertEqual(proof["feasible"], 21959)
        self.assertEqual(proof["locally_forced"], 3276)
        self.assertEqual(proof["disjoint_conflicts"], 492)
        self.assertEqual(proof["lower_bound"], 3768)
        self.assertEqual(proof["upper_bound"], 3768)
        self.assertEqual(proof["single_omissions"], 146616)
        self.assertEqual(proof["profitable_omissions"], 3768)
        self.assertEqual(proof["both_seats"], 0)
        self.assertEqual(proof["by_seat"], [1884, 1884])
        self.assertTrue(proof["seat_symmetric"])

    def test_reference_controller_scores_in_the_same_domain(self):
        d = self.domain
        types = profiles()
        recall = [
            "".join(incentives._play((a, b))["choice"] or "-" for b in types) for a in types
        ]
        result = d.upper(recall)
        record = incentives.verify(contrast._read(ROOT / "incentives.json"))
        self.assertEqual(result["upper_bound"], record["joint"]["either_can_gain"]["hits"])
        self.assertEqual(result["by_seat"], [2796, 1236])
        self.assertEqual(result["profitable_omissions"], 4032)
        self.assertEqual(
            result["upper_bound"] - d.lower(self.conflicts)["lower_bound"], 264
        )

    def test_conflict_in_the_explanation(self):
        d = self.domain
        self.assertIn([2040, 9339, 2038], self.conflicts)
        self.assertEqual(d.front[2040], {1, 2, 3})
        self.assertEqual(d.safe[2040], {2, 3})
        self.assertEqual(d.safe[9339], {1})
        self.assertEqual(d._requirements(2040, 2038), {3})
        self.assertEqual(d._requirements(9339, 2038), {1})
        self.assertFalse(d.safe[2038])

    def test_lower_bound_rejects_reuse_false_conflicts_and_bad_indices(self):
        for rows in (
            [[2040, 9339, 2038], [9339, 2040, 2038]],
            [[2040, 2040, 2038]],
            [[2040, 2038, 2038]],
            [[2040, 2043, 2038]],
            [[2040, 9339, 0]],
            [[2040, 9339, 22201]],
            [[2040, 9339, -1]],
            [[2040, True, 2038]],
            [[2040, 9339]],
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.domain.lower(rows)

    def test_upper_bound_requires_valid_complete_efficient_decisions(self):
        d = self.domain
        dominated = next(
            (i, x)
            for i, (a, b) in enumerate(d.pairs)
            for x in range(4)
            if a[x] and b[x] and x not in d.front[i]
        )
        for i, x in ((0, 4), (0, 0), dominated):
            r, col = divmod(i, d.n)
            rows = self.rows.copy()
            rows[r] = rows[r][:col] + certificate.ALPHABET[x] + rows[r][col + 1 :]
            with self.assertRaises(ValueError):
                d.upper(rows)
        for rows in (self.rows[:-1], ["x" * 149] * 149, [True] * 149):
            with self.assertRaises(ValueError):
                d.upper(rows)
        with self.assertRaisesRegex(ValueError, "Bounds do not meet"):
            d.verify(self.rows, self.conflicts[:-1])
