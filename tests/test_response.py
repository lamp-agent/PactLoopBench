import unittest
from itertools import product

from examples import strangers
from pactloop import engine, ordinal, response

TYPES = [(1, 1, 0, 0), (1, 2, 0, 0), (2, 1, 0, 0)]


class ResponseTests(unittest.TestCase):
    def test_anonymous_pool_can_require_a_compromise(self):
        # At horizon two a peer may accept just one of two equally good labels.
        def only(k):
            return lambda v: {"kind": "accept" if v["pending"] == k else "walk"}

        peers = [only("a"), only("b")]
        t = TYPES[:1]
        plan, points = response.compile_response(peers, t, horizon=2)
        self.assertEqual(points[0], (1, 1, 1, 1, -4))
        self.assertEqual(plan[t[0], 0][""], "a")
        identified = [
            response.compile_response([peer], t, horizon=2)[1][0] for peer in peers
        ]
        self.assertEqual(response.add(identified), (2, 2, 2, 2, -4))

    def test_hidden_rank_has_a_cost_even_with_known_policy(self):
        # An immediate acceptance prevents any later disambiguation.
        pop = response.Population([ordinal.first_allowed], TYPES)
        score, plan = response.Search(pop, TYPES[0], 8).solve(0)
        self.assertEqual(score, (2, 3, 3, 2, -6))
        self.assertEqual(plan, {"": "a"})

    def test_table_and_engine_agree_under_absolute_seat_swap(self):
        peers = [ordinal.first_allowed, ordinal.recall]
        plans, scores = response.compile_response(peers, TYPES)

        def fail(view):
            self.fail("Unexpected fallback")

        actor = response.response(plans, fail)
        for seat in range(2):
            actual = []
            for peer in peers:
                row, _ = strangers.play(actor, peer, seat, TYPES, True)
                actual.append(strangers.vector(row))
                for own, other in product(TYPES, repeat=2):
                    left = engine.negotiate(
                        ordinal._case(own, other), "initial", seat, (actor, peer), []
                    )
                    right = engine.negotiate(
                        ordinal._case(other, own), "initial", 1 - seat, (peer, actor), []
                    )
                    self.assertEqual(left["choice"], right["choice"])
                    self.assertEqual(
                        [t["action"] for t in left["turns"]],
                        [t["action"] for t in right["turns"]],
                    )
            self.assertEqual(response.add(actual), scores[seat])

    def test_table_uses_only_the_ranking_and_history(self):
        decision = response.response({(TYPES[0], 1): {"a": "b"}})
        view = response.local_view((5, 5, 0, 0), "a")
        view.update(partner="unknown", seat=0)
        self.assertEqual(decision(view), {"kind": "offer", "option": "b"})
        self.assertEqual(decision(response.local_view(TYPES[0], "b")), {"kind": "accept"})

    def test_horizon_and_illegal_simulated_actors(self):
        for horizon in (0, engine.MAX_TURNS + 1):
            with self.assertRaises(ValueError):
                response.compile_response([ordinal.recall], TYPES, horizon)
        for action in (
            {"kind": "accept"},
            {"kind": "offer", "option": "c"},
            {"kind": "unknown"},
        ):
            with self.assertRaises(ValueError):
                response.move(lambda v, a=action: a, TYPES[0], "")
        with self.assertRaises(ValueError):
            response.compile_response([], TYPES)
