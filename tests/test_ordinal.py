import json
import unittest
from collections import Counter
from itertools import product
from unittest.mock import patch

from pactloop import ordinal as o
from pactloop.engine import negotiate, view
from pactloop.policies import bargain


def play(left, right, policy):
    return negotiate(o._case(left, right), "initial", 0, (policy, policy), [])


class OrdinalTests(unittest.TestCase):
    def test_dense_orders_cover_every_rating_and_tie(self):
        expected = set()
        for raw in product(range(6), repeat=4):
            if not any(raw):
                continue
            ranks = o.dense(raw)
            expected.add(ranks)
            self.assertEqual(o.dense(ranks), ranks)
            for i, j in product(range(4), repeat=2):
                self.assertEqual(raw[i] == 0, ranks[i] == 0)
                self.assertEqual(raw[i] <= raw[j], ranks[i] <= ranks[j])
        self.assertEqual(o.profiles(), sorted(expected))
        self.assertEqual(len(expected), 149)
        self.assertEqual(
            Counter(sum(bool(x) for x in p) for p in expected), {1: 4, 2: 18, 3: 52, 4: 75}
        )
        self.assertEqual(o.dense((5, 0, 2, 5)), (2, 0, 1, 2))
        for bad in ((0, 0, 0, 0), (2, 0, 0), (0, 1, 2, 6), (True, 2, 0, 1)):
            with self.assertRaises(ValueError):
                o.dense(bad)

    def test_rescue_and_last_turn(self):
        left = (1, 0, 0, 0)
        right = (1, 4, 3, 2)
        failed = play(left, right, bargain)
        self.assertEqual(failed["reason"], "walk")
        self.assertTrue(failed["feasible"])
        for peer, last in ((right, "accept"), ((0, 3, 2, 1), "walk")):
            result = play(left, peer, o.recall)
            self.assertTrue(result["resolved"])
            self.assertEqual(len(result["turns"]), 8)
            self.assertEqual(result["turns"][-1]["action"], {"kind": last})

    def test_earlier_compatible_proposal_is_reoffered_before_acceptance(self):
        left, right = (2, 1, 0, 0), (1, 1, 2, 0)
        old = play(left, right, bargain)
        better = play(left, right, o.recall)
        self.assertEqual(old["choice"], "b")
        self.assertEqual(better["choice"], "a")
        self.assertTrue(o.dominates(better["payoffs"], old["payoffs"]))
        self.assertEqual(
            [t["action"].get("option", t["action"]["kind"]) for t in better["turns"]],
            ["a", "c", "b", "a", "accept"],
        )
        self.assertFalse(o.dominates((2, 2), (2, 2)))
        self.assertFalse(o.dominates((3, 1), (2, 2)))

    def test_first_allowed_skips_forbidden_offer(self):
        result = play((2, 1, 0, 0), (0, 1, 2, 0), o.first_allowed)
        self.assertEqual(result["choice"], "b")
        self.assertEqual(result["turns"][1]["action"], {"kind": "offer", "option": "c"})
        fast = play((1, 1, 0, 0), (1, 2, 0, 0), o.first_allowed)
        self.assertEqual(fast["choice"], "a")
        self.assertEqual(len(fast["turns"]), 2)

    def test_efficient_outcome_can_shift_the_benefit_between_owners(self):
        left, right = (0, 1, 2, 2), (1, 2, 1, 0)
        before = play(left, right, bargain)
        after = play(left, right, o.recall)
        self.assertEqual(before["payoffs"], [1, 2])
        self.assertEqual(after["payoffs"], [2, 1])
        self.assertEqual(o._change(before, after), "tradeoff")

    def test_one_sided_adoption_can_still_fail(self):
        case = o._case((1, 0, 0, 0), (1, 2, 0, 0))
        old_opener = negotiate(case, "initial", 0, (bargain, o.recall), [])
        new_opener = negotiate(case, "initial", 0, (o.recall, bargain), [])
        self.assertEqual(old_opener["reason"], "walk")
        self.assertEqual(new_opener["choice"], "a")

    def test_hidden_values_do_not_enter_decisions(self):
        views = []
        history = [
            {"phase": "initial", "seat": 0, "action": {"kind": "offer", "option": "a"}}
        ]
        for left in ((1, 0, 0, 0), (2, 1, 1, 2)):
            case = o._case(left, (1, 2, 0, 0))
            visible = view(case, "initial", 1, history, pending="a")
            views.append(visible)
            reduced = {
                k: visible[k] for k in ("seat", "phase", "pending", "history", "options")
            }
            self.assertEqual(o.recall(reduced), {"kind": "offer", "option": "b"})
            self.assertEqual(o.first_allowed(reduced), {"kind": "accept"})
        self.assertEqual(views[0], views[1])

    def test_all_recall_pairs_using_separate_pareto_check(self):
        count = 0
        for left, right in product(o.profiles(), repeat=2):
            result = play(left, right, o.recall)
            available = [(a, b) for a, b in zip(left, right, strict=True) if a and b]
            if not available:
                self.assertEqual(result["reason"], "walk")
                continue
            count += 1
            self.assertEqual(result["reason"], "deal")
            x, y = result["payoffs"]
            self.assertIn((x, y), available)
            self.assertFalse(
                any((a > x and b >= y) or (a >= x and b > y) for a, b in available)
            )
        self.assertEqual(count, 21959)

    def test_all_policy_placements_on_small_grid(self):
        types = [(1, 0, 0, 0), (0, 1, 0, 0), (1, 2, 0, 0), (2, 1, 0, 0), (1, 1, 2, 0)]
        result = o._evaluate(types)
        self.assertEqual(result["directed_pairs"], 25)
        self.assertEqual(len(result["matchups"]), 9)
        self.assertEqual(sum(result["self_play_bargain_to_recall"].values()), 25)
        for row in result["matchups"].values():
            self.assertEqual(row["feasible"], 23)
            self.assertEqual(row["necessary_walks"], 2)
            self.assertEqual(row["deals"] + row["avoidable_walks"], 23)
            self.assertEqual(row["walks_after_compatible_offer"], row["avoidable_walks"])
            self.assertLessEqual(row["efficient_deals"], row["deals"])
            self.assertLessEqual(row["both_top"], min(row["top_compatible"]))
        with (
            patch.object(o, "run", return_value=result),
            patch.object(o.Path, "mkdir"),
            patch.object(o.Path, "write_text") as write,
        ):
            o.main(["--out", "example.json"])
        self.assertEqual(json.loads(write.call_args.args[0]), result)
