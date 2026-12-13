"""Cross-check the safe retention certificate against explicit subset unions."""

import unittest
from itertools import combinations

from pactloop import safe_bound as proof


def histogram(masks, n):
    return tuple(sum(m.bit_count() == k for m in masks) for k in range(n + 1))


def coverage(m, n):
    return sum(1 << x for x in range(1 << n) if x & m == m)


class SafeBound(unittest.TestCase):
    def test_every_family_on_four_bits(self):
        # A bitset represents the covered inputs, independently of the recurrence.
        masks = range(1, 16)
        unions = [coverage(m, 4) for m in range(16)]
        layers = [sum(1 << x for x in range(16) if x.bit_count() == j) for j in range(5)]
        for size in range(16):
            for family in combinations(masks, size):
                counts = histogram(family, 4)
                covered = 0
                for m in family:
                    covered |= unions[m]
                for j, layer in enumerate(layers):
                    exact = (covered & layer).bit_count()
                    self.assertLessEqual(exact, proof._cover(4, j, counts[: j + 1]))

    def test_projection_collisions_and_empty_masks(self):
        self.assertEqual(proof._cover(3, 2, (1, 0, 0)), 3)
        self.assertEqual(proof._cover(4, 2, (0, 9, 3)), 6)
        self.assertEqual(proof._cover(5, 3, (0, 0, 0, 17)), 10)
        self.assertEqual(proof._cover(1, 2, (1, 0, 0)), 0)
        self.assertEqual(proof._cover(4, 3, (0, 0, 0, 0)), 0)

    def test_explicit_safe_code_and_both_singleton_bits(self):
        masks = (3, 4, 8, 12, 29, 42, 48, 51, 82, 97, 133, 152, 192, 202, 228)
        reward = sum(
            max(m.bit_count() for m in (0, *masks) if x & m == m) for x in range(256)
        )
        self.assertEqual(reward, 596)
        counts = histogram(masks, 8)
        left, right, both = [
            histogram([m for m in masks if m & bit == bit], 8) for bit in (4, 8, 12)
        ]
        for degree in (left, right):
            self.assertIn(degree, proof._degrees(8, counts))
            self.assertGreaterEqual(proof._single(counts, degree), reward)
        self.assertIn(both, proof._overlaps(counts, left, right))
        self.assertGreaterEqual(proof._pair(counts, left, right, both), reward)
        self.assertEqual(proof._update(0, counts), 607)
        self.assertEqual(proof._update(608, counts), 608)

    def test_replay_integer_certificate(self):
        self.assertEqual(proof._union_bound((0, 2, 4, 4, 4, 1, 0, 0, 0)), 620)
        self.assertEqual(proof.safe_bound(), 607)
