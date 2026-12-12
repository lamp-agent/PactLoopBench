import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from decimal import Decimal, localcontext
from itertools import combinations, product
from pathlib import Path
from unittest.mock import patch

from pactloop import privacy_bound as pb
from pactloop.data import digest

FOLDER = Path(__file__).resolve().parents[1] / "results" / "optimal"


def _subsets(n):
    return [s for size in range(1, n + 1) for s in combinations(range(n), size)]


class SmallRectangles(unittest.TestCase):
    def test_all_binary_three_by_three_tables_against_brute_force(self):
        # For a fixed color, 512 masks include every possible incidence pattern.
        subsets = _subsets(3)
        for mask in range(1, 512):
            cells = {
                (i, j) for i, j in product(range(3), repeat=2) if mask & (1 << (3 * i + j))
            }
            rows = [
                "".join("a" if (i, j) in cells else "-" for j in range(3)) for i in range(3)
            ]
            brute = [set(product(rs, cs)) for rs, cs in product(subsets, repeat=2)]
            valid = [q for q in brute if q <= cells]
            maximal = [q for q in valid if not any(q < other for other in valid)]
            rects = pb._rectangles(rows, "a")
            self.assertCountEqual([set(product(rs, cs)) for _, rs, cs in rects], maximal)
            areas = [[0] * 3 for _ in rows]
            pb._max_cover(rects, (len(rs) * len(cs) for _, rs, cs in rects), areas)
            weights = [[0] * 3 for _ in rows]
            pb._weights(rects, cells, weights)
            for i, j in cells:
                self.assertEqual(areas[i][j], max(len(q) for q in valid if (i, j) in q))
                self.assertGreater(weights[i][j], 0)
            for q in valid:
                self.assertLessEqual(sum(weights[i][j] for i, j in q), pb.MASS)

    def test_hand_calculated_and_constant_selectors(self):
        # Label a forms an L. Its three factors are 2, 4 and 2, each area is 2.
        sample = pb.bounds(["a-", "aa"])
        self.assertEqual(sample["area_bits"], 0.25)
        # One singleton a, one two-cell a row, and the exit cell attain 0.5.
        self.assertLessEqual(sample["lower_bits"], 0.5)
        self.assertEqual(sample["by_label"]["-"]["cells"], 1)
        self.assertEqual(pb.bounds(["---", "---"])["lower_bits"], 0)
        self.assertEqual(pb.bounds(["aa", "bb", "cc", "dd", "--"])["maximal_rectangles"], 5)

    def test_log_rounds_down_for_both_signs(self):
        with localcontext() as ctx:
            ctx.prec = 64
            for p, q in (
                (1, 1),
                (8, 1),
                (1, 16),
                (6, 7),
                (11, 5),
                (2**48 - 1, 2**48),
                (124 * 62, 689),
                (3, 2**48),
            ):
                actual = Decimal(pb._log_lower(p, q)) / (1 << pb.FRACTION_BITS)
                target = (Decimal(p) / q).ln() / Decimal(2).ln()
                self.assertLessEqual(actual, target + Decimal("1e-60"))
                self.assertLess(target - actual, Decimal("1e-12"))

    def test_malformed_and_mismatched_tables(self):
        for rows in ([], [""], ["a", "bd"], ["?"], ["a", None]):
            with self.assertRaises(ValueError):
                pb.bounds(rows)
        with patch.object(pb.disclosure, "audit_table", return_value={}):
            with self.assertRaisesRegex(ValueError, "different outcome"):
                pb.bounds(["a"], matrix=[["b+"]])
            with self.assertRaisesRegex(ValueError, "not a rectangle"):
                pb.bounds(["aa", "aa"], matrix=[["a+", "ba+"], ["ba+", "a+"]])


class PrivacyBoundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = pb.run(FOLDER, check_seven=True)

    def test_fixed_table_includes_exact_exit_and_label_counts(self):
        record = self.report
        self.assertEqual(record["cells"], 149**2)
        self.assertEqual(record["choice_sha256"], record["certificate"]["choice_sha256"])
        self.assertEqual(record["maximal_rectangles"], 16561)
        for label, n, concepts, area in (
            ("a", 4930, 4384, 1326),
            ("b", 5396, 3680, 1632),
            ("c", 5672, 4308, 2040),
            ("d", 5961, 4175, 2601),
            ("-", 242, 14, 25),
        ):
            row = record["by_label"][label]
            self.assertEqual(
                (row["cells"], row["maximal_rectangles"], row["max_area"]),
                (n, concepts, area),
            )
            self.assertLessEqual(row["max_mass_units"], record["mass_denominator"])

    def test_real_protocol_matches_both_entropy_calculations(self):
        report = self.report
        actual = report["comparison"]
        self.assertEqual(actual["transcripts"], 1533)
        self.assertAlmostEqual(report["area_bits"], 1.2063497298)
        self.assertAlmostEqual(report["weighted_bits"], 2.0132772304)
        self.assertEqual(report["lower_bits"], report["weighted_bits"])
        self.assertGreater(actual["total_extra_bits"], report["lower_bits"])
        self.assertAlmostEqual(actual["total_extra_bits"], 5.679662875692)
        self.assertAlmostEqual(
            actual["total_extra_bits"],
            actual["opener_extra_bits"] + actual["responder_extra_bits"],
        )

    def test_checked_weights_and_transcript_cannot_be_replaced(self):
        with patch.object(pb, "run", return_value=self.report):
            for key in (
                "weights_sha256",
                "areas_sha256",
                "lower_bits",
                "comparison",
                "choice_sha256",
            ):
                bad = deepcopy(self.report)
                bad[key] = None
                with self.assertRaisesRegex(ValueError, "differs"):
                    pb.verify(bad, FOLDER, check_seven=True)

    def test_default_cli_avoids_checkout_import(self):
        expected = deepcopy(self.report)
        del expected["comparison"]
        # The expensive bound computation was exercised in setUpClass.
        with (
            patch.dict(sys.modules, {"examples": None, "examples.seven": None}),
            patch.object(pb, "bounds", return_value=deepcopy(expected)) as calculate,
            redirect_stdout(io.StringIO()) as output,
        ):
            pb.main([str(FOLDER)])
        self.assertEqual(digest(calculate.call_args.args[0]), expected["choice_sha256"])
        self.assertIsNone(calculate.call_args.kwargs["matrix"])
        self.assertEqual(json.loads(output.getvalue()), expected)
