import json
import unittest
from math import inf
from pathlib import Path

from examples import check_shorter, shorter
from pactloop.data import digest

RESULTS = Path(__file__).resolve().parents[1] / "results"


def read(name):
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


class ShorterTests(unittest.TestCase):
    def test_three_pass_replay_matches_every_cell_and_reduces_disclosure(self):
        result = check_shorter.run(RESULTS / "optimal")
        self.assertEqual(result, read("shorter.json"))
        self.assertEqual(result["passes"], 3)
        report = result["audit"]
        self.assertEqual(report["choice_sha256"], digest(read("optimal/choices.json")))
        baseline = read("protocols.json")["protocols"]["seven"]
        self.assertEqual(report["choice_sha256"], baseline["choice_sha256"])
        self.assertEqual(report["turns"]["max"], 7)
        self.assertLess(report["turns"]["sum"], baseline["turns"]["sum"])
        self.assertLess(
            report["turns"]["histogram"]["7"], baseline["turns"]["histogram"]["7"]
        )
        for observer in ("opener", "responder"):
            self.assertLess(
                report[observer]["extra_bits"], baseline[observer]["extra_bits"]
            )

    def test_assignment_reserves_a_scarce_legal_offer(self):
        costs = ((0, 2, inf, inf), (1, inf, inf, inf))
        self.assertEqual(shorter._assignment(costs), (3, (1, 0)))
        self.assertEqual(shorter._assignment((costs[1], costs[1])), (inf, None))

    def test_walk_cells_do_not_need_a_seventh_action(self):
        # Type zero can only offer d. A responder may accept d or walk.
        cost, plan = shorter._encoder(["d-"])([0], [0, 1], "a")
        self.assertEqual(cost, 0)
        self.assertEqual(plan, {"d": [0]})

    def test_rejects_bad_search_budget(self):
        for value in (-1, 1.5, True):
            with self.assertRaisesRegex(ValueError, "pass count"):
                shorter.build([], passes=value)
