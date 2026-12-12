"""The raw all-pairs pass is a separate command, python -m examples.check_ordinal."""

import unittest
from collections import Counter
from unittest.mock import patch

from examples import check_ordinal as check


class IndependentOrdinalCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.orders, cls.raw, cls.reps = check._population()

    def test_all_individual_profiles_and_weak_orders(self):
        self.assertEqual((len(self.raw), len(self.orders)), (1295, 149))
        self.assertEqual(set(self.raw), set(self.reps))
        self.assertEqual(set(self.orders), set(self.reps.values()))
        self.assertEqual(self.reps[(5, 0, 3, 3)], (2, 0, 1, 1))
        self.assertEqual(self.reps[(3, 0, 3, 5)], (1, 0, 1, 2))
        self.assertEqual(
            Counter(sum(bool(x) for x in v) for v in self.orders),
            {1: 4, 2: 18, 3: 52, 4: 75},
        )
        # One or four distinct levels give five realizations, two or three give ten.
        self.assertEqual(Counter(Counter(self.reps.values()).values()), {5: 39, 10: 110})

    def test_all_ordered_classes(self):
        with (
            patch("pactloop.ordinal.profiles", side_effect=AssertionError),
            patch("pactloop.ordinal.negotiate", side_effect=AssertionError),
            patch("pactloop.ordinal.dominates", side_effect=AssertionError),
        ):
            report = check._check(self.orders, self.reps)
        self.assertEqual(report["directed_pairs"], 22201)
        self.assertEqual(report["feasible"], 21959)
        self.assertEqual(report["pareto_efficient_deals"], 21959)
        self.assertEqual(report["necessary_walks"], 242)
        self.assertEqual(report["deals_by_final_turn"][-1], 52)
        self.assertEqual(report["walks_by_final_turn"][-1], 52)

    def test_raw_subset_uses_last_turn(self):
        # The left opener can only offer d. The right owner tries a, b and c first.
        left, right = (0, 0, 0, 5), (5, 5, 5, 3)
        report = check._check([left, right], self.reps)
        self.assertEqual(report["pareto_efficient_deals"], 4)
        self.assertGreater(report["deals_by_final_turn"][-1], 0)

    def test_reject_cardinal_policy_and_forbidden_actions(self):
        def cardinal(view):
            return {"kind": "walk"} if view["options"][0]["utility"] == 5 else check_move

        check_move = {"kind": "offer", "option": "a"}
        with (
            patch.object(check, "recall", cardinal),
            self.assertRaisesRegex(ValueError, "ordinal reduction"),
        ):
            check._check([(5, 0, 0, 0)], self.reps)
        for move in (check_move, {"kind": "accept"}, {"kind": "skip"}):
            with (
                patch.object(check, "recall", return_value=move),
                self.assertRaisesRegex(ValueError, "Invalid or unauthorized"),
            ):
                check._check([(0, 1, 0, 0)], self.reps)

    def test_reject_dominated_agreement_missed_deal_and_timeout(self):
        low = {"kind": "offer", "option": "a"}
        for decisions, expected in (
            ([low, {"kind": "accept"}], "Dominated"),
            ([{"kind": "walk"}], "Missed agreement"),
            ([low] * 8, "Deadline exceeded"),
        ):
            with (
                patch.object(check, "recall", side_effect=decisions),
                self.assertRaisesRegex(ValueError, expected),
            ):
                check._check([(1, 2, 0, 0)], self.reps)
