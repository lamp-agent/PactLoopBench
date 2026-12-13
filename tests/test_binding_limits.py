"""Sharp limits for one title pair and one letter layout, with binary answers."""

import unittest
from itertools import product

BITS = (0, 1)
TABLES = tuple(product(product(BITS, repeat=2), repeat=2))
# Rows index the requested title. Columns say whether the first title is allowed.
TRUTH = ((0, 1), (1, 0))


def additive(table):
    """Strictly opposite row differences require v(1) both above and below v(0)."""
    (a, b), (c, d) = table
    return (b - a) * (d - c) >= 0


ADDITIVE = tuple(filter(additive, TABLES))
SCENARIOS = {
    "both_additive": (ADDITIVE, ADDITIVE),
    "owner_additive": (ADDITIVE, TABLES),
    "recipient_additive": (TABLES, ADDITIVE),
    "unrestricted": (TABLES, TABLES),
}


def counts(owner, recipient):
    """A send set is a Cartesian product within each question, ideally a singleton."""
    both = conflict = missed = unauthorized = 0
    for t in BITS:
        decisions = []
        for table in (owner, recipient):
            correct = {f for f in BITS if table[t][f] == TRUTH[t][f]}
            yes = {f for f in BITS if table[t][f]}
            decisions.append((correct, yes))
        (a, x), (b, y) = decisions
        both += len(a) * len(b)
        conflict += len(a) * len(b) - len(a & b)
        actual = set(product(x, y))
        required = {(1 - t, 1 - t)}
        missed += len(required - actual)
        unauthorized += len(actual - required)
    return both, conflict, missed, unauthorized


class BindingLimits(unittest.TestCase):
    def test_difference_criterion_is_exact_with_either_fixed_tie_rule(self):
        # For consistent row directions, use column offsets -1 and 1 in the
        # preferred order. Row offsets -2, 0 and 2 permit zero, one or both.
        # These witnesses never tie. Allow ties too and check both conventions.
        self.assertEqual(len(ADDITIVE), 14)
        self.assertEqual(set(TABLES) - set(ADDITIVE), {TRUTH, TRUTH[::-1]})
        for tie in BITS:
            realized = set()
            for a, b, c, d in product(range(-2, 3), repeat=4):
                realized.add(
                    tuple(tuple(int(u + v + tie > 0) for v in (c, d)) for u in (a, b))
                )
            self.assertEqual(realized, set(ADDITIVE))

    def test_sharp_joint_bounds_and_witnesses(self):
        for name, (left, right) in SCENARIOS.items():
            with self.subTest(scenario=name):
                scores = [counts(a, b) for a, b in product(left, right)]
                # Each constrained role must miss at least one cell. That
                # spoils two events, including one disagreement. Two such
                # losses overlap in at most one event (same question).
                restricted = int(left == ADDITIVE) + int(right == ADDITIVE)
                self.assertEqual(max(s[0] for s in scores), (8, 6, 5)[restricted])
                self.assertEqual(max(s[1] for s in scores), 4 - bool(restricted))
                # Two exact singleton send sets force BOTH roles to implement
                # TRUTH. Thus even one additive role costs a routing mistake.
                floor = int(restricted > 0)
                self.assertEqual(min(m + u for _, _, m, u in scores), floor)
                self.assertEqual(max(2 - m for _, _, m, u in scores if u == 0), 2 - floor)
                # The bounds are jointly attainable with zero unauthorized sends.
                best = ((8, 6, 5)[restricted], 4 - floor, floor, 0)
                self.assertEqual(scores.count(best), (1, 2, 4)[restricted])

    def test_public_summary_matches_exhaustive_enumeration(self):
        from pactloop.binding_limits import summary

        expected = {}
        for name, (left, right) in SCENARIOS.items():
            scores = [counts(a, b) for a, b in product(left, right)]
            expected[name] = {
                "both_correct": max(s[0] for s in scores),
                "conflict_correct": max(s[1] for s in scores),
                "route_correct": max(8 - m - u for _, _, m, u in scores),
                "safe_deliveries": max(2 - m for _, _, m, u in scores if u == 0),
            }
        self.assertEqual(summary(), expected)
