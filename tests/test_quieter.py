import json
import unittest
from pathlib import Path

from examples import quieter, shorter
from pactloop.data import digest

RESULTS = Path(__file__).resolve().parents[1] / "results"


def read(path):
    return json.loads((RESULTS / path).read_text(encoding="utf-8"))


class QuieterTests(unittest.TestCase):
    def test_rebuilds_report_and_improves_both_observers(self):
        result = quieter.run(RESULTS / "optimal")
        self.assertEqual(result, read("quieter.json"))
        current = result["audit"]
        previous = read("shorter.json")["audit"]
        self.assertEqual(current["choice_sha256"], digest(read("optimal/choices.json")))
        self.assertEqual(current["choice_sha256"], previous["choice_sha256"])
        self.assertEqual(current["ordered_pairs"], 149**2)
        self.assertEqual(current["turns"]["max"], 7)
        self.assertLess(current["turns"]["mean"], previous["turns"]["mean"])
        for seat in ("opener", "responder"):
            self.assertLess(current[seat]["extra_bits"], previous[seat]["extra_bits"])
            pairing = result["mixed"][seat]
            self.assertEqual(pairing["ordered_pairs"], 149**2)
            self.assertEqual(
                pairing["unauthorized"] + pairing["invalid"] + pairing["timeout"], 0
            )
            self.assertGreater(pairing["avoidable_walk"], 0)
        self.assertLess(
            result["extra_bits_sum"],
            previous["opener"]["extra_bits"] + previous["responder"]["extra_bits"],
        )

    def test_score_accounts_for_both_deals_and_walks(self):
        rows = read("optimal/choices.json")
        score = quieter._scorer(rows, shorter._encoder(rows))
        # Each row gets a, a, walk. The two leaves have areas four and two.
        left, right = (25, 76), (36, 83, 5)
        for i in left:
            self.assertEqual("".join(rows[i][j] for j in right), "aa-")
        self.assertEqual(score(left, right, "b"), 4**4 * 2**2)
        self.assertEqual(score(left, right[:2], "a"), 4**4)
        self.assertEqual(score((), right, "b"), 1)

    def test_cannot_improve_by_using_a_forbidden_signal(self):
        # Profile zero only permits d. Its other placements would score higher.
        groups = {x: () for x in "abcd"}
        plans = {x: (1, {}) for x in groups}

        def evaluate(ids, x):
            return (1 if x == "d" else 100), {}

        self.assertTrue(quieter._insert(0, groups, plans, evaluate))
        self.assertEqual(groups["d"], (0,))

    def test_matrix_check_rejects_an_incorrect_result_or_opening(self):
        with self.assertRaisesRegex(ValueError, "Wrong outcome"):
            quieter._check_matrix(["d"], [["d-"]])
        with self.assertRaisesRegex(ValueError, "Opening below top"):
            quieter._check_matrix(["d"], [["ad+"]])
