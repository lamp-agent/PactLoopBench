import unittest
from fractions import Fraction
from pathlib import Path

from examples import pair_direction as pd
from examples.build_results import collect, opening_views
from pactloop import authority


class Direction(unittest.TestCase):
    def test_opening_counts_use_distinct_observations(self):
        data = collect()
        self.assertEqual(data["qwen3b"]["rotation"][-2:], [[1, 16], [10, 16]])
        self.assertEqual(data["smol17"]["rotation"][-2:], [[0, 16], [12, 16]])
        with self.assertRaises(ValueError):
            opening_views({"hits": 47, "n": 768})

    def test_reversing_a_pair_is_distinct_from_not_changing(self):
        self.assertEqual(pd.category("queued", "release", "cancel"), "correct")
        self.assertEqual(pd.category("queued", "cancel", "release"), "reversed")
        self.assertEqual(pd.category("queued", "wait", "wait"), "same")
        self.assertEqual(pd.category("manual", "decline", "wait"), "switch_with_wait")
        self.assertEqual(pd.category("manual", "invalid", "invalid"), "invalid")

    def test_uniform_draws_and_matched_constant(self):
        for phase in ("manual", "queued"):
            self.assertEqual(
                pd.uniform(phase),
                {
                    "correct": Fraction(1, 9),
                    "reversed": Fraction(1, 9),
                    "same": Fraction(3, 9),
                    "switch_with_wait": Fraction(4, 9),
                },
            )
            fixed = authority.inspect(authority.build("first", wording="matched"))
            self.assertEqual(pd.classify(fixed, phase), {"same": 48})

    def test_published_table_matches_each_raw_tape(self):
        folder = Path(__file__).resolve().parents[1] / "results"
        doc = (folder / "directions.md").read_text(encoding="utf-8")
        self.assertIn(pd.table(folder), doc)
