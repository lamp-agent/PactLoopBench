"""Independent enumeration of story swaps and ordered bootstrap samples."""

import json
import unittest
from itertools import combinations_with_replacement, product

from pactloop.paired_counts import compare


def enumerate_reference(deltas, width):
    n = len(deltas)
    flipped = [
        sum(s * d for s, d in zip(signs, deltas, strict=True))
        for signs in product((-1, 1), repeat=n)
    ]
    p = sum(abs(v) >= abs(sum(deltas)) for v in flipped) / len(flipped)
    samples = sorted(sum(sample) for sample in product(deltas, repeat=n))
    # Nearest ranks, indexed from zero. Repeated stories retain their mass.
    ranks = [(k * len(samples) - 1) // 40 for k in (1, 39)]
    return p, [samples[i] / (n * width) for i in ranks]


class PairedCounts(unittest.TestCase):
    def test_direction_totals_ties_and_magnitudes(self):
        result = compare([0, 2, 4, 1, 8], [3, 3, 5, 0, 8])
        self.assertEqual(
            json.loads(json.dumps(result, allow_nan=False)),
            {
                "n": 5,
                "per_story": 8,
                "shared": 15,
                "private": 19,
                "difference": 0.1,
                "improved": 3,
                "tied": 1,
                "worse": 1,
                "deltas": [3, 1, 1, -1, 0],
                "exact_two_sided_p": 0.5,
                "bootstrap95": [-0.025, 0.25],
            },
        )

    def test_all_small_delta_multisets_against_direct_enumeration(self):
        for n in range(1, 6):
            for deltas in combinations_with_replacement(range(-2, 3), n):
                shared = [max(0, -d) for d in deltas]
                private = [max(0, d) for d in deltas]
                result = compare(shared, private, 2)
                p, interval = enumerate_reference(deltas, 2)
                self.assertEqual(result["exact_two_sided_p"], p, deltas)
                self.assertEqual(result["bootstrap95"], interval, deltas)

    def test_single_story_and_all_ties(self):
        single = compare([1], [0], per_story=1)
        self.assertEqual(single["exact_two_sided_p"], 1)
        self.assertEqual(single["bootstrap95"], [-1, -1])
        ties = compare([1, 2, 3], [1, 2, 3])
        self.assertEqual(ties["tied"], 3)
        self.assertEqual(ties["exact_two_sided_p"], 1)
        self.assertEqual(ties["bootstrap95"], [0, 0])

    def test_largest_schedule_uses_whole_stories(self):
        extreme = compare([0] * 64, [16] * 64, 16)
        self.assertEqual(extreme["private"], 1024)
        self.assertEqual(extreme["bootstrap95"], [1, 1])
        self.assertEqual(extreme["exact_two_sided_p"], 2 / 2**64)
        half = compare([0, 16] * 32, [16, 0] * 32, 16)
        # Binomial(64, 1/2) has 2.5% and 97.5% quantiles 24 and 40.
        self.assertEqual(half["bootstrap95"], [-0.25, 0.25])
        self.assertEqual(half["exact_two_sided_p"], 1)

    def test_reject_misaligned_and_mistyped_inputs(self):
        for invalid in (None, (), (1,), "1", [], [1, 2], [True], [1.0], [-1], [9]):
            for a, b in ((invalid, [1]), ([1], invalid)):
                with self.subTest(shared=a, private=b), self.assertRaises(ValueError):
                    compare(a, b)
        for count in (0, 65):
            with self.assertRaises(ValueError):
                compare([0] * count, [0] * count)
        for width in (None, True, 0, 17, 8.0, "8"):
            with self.assertRaises(ValueError):
                compare([0], [0], width)
        with self.assertRaises(ValueError):
            compare([2], [3], 2)
