import json
import unittest
from pathlib import Path

from pactloop import rounds
from pactloop.data import IDS, digest

ROOT = Path(__file__).resolve().parents[1] / "results"


class ActionBounds(unittest.TestCase):
    def test_prefix_capacity(self):
        self.assertEqual([rounds.capacity(k) for k in range(2, 7)], [1, 4, 17, 69, 277])
        for budget in (1, True, 2.5, -1):
            with self.assertRaises(ValueError):
                rounds.capacity(budget)

    def test_binary_reduction(self):
        self.assertEqual(rounds.minor(["aaa", "aaa"], "a")["rank_mod_2"], 1)
        self.assertEqual(rounds.minor(["aba", "baa", "aab"], "a")["rank_mod_2"], 2)
        self.assertEqual(rounds.minor(["---"], "a")["rank_mod_2"], 0)
        with self.assertRaises(ValueError):
            rounds.minor(["a"], "-")

    def test_each_minor_is_invertible_with_independent_row_operations(self):
        choices = json.loads((ROOT / "optimal/choices.json").read_text(encoding="utf-8"))
        report = json.loads((ROOT / "rounds.json").read_text(encoding="utf-8"))
        self.assertEqual(digest(rounds.bound(choices)), digest(report))
        self.assertEqual(report["minimum_actions_at_least"], 6)
        for label, expected in zip(IDS, (70, 76, 84, 81), strict=True):
            item = report["projections"][label]
            self.assertEqual(item["rank_mod_2"], expected)
            self.assertGreater(expected, rounds.capacity(5))
            matrix = [
                [choices[i][j] == label for j in item["columns"]] for i in item["rows"]
            ]
            self.assertEqual(len(matrix), expected)
            self.assertTrue(all(len(row) == expected for row in matrix))
            # Use column elimination on lists, independent of the bitset implementation.
            for k in range(expected):
                pivot = next(j for j in range(k, expected) if matrix[k][j])
                for row in matrix:
                    row[k], row[pivot] = row[pivot], row[k]
                for j in range(expected):
                    if j != k and matrix[k][j]:
                        for row in matrix:
                            row[j] ^= row[k]
            self.assertTrue(
                all(
                    value == (i == j)
                    for i, row in enumerate(matrix)
                    for j, value in enumerate(row)
                )
            )
