"""Small independent checks for the six-action projection certificate."""

import json
import unittest
from itertools import combinations, permutations, product
from pathlib import Path

from pactloop import six_deviations as proof

TABLE = Path(__file__).resolve().parents[1] / "results" / "optimal" / "choices.json"


def brute_color(vertices, lists, edges):
    """Try literal color assignments without the checker's bitsets or pruning."""
    for colors in product(*(lists[v] for v in vertices)):
        assigned = dict(zip(vertices, colors, strict=True))
        if all(
            assigned[x] != assigned[y] for x, y in edges if x in assigned and y in assigned
        ):
            return True
    return False


def direct(table, legal, rows, columns):
    """Enumerate third offers on a deal-only ba rectangle.

    For each surviving third offer, identify the entire desired outcome vector
    a fourth letter has to communicate. The fourth letter may name only one
    vector. Columns with the same vector can use different letters.
    """
    columns = [j for j in columns if any(table[i][j] != "b" for i in rows)]
    rows = [i for i in rows if any(table[i][j] != "a" for j in columns)]

    def enough(group, x):
        outcomes = {j: tuple(table[i][j] for i in group) for j in columns}
        live = [j for j in columns if outcomes[j] != ("abcd"[x],) * len(group)]
        vectors = set(outcomes[j] for j in live)
        if len(vectors) > 4:
            return False
        if not live:
            return True
        return any(
            all(any(code[y] == outcomes[j] for y in legal[j]) for j in live)
            for code in product(vectors, repeat=4)
        )

    for letters in product(*(legal[i] for i in rows)):
        groups = [[] for _ in range(4)]
        for i, x in zip(rows, letters, strict=True):
            groups[x].append(i)
        if all(enough(group, x) for x, group in enumerate(groups) if group):
            return True
    return False


class SixDeviations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = json.loads(TABLE.read_text(encoding="utf8"))
        cls.legal, cls.groups = proof._population()

    def test_coloring_and_returned_obstructions(self):
        vertices = range(4)
        pairs = list(combinations(vertices, 2))
        for flags in product((False, True), repeat=6):
            links = [edge for edge, keep in zip(pairs, flags, strict=True) if keep]
            neighbors = [
                sum(1 << (y if x == v else x) for x, y in links if v in (x, y))
                for v in vertices
            ]
            for lists in (
                [(0, 1, 2, 3)] * 4,
                [(1, 3)] * 4,
                [(2,), (0, 2), (2, 3), (0, 3)],
                [(0,), (0,), (1, 2, 3), (1, 3)],
                [(), (0,), (1,), (2,)],
            ):
                allowed = tuple(
                    sum(1 << v for v in vertices if color in lists[v]) for color in range(4)
                )
                subset = proof._obstruction(15, allowed, neighbors)
                self.assertEqual(subset == 0, brute_color(vertices, lists, links))
                if subset:
                    witness = [v for v in vertices if subset & (1 << v)]
                    self.assertFalse(brute_color(witness, lists, links))

    def test_small_rectangle_against_direct_fourth_letter_codebooks(self):
        rows = {65, 67, 74, 75, 69}
        cols = [25, 76, 77, 143, 144, 121, 145, 123, 146]
        self.assertTrue(all(self.table[i][j] != "-" for i in rows for j in cols))
        for r, d in ((0, 0), (0, 1), (1, 0)):
            possible = any(
                direct(self.table, self.legal, rows - set(skip), keep)
                for skip in combinations(rows, r)
                for keep in combinations(cols, len(cols) - d)
            )
            self.assertEqual(possible, bool(r + d))
            self.assertEqual(
                proof._possible(self.table, self.legal, rows, cols, "b", "a", r, d),
                possible,
            )

    def test_shared_column_deletion_masks_against_explicit_lists(self):
        # Seven columns in five distinct outcome classes. Repeated vectors
        # can have different legal offers. A deletion can remove a whole
        # vector class or leave a copy with stricter permissions.
        patterns = ("ab", "ab", "bb", "cd", "dc", "bc", "bc")
        lists = [(0, 1), (2,), (1,), (0, 1, 3), (2, 3), (1, 2), (1,)]
        vertices = range(len(patterns))
        links = [(i, j) for i, j in combinations(vertices, 2) if patterns[i] != patterns[j]]
        edges = [
            sum(1 << j for j in vertices if patterns[j] != patterns[i]) for i in vertices
        ]
        free = tuple(sum(1 << i for i in vertices if y in lists[i]) for y in range(4))
        full = (1 << len(patterns)) - 1
        for budget in range(4):
            cases, drops = proof._scenarios(len(patterns), budget)
            filtered = proof._vector_filter(full, edges, cases, drops, budget)
            feasible = proof._colorings(full, free, edges, cases, drops, budget)
            deletions = [
                skip for n in range(budget + 1) for skip in combinations(vertices, n)
            ]
            self.assertEqual(cases.bit_count(), len(deletions))
            for bit, skip in enumerate(deletions):
                keep = [i for i in vertices if i not in skip]
                self.assertEqual(
                    bool(filtered & (1 << bit)), len({patterns[i] for i in keep}) <= 4
                )
                self.assertEqual(
                    bool(feasible & (1 << bit)), brute_color(keep, lists, links)
                )
            self.assertEqual(feasible & ~filtered, 0)

    def test_removing_a_row_can_enable_two_early_acceptances(self):
        rows, cols = self.groups["b"], sorted(self.groups["a"])
        for j in (130, 131):
            self.assertEqual({i for i in rows if self.table[i][j] != "b"}, {47})
        self.assertFalse(
            proof._possible(self.table, self.legal, rows, cols, "b", "a", 2, 0)
        )

    def test_counting_from_excluded_budgets(self):
        checks = {
            a + b: [(1, 1)] if proof.MIXED[a] == b else [(0, 1), (2, 0)]
            for a, b in permutations("abcd", 2)
        }
        self.assertEqual(proof._bounds(checks), (894, 36))
        # Minimize over each letter's opening deviations and every allocation
        # of the 45 tied rows, independently of the linear inequality.
        costs = [
            min(149 * k + (26 - k + t) * max(0, 6 - 2 * k) for k in range(27))
            for t in range(46)
        ]
        self.assertEqual(
            min(
                costs[i] + costs[j] + costs[k] + costs[45 - i - j - k]
                for i in range(46)
                for j in range(46 - i)
                for k in range(46 - i - j)
            ),
            894,
        )
        checks["ab"] = [(2, 0)]
        with self.assertRaises(ValueError):
            proof._bounds(checks)

    def test_table_commitment_rejects_a_changed_cell(self):
        altered = self.table.copy()
        altered[0] = "a" + altered[0][1:]
        with self.assertRaisesRegex(ValueError, "fixed optimal choice table"):
            proof.verify(altered)

    def test_extended_local_symmetries_and_minimum_over_tied_permissions(self):
        checks = dict(proof.EXTENDED)
        for pair, source in (("ad", "ac"), ("bd", "bc"), ("da", "ca"), ("db", "cb")):
            self.assertEqual(proof._swap_certificate(self.table, self.groups, pair), source)
            checks[pair] = checks[source]
        tied = set(range(149)) - set.union(*self.groups.values())
        self.assertEqual(len(tied), 45)
        rates = ([10, 7, 5, 2, 2, 0],) * 2 + ([11, 8, 5, 3, 3, 0],) * 2
        self.assertEqual(
            proof._response_counts(checks), dict(zip("abcd", rates, strict=True))
        )

        # Independent calculation from the multiplicities of tied permissions.
        # For sorted prices, the cheapest letter serves 38 tied types, the
        # second serves six and the third serves the remaining two-letter type.
        def cost(counts):
            prices = [r[k] for r, k in zip(rates, counts, strict=True)]
            a, b, c, _ = sorted(prices)
            unique = sum(
                (149 - p) * k + 26 * p for k, p in zip(counts, prices, strict=True)
            )
            return unique + 38 * a + 6 * b + c

        self.assertEqual(min(map(cost, product(range(6), repeat=4))), 1472)
        self.assertEqual(proof._bounds(checks, [self.legal[i] for i in tied]), (1472, 56))
