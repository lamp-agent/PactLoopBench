import json
import unittest
from pathlib import Path

from examples import guarantees as g
from pactloop import engine, ordinal, response

RESULTS = Path(__file__).resolve().parents[1] / "results"
TWO_OPTIONS = [(0, 1, 0, 0), (1, 0, 0, 0), (1, 1, 0, 0), (1, 2, 0, 0), (2, 1, 0, 0)]


def take_or_leave(view):
    allowed = {o["id"] for o in view["options"] if o["utility"]}
    return {"kind": "accept" if view["pending"] in allowed else "walk"}


class PromisesTests(unittest.TestCase):
    def test_exact_one_decision_optima_separate_the_three_promises(self):
        # A is efficient in world 0 only. B closes everywhere and is efficient
        # in worlds 1 and 2. A walk scores zero, exhausting the possible plans.
        worlds = [(2, 1, 0, 0), (0, 1, 0, 0), (0, 1, 1, 0)]
        pop = response.Population([take_or_leave], worlds)
        for own, winners in (((2, 1, 0, 0), "baa"), ((1, 1, 0, 0), "bba")):
            veto = g.requirements(pop, own, 0)
            search = g.Constrained(pop, own, 8)
            for guard, expected in zip(g.GUARDS, winners, strict=True):
                with self.subTest(own=own, guard=guard):
                    search.blocked = veto[guard]
                    self.assertEqual(search.blocked[response.STOP], 0b001)
                    scores, plan = search.solve(0)
                    self.assertEqual(plan, {"": expected})
                    self.assertEqual(scores[:2], (1, 1) if expected == "a" else (2, 3))

        # Even a single lost deal vetoes the otherwise superior B.
        pop = response.Population([take_or_leave], [(1, 0, 0, 0), *worlds[1:]])
        own = (1, 1, 0, 0)
        search = g.Constrained(pop, own, 8)
        search.blocked = g.requirements(pop, own, 0)["deals"]
        self.assertEqual(search.solve(0)[1], {"": "a"})

    def test_timeout_cannot_hide_a_lost_deal(self):
        def insist(view):
            return {"kind": "offer", "option": "a" if view["seat"] == 0 else "b"}

        for seat in (0, 1):
            counts, witness = g.changes(insist, insist, seat, [(1, 1, 0, 0)])
            self.assertEqual(witness["candidate"], "abababab")
            for key in ("lost_deal", "owner_worse", "peer_worse", "either_worse"):
                self.assertEqual(counts[key], 1)

    def test_absolute_seat_zero_can_be_the_responder(self):
        peer = ordinal.first_allowed
        plans, _ = g.fit([peer], TWO_OPTIONS)
        policy = response.response(plans["deals"])
        own, other = (2, 1, 0, 0), (0, 1, 0, 0)
        # Using the opener table at seat zero would miss this prefix and
        # fall back to recall. That would lose the only possible agreement.
        self.assertEqual(g.replay(ordinal.recall, 1, own, other, peer), "ba-")
        self.assertEqual(g.replay(policy, 1, own, other, peer), "b+")
        game = engine.negotiate(ordinal._case(own, other), "initial", 1, (policy, peer), [])
        self.assertEqual(game["choice"], "b")
        self.assertEqual(len(game["turns"]), 2)

    def test_known_prefix_can_hide_a_different_partner(self):
        types = TWO_OPTIONS
        plans, predicted = g.fit([ordinal.first_allowed], iter(types))
        policy = response.response(plans["both"])
        dev = g.audit({"eager": ordinal.first_allowed}, {"both": policy}, types)["both"]
        self.assertEqual(tuple(dev["vector"]), predicted["both"])
        self.assertEqual(dev["totals"]["either_worse"], 0)
        # With an eager partner, a counteroffer rules out the first proposal.
        # With recall, the same history can still allow a deal on b.
        self.assertEqual(plans["both"][types[0], 0]["ba"], response.STOP)
        counts, example = g.changes(policy, ordinal.recall, 0, types)
        self.assertEqual(counts["lost_deal"], 2)
        self.assertEqual(counts["either_worse"], 2)
        self.assertEqual((example["recall"], example["candidate"]), ("bab+", "ba-"))

    def test_published_deltas_reconcile_with_independent_cross_play(self):
        audit = json.loads((RESULTS / "guarantees.json").read_text(encoding="utf-8"))
        cross = json.loads((RESULTS / "strangers.json").read_text(encoding="utf-8"))
        self.assertEqual(
            audit["policy_sha256"]["transfer"], cross["development"]["refit_sha256"]
        )
        for pool in ("development", "guests"):
            baseline = cross[pool]["scores"]["recall"]
            for row in audit[pool].values():
                totals = row["totals"]
                self.assertEqual(
                    row["vector"][0] - baseline["efficient"],
                    totals["gained_efficient"] - totals["lost_efficient"],
                )
                self.assertEqual(
                    row["vector"][1] - baseline["deals"],
                    totals["recovered_deal"] - totals["lost_deal"],
                )
        for guard, metric in zip(
            g.GUARDS, ("lost_deal", "owner_worse", "either_worse"), strict=True
        ):
            self.assertEqual(audit["development"][guard]["totals"][metric], 0)
        self.assertEqual(audit["guests"]["principal"]["totals"]["owner_worse"], 42)
        self.assertEqual(audit["guests"]["both"]["totals"]["either_worse"], 461)
