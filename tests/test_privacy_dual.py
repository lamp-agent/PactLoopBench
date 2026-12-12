import base64
import json
import struct
import unittest
from copy import deepcopy
from decimal import Decimal, localcontext
from itertools import product
from pathlib import Path
from unittest.mock import patch

from pactloop import privacy_dual as dual

RESULTS = Path(__file__).resolve().parents[1] / "results"
FOLDER = RESULTS / "optimal"
PROOF = RESULTS / "privacy-dual.json"
ONE = 1 << dual.PRICE_BITS


def _block(*values):
    return base64.b64encode(struct.pack(f">{len(values)}H", *values)).decode("ascii")


class DualMechanics(unittest.TestCase):
    def test_log_bounds_and_thresholds(self):
        with localcontext() as ctx:
            ctx.prec = 65
            for n in [
                1,
                2,
                3,
                7,
                8,
                9,
                15,
                25,
                149,
                1326,
                2601,
                4917,
                9834,
                19668,
                16383,
                16384,
                16385,
                149**2,
            ]:
                lower, upper = dual._log_interval(n)
                log = Decimal(n).ln() / Decimal(2).ln()
                tol = Decimal("1e-50")
                self.assertLessEqual(lower - tol, log * dual.SCALE)
                self.assertGreaterEqual(upper + tol, log * dual.SCALE)
                self.assertLessEqual(upper - lower, 1)
                self.assertGreaterEqual(dual._threshold(n) + tol, log * n * ONE)
                # Rounding the logarithm outwards can add one extra price
                # unit beyond ceil(n log2(n) * ONE), e.g. at n = 4917.
                self.assertLessEqual(
                    dual._threshold(n) - 1 - Decimal(n) * ONE / dual.SCALE,
                    log * n * ONE + tol,
                )
                if n & (n - 1) == 0:
                    self.assertEqual(lower, upper)
                    self.assertEqual(dual._threshold(n), (n.bit_length() - 1) * n * ONE)

    def test_maximal_rectangles_on_every_binary_three_by_three_matrix(self):
        # A rectangle is represented here by a 9-bit mask of physical cells.
        rectangles = [
            sum(cols << (3 * i) for i in range(3) if rows >> i & 1)
            for rows, cols in product(range(1, 8), repeat=2)
        ]
        for cells in range(512):
            masks = [(cells >> (3 * i)) & 7 for i in range(3)]
            valid = [q for q in rectangles if q & cells == q]
            expected = [q for q in valid if all(q == r or q & r != q for r in valid)]
            actual = [
                sum(1 << (3 * i + j) for i in rows for j in cols)
                for rows, cols in dual._concepts(masks)
            ]
            self.assertCountEqual(expected, actual)

    def test_largest_rectangle_alone_is_insufficient(self):
        masks = [3, 3]
        limits = [0] + [dual._threshold(k) for k in range(1, 5)]
        prices = [[0, 0], [4 * ONE, 4 * ONE]]
        self.assertEqual(sum(map(sum, prices)), limits[4])
        with self.assertRaisesRegex(ValueError, "prefix of size 2"):
            dual._prefixes(masks, prices, limits)
        self.assertEqual(dual._prefixes(masks, [[2 * ONE] * 2] * 2, limits), (1, 4))

    def test_class_prices_expand_with_multiplicity_and_transpose(self):
        # Rows 0 and 2 match. Cell (1,1) belongs to a different label.
        matrix, n = dual._expand([7, 5, 7], _block(11, 29))
        self.assertEqual(n, 2)
        self.assertEqual(matrix, [[11, 29, 11], [29, 0, 29], [11, 29, 11]])
        for malformed in (_block(), _block(11, 29, 5), "!!!!", "AAE!", "AAF="):
            with self.assertRaises(ValueError):
                dual._expand([1], malformed)

    def test_singletons_constant_and_exact_l_shape(self):
        record = dual._compute(["a-", "-b"], dict.fromkeys("ab-", _block(0)))
        self.assertEqual(record["maximal_rectangles"], 4)
        self.assertEqual(record["lower_units"], 0)
        self.assertEqual(
            dual._compute(["--", "--"], {"-": _block(2 * ONE)})["lower_bits"], 0
        )
        # For exit the corner (1,1) carries both bits. Each maximal exit
        # rectangle has two cells. Four baseline bits less two, over four cells.
        sample = dual._compute(["a-", "--"], {"a": _block(0), "-": _block(0, 2 * ONE)})
        self.assertEqual(sample["lower_bits"], 0.5)
        self.assertEqual(sample["by_label"]["-"]["prefixes"], 4)
        for rows in ([], ["a-"], ["a-", "aa"], ["x"]):
            with self.assertRaisesRegex(ValueError, "symmetric"):
                dual._compute(rows, {})
        with self.assertRaisesRegex(ValueError, "labels"):
            dual._compute(["a-", "--"], {"a": _block(0)})


class FixedDualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((FOLDER / "choices.json").read_text(encoding="utf-8"))
        cls.record = json.loads(PROOF.read_text(encoding="utf-8"))
        cls.summary = dual.check(FOLDER, PROOF)

    def test_certificate_and_comparison_have_the_same_objective(self):
        previous = json.loads((RESULTS / "privacy-bound.json").read_text(encoding="utf-8"))
        self.assertEqual(previous["choice_sha256"], dual.TARGET)
        self.assertEqual(self.summary["cells"], 149**2)
        self.assertEqual(self.summary["prices"], 6584)
        self.assertEqual(self.summary["maximal_rectangles"], 16561)
        self.assertEqual(self.summary["prefixes"], 17420121)
        self.assertEqual(self.summary["by_label"]["-"]["cells"], 242)
        self.assertEqual(self.summary["lower_units"], 3157601731033)
        self.assertEqual(self.summary["lower_bits"], 3157601731033 / (1 << 40))
        self.assertGreater(self.summary["lower_bits"], previous["lower_bits"])
        self.assertLess(
            self.summary["lower_bits"], previous["comparison"]["total_extra_bits"]
        )

    def test_bad_witness_fails_before_checking_summary(self):
        bad = deepcopy(self.record)
        bad["prices"]["a"] = _block(*([0] * self.summary["by_label"]["a"]["prices"]))
        with self.assertRaisesRegex(ValueError, "Dual constraint"):
            dual.verify(self.rows, bad)

    def test_direct_entropy_calculation_bounds_rounding_loss(self):
        # Recompute both observers separately without using selector symmetry
        # or the verifier's fixed-point logarithms.
        with localcontext() as ctx:
            ctx.prec = 64
            logs = {n: Decimal(n).ln() / Decimal(2).ln() for n in range(1, 150)}
            opener = sum(logs[row.count(c)] for row in self.rows for c in row)
            responder = sum(
                logs[col.count(c)] for col in zip(*self.rows, strict=True) for c in col
            )
            cost = sum(b["price_units"] for b in self.summary["by_label"].values())
            baseline = (opener + responder - Decimal(cost) / ONE) / (149**2)
            certified = Decimal(self.summary["lower_units"]) / dual.SCALE
            self.assertLessEqual(certified, baseline)
            # Two downward-rounded logs and one downward-rounded final mean.
            self.assertLess(baseline - certified, Decimal(3) / dual.SCALE)

    def test_wrong_table_metadata_duplicate_and_exaggerated_bound(self):
        with self.assertRaisesRegex(ValueError, "choice table"):
            dual.verify(self.rows[::-1], self.record)
        with self.assertRaisesRegex(ValueError, "certificate"):
            dual.verify(self.rows, {**self.record, "protocol": "unknown"})
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            dual._unique([("prices", 1), ("prices", 2)])
        bad = deepcopy(self.record)
        bad["summary"]["lower_units"] += 1
        with (
            patch.object(dual, "_compute", return_value=self.summary),
            self.assertRaisesRegex(ValueError, "Summary differs"),
        ):
            dual.verify(self.rows, bad)
