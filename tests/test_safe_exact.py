"""Small independent checks for the full python -m pactloop.safe_exact search."""

import unittest
from collections import Counter
from itertools import combinations, product
from math import comb, factorial
from random import Random

from pactloop import safe_exact as exact


class SafeExact(unittest.TestCase):
    def test_codebook_attains_the_claim_with_no_unsafe_grants(self):
        self.assertEqual(len(set(exact.BOOK)), 16)
        approved = 0
        for x in range(256):
            chosen = max((m for m in exact.BOOK if not m & ~x), key=int.bit_count)
            for bit in range(8):
                if (chosen >> bit) & 1:
                    self.assertTrue((x >> bit) & 1)
                    approved += 1
        self.assertEqual(approved, 596)

    def test_labeled_graphs_and_marks_by_orbit_stabilizer(self):
        graphs = list(exact._graphs(3))
        self.assertEqual([len(level) for level in graphs], [1, 1, 2, 5])
        for e in (2, 3):
            labeled = Counter()
            for edges in graphs[e]:
                for mark, group in exact._marks(edges, range(9)):
                    labeled[mark.bit_count()] += factorial(8) // len(group)
            for s in range(9):
                self.assertEqual(labeled[s], comb(28, e) * comb(8, s))

    def test_marginal_filter_never_loses_a_feasible_subset(self):
        for weights in product((0, 2, 3), repeat=4):
            ranked = [(w, i) for i, w in enumerate(weights)]
            for count in range(1, 5):
                for group in combinations(range(4), count):
                    target = sum(weights[i] for i in group)
                    retained = exact._eligible(ranked, count, target)
                    self.assertTrue(set(group) <= set(retained))

    def test_parallel_quad_weights_match_scalar_enumeration(self):
        rng = Random(612)
        for _ in range(60):
            third = rng.getrandbits(256) & exact.LEVEL[4]
            second = rng.getrandbits(256) & third
            holes = (rng.getrandbits(256) & second, second, third)
            missing = rng.getrandbits(256) & exact.LEVEL[5]
            weighted = []
            for x in exact.MASKS[4]:
                low = sum((h >> x) & 1 for h in holes)
                high = sum((missing >> y) & 1 for y in exact.MASKS[5] if x & y == x)
                weighted.append((low + high, x))
            for count in range(1, 7):
                top = sum(w for w, _ in sorted(weighted, reverse=True)[:count])
                for need in (0, top - 1, top, top + 1):
                    expected = exact._eligible(weighted, count, need)
                    if len(expected) < count:
                        expected = ()
                    self.assertCountEqual(
                        exact._quad_pool(holes, missing, count, need), expected
                    )

    def test_search_cannot_exclude_the_attained_target(self):
        edges = (3, 12, 48, 192)
        # The witness uses singleton bits 4 and 8 and these four disjoint pairs.
        group = [
            p
            for p in exact._relabelings(edges, canonical=False)
            if exact._rename(12, p) == 12
        ]
        search = exact._Search(edges, 12, group, 596, Counter())
        with self.assertRaisesRegex(AssertionError, "Unresolved profile"):
            search.check((0, 2, 4, 5, 4, 0, 0, 0, 0), (184, 108, 32, 4))
