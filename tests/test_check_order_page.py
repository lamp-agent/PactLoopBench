"""Cross-check the data and controls shipped by the offline check-order page."""

import json
import unittest
from copy import deepcopy
from fractions import Fraction
from itertools import combinations, product

from examples import build_check_order as page
from pactloop import consent, verification


def read_counts(counts, choices):
    """Every event reads one record, then reads the other on an initial yes."""
    sender = recipient = 0
    for signature, first in zip(sorted(counts), choices, strict=True):
        for truth, number in enumerate(counts[signature]):
            sender += number * (first == "O" or bool(truth % 2))
            recipient += number * (first == "R" or bool(truth // 2))
    return sender, recipient


def best_expected_peak(points):
    """Check all pairs crossing the diagonal without constructing a convex hull."""
    best = min(max(a, b) for a, b, _ in points)
    for (a, b, _), (c, d, _) in combinations(points, 2):
        if a < b and c > d:
            # The line through the endpoints meets x = y at this value.
            best = min(best, Fraction(b * c - a * d, b - a + c - d))
    return best


class CheckOrderTests(unittest.TestCase):
    def test_a_single_pattern_can_require_two_different_orders_in_a_mix(self):
        item = verification.study(dict.fromkeys(consent.KEYS))
        page.validate_pair(item)
        self.assertEqual(
            item["retrospective"]["points"], [[128, 256, "R"], [256, 128, "O"]]
        )
        self.assertEqual(item["balanced_mix"]["first_probability"], [1, 2])
        self.assertEqual(item["balanced_mix"]["expected_owner"], [192, 1])
        self.assertEqual(item["balanced_mix"]["expected_recipient"], [192, 1])
        self.assertEqual(item["held_block"], item["always_owner"])

    def test_damaged_counts_and_policy_are_rejected(self):
        original = verification.study(dict.fromkeys(consent.KEYS, True))
        for key, message in (
            ("retrospective", "frontier"),
            ("balanced_mix", "mixture"),
            ("held_block", "totals"),
            ("by_block", "counts"),
        ):
            changed = deepcopy(original)
            if key == "retrospective":
                changed[key]["points"][0][2] = "O"
            elif key == "balanced_mix":
                changed[key]["first_probability"] = [1, 3]
            elif key == "held_block":
                changed[key]["owner"] += 1
            else:
                changed[key]["club"]["total"] += 1
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, message):
                page.validate_pair(changed)


class CheckOrderPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = json.loads(page.SOURCE.read_bytes())
        cls.html = page.OUTPUT.read_bytes()
        raw = cls.html.split(b'<script id="data" type="application/json">')[1]
        cls.embedded = json.loads(raw.split(b"</script>")[0])

    def test_page_embeds_the_release_and_works_offline(self):
        self.assertEqual(self.html, page.render(self.source))
        self.assertEqual(self.embedded, self.source)
        for external in (b"http://", b"https://", b"fetch(", b"<script src="):
            self.assertNotIn(external, self.html)
        for name in ("owner", "recipient", "language", "ui", "plot", "point", "patterns"):
            self.assertEqual(self.html.count(f'id="{name}"'.encode()), 1)
        self.assertIn(b'type="range"', self.html)
        self.assertIn(b"aria-valuetext", self.html)
        self.assertIn(b"Object.keys(counts).sort()", self.html)

    def test_complete_pair_matrix_required(self):
        models = ("qwen3b", "qwen05", "qwen27b", "smol17")
        pairs = {f"{a}/{b}" for a, b in product(models, repeat=2)}
        self.assertEqual(set(self.embedded["languages"]), {"en", "zh"})
        for table in self.embedded["languages"].values():
            self.assertEqual(set(table), pairs)
        incomplete = deepcopy(self.source)
        incomplete["languages"]["en"].pop("qwen05/qwen27b")
        with self.assertRaisesRegex(ValueError, "Incomplete model pairs"):
            page.render(incomplete)

    def test_every_point_is_replayable_and_extrema_match(self):
        for lang, table in self.embedded["languages"].items():
            for models, item in table.items():
                with self.subTest(language=lang, models=models):
                    report = item["retrospective"]
                    counts, points = report["signature_counts"], report["points"]
                    self.assertEqual(
                        [sum(row[k] for row in counts.values()) for k in range(4)],
                        [64, 64, 64, 64],
                    )
                    previous = (0, 257)
                    for a, b, code in points:
                        self.assertTrue(set(code) <= {"O", "R"})
                        self.assertEqual(read_counts(counts, code), (a, b))
                        self.assertGreater(a, previous[0])
                        self.assertLess(b, previous[1])
                        previous = a, b
                    cheapest = report["min_total"]
                    peak = report["min_max"]
                    self.assertIn(cheapest, points)
                    self.assertIn(peak, points)
                    self.assertEqual(
                        sum(cheapest[:2]), 320 + sum(min(x[1:3]) for x in counts.values())
                    )
                    self.assertEqual(max(peak[:2]), min(max(p[:2]) for p in points))

    def test_randomized_expectations_and_held_block_sums(self):
        for table in self.embedded["languages"].values():
            for row in table.values():
                points = row["retrospective"]["points"]
                mix = row["balanced_mix"]
                x, y = (points[j] for j in mix["policies"])
                p = Fraction(*mix["first_probability"])
                self.assertTrue(0 <= p <= 1)
                mean = [p * x[k] + (1 - p) * y[k] for k in (0, 1)]
                self.assertEqual(Fraction(*mix["expected_owner"]), mean[0])
                self.assertEqual(Fraction(*mix["expected_recipient"]), mean[1])
                self.assertEqual(max(mean), best_expected_peak(points))
                self.assertEqual(set(row["by_block"]), set(consent.BLOCKS))
                for metric, value in row["held_block"].items():
                    self.assertEqual(
                        value, sum(r[metric] for r in row["by_block"].values())
                    )
                for key in ("always_owner", "always_recipient"):
                    self.assertEqual(row[key]["total"], 384)
                for key in ("always_owner", "always_recipient", "held_block", "fewer_yes"):
                    self.assertEqual(row[key]["sent"], 64)
