import json
import unittest
from pathlib import Path

from pactloop import engine, ordinal, response, universal


class UniversalTests(unittest.TestCase):
    def test_preserving_every_deal_can_recover_a_refusal(self):
        # The peer holds firm twice, then accepts the third offer.
        def peer(v):
            if len(v["history"]) < 5:
                return {"kind": "offer", "option": "b"}
            return {"kind": "accept"}

        case = ordinal._case((1, 0, 0, 0), (1, 2, 0, 0))

        def replay(actor):
            return engine.negotiate(case, "initial", 0, (actor, peer), [])

        self.assertEqual(replay(ordinal.recall)["reason"], "walk")
        self.assertEqual(replay(universal.retry)["choice"], "a")
        report = universal.check(universal.retry)
        self.assertTrue(report["preserves_both"])
        self.assertEqual(report["safe_first_differences"], 388)
        frozen = Path(__file__).resolve().parents[1] / "results/universal.json"
        self.assertEqual(
            report, json.loads(frozen.read_text(encoding="utf-8"))["candidates"]["retry"]
        )

    def test_accept_instead_of_counteroffering_can_hurt_the_other_side(self):
        own = (2, 1, 0, 0)
        example = universal.witness(ordinal.first_allowed, own, "b")
        self.assertEqual((example["recall"], example["candidate"]), ("a", "b"))
        self.assertEqual(example["partner_ranks"], [2, 1])

    def test_losing_an_agreement_by_walking_or_countering(self):
        def walk(v):
            return {"kind": "walk"}

        def offer(v):
            return {"kind": "offer", "option": "a"}

        for actor in (walk, offer):
            example = universal.witness(actor, (1, 0, 0, 0), "a")
            self.assertEqual(example["partner_ranks"], [2, 0])
            self.assertFalse(universal.check(actor, [(1, 0, 0, 0)])["preserves_both"])

    def test_a_legal_earlier_offer_cannot_change_even_when_the_owner_is_indifferent(self):
        def second(view):
            return {"kind": "offer", "option": "b"}

        case = universal.witness(second, (1, 1, 0, 0), "")
        self.assertEqual(case["recall"], "a")
        self.assertIsNone(case["candidate"])

    def test_forbidden_probe_is_an_error(self):
        with self.assertRaises(ValueError):
            universal.check(lambda v: {"kind": "offer", "option": "a"}, [(0, 0, 0, 1)])
        with self.assertRaises(ValueError):
            universal.witness(ordinal.recall, (1, 0, 0, 0), "abab")
        self.assertEqual(response.move(ordinal.recall, (1, 0, 0, 0), "abab"), "-")
