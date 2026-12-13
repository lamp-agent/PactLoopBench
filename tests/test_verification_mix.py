"""Check the expected verification burden independently of convex hull construction."""

import random
import unittest
from fractions import Fraction
from itertools import combinations

from pactloop.verification import balanced_mix


class RandomizedOrdering(unittest.TestCase):
    def test_every_pair_as_an_alternative(self):
        rng = random.Random(43190)
        for size in range(1, 15):
            for _ in range(40):
                xs = sorted(rng.sample(range(40), size))
                ys = sorted(rng.sample(range(40), size), reverse=True)
                points = [[x, y, ""] for x, y in zip(xs, ys, strict=True)]
                best = min(max(a, b) for a, b, _ in points)
                for (a, b, _), (c, d, _) in combinations(points, 2):
                    if (a - b) * (c - d) < 0:
                        # Intersection of y=x and the line through these points.
                        best = min(best, Fraction(a * d - b * c, a + d - b - c))
                mix = balanced_mix(points)
                i, j = mix["policies"]
                w = Fraction(*mix["first_probability"])
                self.assertTrue(0 <= w <= 1)
                loads = [w * points[i][k] + (1 - w) * points[j][k] for k in (0, 1)]
                self.assertEqual(
                    loads,
                    [
                        Fraction(*mix["expected_owner"]),
                        Fraction(*mix["expected_recipient"]),
                    ],
                )
                self.assertEqual(max(loads), best)

    def test_empty(self):
        with self.assertRaises(ValueError):
            balanced_mix([])
