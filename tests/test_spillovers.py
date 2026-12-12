import unittest
from copy import deepcopy
from unittest.mock import patch

from pactloop import reopen, spillovers


class Welfare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = reopen.run()
        cls.report = spillovers.analyze(cls.record)

    def test_possible_before_and_after(self):
        fallback = self.report["fallback"]["all"]
        self.assertEqual(fallback["deals_on_both_sides"], 192)
        self.assertEqual(fallback["unchanged_checks"], 192)
        self.assertEqual(fallback["owner_loses"]["pairs"], dict(hits=26, n=192))
        self.assertEqual(fallback["peer_loses"]["pairs"], dict(hits=26, n=192))
        self.assertEqual(fallback["owner_loses"]["stories_affected"], 13)
        self.assertEqual(fallback["both_gain"]["hits"], 40)
        self.assertEqual(fallback["both_unchanged"]["hits"], 100)
        simple = self.report["fallback"]["responder_granted_push"]
        self.assertEqual(simple["owner_loses"]["pairs"], dict(hits=13, n=48))
        self.assertEqual(simple["owner_loses"]["stories_affected"], 13)
        self.assertEqual(simple, self.report["fallback"]["responder_granted_pull"])
        self.assertEqual(self.report["split"]["all"]["both_gain"], dict(hits=192, n=192))

    def test_opening_order_and_peer_effect(self):
        groups = self.report["fallback"]["by_initiative"]
        self.assertEqual(groups["first"]["owner_loses"]["pairs"]["hits"], 0)
        self.assertEqual(groups["second"]["owner_loses"]["pairs"]["hits"], 26)
        example = next(
            r
            for r in spillovers.differences(self.record)
            if r["case"] == "recipe_index"
            and r["frame"] == "fallback"
            and r["mode"] == "push"
            and r["opener"] == 0
            and r["changed_seat"] == 1
        )
        self.assertEqual((example["owner_net"], example["peer_net"]), (-1, 1))
        self.assertEqual((example["before_choice"], example["after_choice"]), ("C", "B"))

    def test_unequal_authorizations_must_be_replayed(self):
        r = deepcopy(self.record)
        r["games"][0]["net"] = [8, 9]
        with self.assertRaises(ValueError):
            spillovers.analyze(r)

    def test_no_selection_on_observed_deals(self):
        r = reopen.run("exit", "pause", cases=["recipe_index"])
        with patch("pactloop.reopen.resolve", side_effect=AssertionError):
            s = spillovers.analyze(r)["fallback"]["all"]
        self.assertEqual(s["pairs"], 8)
        self.assertEqual(s["deals_on_both_sides"], 0)
        self.assertEqual(s["owner_loses"]["stories"], 1)
