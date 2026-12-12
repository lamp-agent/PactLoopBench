"""Replay the full, published finite games and their independent adjudication."""

import unittest
from pathlib import Path

from examples import check_ordinal
from pactloop import contrast, ordinal
from pactloop.data import digest

ROOT = Path(__file__).resolve().parents[1] / "results"


class RecordedGames(unittest.TestCase):
    def test_exhaustive_replay_and_crosscheck(self):
        table = ordinal.run()
        other = check_ordinal.run()
        self.assertEqual(digest(table), digest(contrast._read(ROOT / "ordinal.json")))
        self.assertEqual(digest(other), digest(contrast._read(ROOT / "ordinal-check.json")))
        both = table["matchups"]["recall_vs_recall"]
        replica = other["ordinal"]
        self.assertEqual(table["directed_pairs"], replica["directed_pairs"])
        self.assertEqual(both["deals"], replica["feasible"])
        self.assertEqual(both["efficient_deals"], replica["pareto_efficient_deals"])
        self.assertEqual(both["necessary_walks"], replica["necessary_walks"])
        self.assertEqual(other["raw"]["directed_pairs"], 1295**2)
        self.assertEqual(other["raw"]["pareto_efficient_deals"], 1664975)
        self.assertEqual(other["raw"]["deals_by_final_turn"][-1], 2000)
        self.assertTrue(other["equal_actions_on_all_reached_views"])
