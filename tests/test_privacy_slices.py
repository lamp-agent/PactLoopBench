import base64
import json
import unittest
from copy import deepcopy
from decimal import Decimal, localcontext
from itertools import combinations, product
from pathlib import Path
from unittest.mock import patch

from pactloop import privacy_dual as dual
from pactloop import privacy_slices as slices

RESULTS = Path(__file__).resolve().parents[1] / "results"
FOLDER = RESULTS / "optimal"
PROOF = RESULTS / "privacy-slices.json"
ONE = 1 << dual.PRICE_BITS
LIMITS = [0] + [dual._threshold(k) for k in range(1, 10)]


def _prices(rows):
    return [[x * ONE for x in line] for line in rows]


def _subsets(n):
    return [subset for k in range(1, n + 1) for subset in combinations(range(n), k)]


class SliceMechanics(unittest.TestCase):
    def test_neither_direction_alone_suffices(self):
        # The two zeroes form a cheap pair but cannot form a rectangle.
        block = _prices([[0, 4], [4, 0]])
        with self.assertRaisesRegex(ValueError, "prefix of size 2"):
            dual._prefixes([3, 3], block, LIMITS)
        self.assertEqual(slices._check_shapes(block, LIMITS), 0)

    def test_pruning_must_work_in_both_directions(self):
        # The two cheapest row and column minima each sum to 7 for 2 x 2.
        # Column 3 costs >= 5, and every other column costs >= 3. Omitting
        # that column raises the row bound to 11. No row can be omitted.
        block = _prices([[6, 1, 1], [2, 3, 6], [1, 5, 4]])
        self.assertEqual(slices._check_shapes(block, LIMITS), 1)
        self.assertEqual(slices._check_shapes(tuple(zip(*block, strict=True)), LIMITS), 1)

    def test_transpose_counts_and_self_transpose_singleton(self):
        block = _prices([[6, 1, 1], [2, 3, 6], [1, 5, 4]])
        prices = [[0] * 7 for _ in range(7)]
        for i, row in enumerate(block):
            for j, price in enumerate(row):
                prices[i][j + 3] = prices[j + 3][i] = price
        # The first six rows cover a 3 x 3 block and its transpose.
        # Cell (6, 6) forms a separate self-transpose rectangle.
        masks = [56, 56, 56, 7, 7, 7, 64]
        self.assertEqual(
            slices._check_label(masks, prices, LIMITS),
            {
                "maximal_rectangles": 3,
                "shapes": 19,
                "shapes_evaluated": 10,
                "shapes_requiring_pruning": 2,
            },
        )

    def test_one_unit_violation_inside_larger_rectangle(self):
        block = _prices([[5, 1, 1], [1, 1, 7], [1, 7, 7]])
        self.assertEqual(slices._check_shapes(block, LIMITS), 1)
        block[0][0] -= 1
        self.assertGreater(sum(map(sum, block)), LIMITS[9])
        with self.assertRaisesRegex(ValueError, "shape 2 x 2"):
            slices._check_shapes(block, LIMITS)

    def test_every_accepted_small_matrix_passes_exhaustive_rectangle_check(self):
        for m, n, values in [(2, 3, (0, 1, 3, 6)), (3, 3, (1, 6))]:
            rectangles = list(product(_subsets(m), _subsets(n)))
            accepted = pruned = 0
            for cells in product(values, repeat=m * n):
                block = _prices([cells[start : start + n] for start in range(0, m * n, n)])
                try:
                    pruned += slices._check_shapes(block, LIMITS)
                except ValueError:
                    continue
                accepted += 1
                for rows, cols in rectangles:
                    total = sum(block[i][j] for i in rows for j in cols)
                    self.assertGreaterEqual(total, LIMITS[len(rows) * len(cols)])
            self.assertGreater(accepted, 0)
            if m == n:
                self.assertGreater(pruned, 0)

    def test_symmetric_table_and_matching_labels_required(self):
        for rows in ([], ["a-"], ["a-", "aa"], ["x"]):
            with self.assertRaisesRegex(ValueError, "symmetric"):
                slices._compute(rows, {})
        with self.assertRaisesRegex(ValueError, "labels"):
            slices._compute(["a-", "--"], {})


class FixedSliceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((FOLDER / "choices.json").read_text(encoding="utf-8"))
        cls.record = json.loads(PROOF.read_text(encoding="utf-8"))
        cls.summary = slices.check(FOLDER, PROOF)

    def test_improvement_for_same_table(self):
        prior = json.loads((RESULTS / "privacy-dual.json").read_text(encoding="utf-8"))
        self.assertEqual(prior["choice_sha256"], self.record["choice_sha256"])
        self.assertEqual(self.summary["cells"], 149**2)
        self.assertEqual(self.summary["prices"], 6584)
        self.assertEqual(self.summary["maximal_rectangles"], 16561)
        self.assertEqual(self.summary["shapes"], 17420121)
        self.assertEqual(self.summary["shapes_evaluated"], 8711361)
        self.assertEqual(self.summary["shapes_requiring_pruning"], 31086)
        self.assertEqual(self.summary["lower_units"], 3412064904513)
        self.assertEqual(
            self.summary["lower_bits"], self.summary["lower_units"] / dual.SCALE
        )
        self.assertGreater(self.summary["lower_units"], prior["summary"]["lower_units"])
        for label in "abcd":
            self.assertLess(
                self.summary["by_label"][label]["price_units"],
                prior["summary"]["by_label"][label]["price_units"],
            )

    def test_slice_witness_exceeds_prefix_test_scope(self):
        with self.assertRaisesRegex(ValueError, "prefix of size"):
            dual._compute(self.rows, self.record["prices"])

    def test_objective_with_high_precision_logs_and_both_observers(self):
        with localcontext() as ctx:
            ctx.prec = 60
            logs = {n: Decimal(n).ln() / Decimal(2).ln() for n in range(1, 150)}
            base = sum(
                logs[line.count(c)]
                for lines in (self.rows, zip(*self.rows, strict=True))
                for line in lines
                for c in line
            )
            cost = sum(v["price_units"] for v in self.summary["by_label"].values())
            expected = (base - Decimal(cost) / ONE) / len(self.rows) ** 2
            bound = Decimal(self.summary["lower_units"]) / dual.SCALE
            self.assertLessEqual(bound, expected)
            self.assertLess(expected - bound, Decimal(3) / dual.SCALE)

    def test_reject_zero_prices_and_tampered_metadata(self):
        bad = deepcopy(self.record)
        n = self.summary["by_label"]["a"]["prices"]
        bad["prices"]["a"] = base64.b64encode(bytes(2 * n)).decode("ascii")
        with self.assertRaisesRegex(ValueError, "dual constraint"):
            slices.verify(self.rows, bad)
        with self.assertRaisesRegex(ValueError, "choice table"):
            slices.verify(self.rows[::-1], self.record)
        with self.assertRaisesRegex(ValueError, "certificate"):
            slices.verify(self.rows, {**self.record, "protocol": dual.PROTOCOL})
        bad = deepcopy(self.record)
        bad["summary"]["lower_units"] += 1
        with (
            patch.object(slices, "_compute", return_value=self.summary),
            self.assertRaisesRegex(ValueError, "Summary differs"),
        ):
            slices.verify(self.rows, bad)
