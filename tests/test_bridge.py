import unittest
from itertools import product

from pactloop import engine, ordinal
from pactloop.bridge import bridge
from pactloop.policies import bargain
from pactloop.resolve import resolve


def decide(ranks, offers, phase="initial", prior=()):
    # Omit all fields unrelated to the mandate or public proposals.
    history = list(prior)
    for i, key in enumerate(offers):
        move = {"kind": "offer", "option": key}
        history.append({"phase": phase, "seat": i % 2, "action": move})
    return bridge(
        {
            "phase": phase,
            "seat": len(offers) % 2,
            "pending": offers[-1] if offers else None,
            "options": [
                {"id": k, "utility": v} for k, v in zip("abcd", ranks, strict=True)
            ],
            "history": history,
        }
    )


def play(left, right, peer, first=0):
    case = ordinal._case(left, right)
    return engine.negotiate(case, "initial", first, (bridge, peer), [])


class BridgeTests(unittest.TestCase):
    def test_order_evidence_and_repetitions(self):
        # b, c, d could all tie for the peer. The order c, b breaks such a tie.
        self.assertEqual(decide((4, 2, 0, 3), "bac"), {"kind": "offer", "option": "d"})
        self.assertEqual(decide((4, 0, 2, 3), "cab"), {"kind": "offer", "option": "c"})
        self.assertEqual(decide((4, 2, 0, 3), "bab"), {"kind": "offer", "option": "d"})

    def test_one_restatement_before_conceding(self):
        self.assertEqual(decide((2, 0, 0, 1), "ab"), {"kind": "offer", "option": "a"})
        self.assertEqual(decide((2, 0, 0, 1), "abab"), {"kind": "offer", "option": "d"})
        result = play((2, 0, 0, 1), (1, 2, 0, 1), bargain)
        self.assertEqual(result["payoffs"], [2, 1])
        self.assertEqual(len(result["turns"]), 4)

    def test_final_action_and_phase_reset(self):
        self.assertEqual(decide((2, 0, 0, 1), "bcbcbcd"), {"kind": "accept"})
        self.assertEqual(decide((2, 0, 0, 1), "bcbcbcb"), {"kind": "walk"})
        self.assertEqual(decide((0, 0, 0, 0), ""), {"kind": "walk"})
        previous = play((2, 0, 0, 1), (1, 2, 0, 1), bargain)["turns"]
        self.assertEqual(
            decide((0, 0, 3, 1), "", "revised", previous), {"kind": "offer", "option": "c"}
        )

    def test_cross_protocol_examples_include_failures(self):
        peer = ordinal.first_allowed
        recovered = play((0, 0, 2, 1), (0, 0, 0, 1), peer, first=1)
        self.assertEqual(recovered["choice"], "d")
        dominated = play((1, 1, 0, 0), (1, 2, 0, 0), peer)
        self.assertTrue(ordinal.dominates((1, 2), dominated["payoffs"]))
        missed = play((0, 1, 2, 2), (0, 1, 0, 0), peer)
        self.assertTrue(missed["feasible"])
        self.assertEqual(missed["reason"], "walk")

    def test_complete_development_panel_and_self_play(self):
        types = ordinal.profiles()
        for peer, expected in (
            (bridge, [(21959, 0)]),
            (ordinal.recall, [(21959, 0), (21959, 0)]),
            (ordinal.first_allowed, [(19733, 123), (20987, 268)]),
            (bargain, [(21580, 123), (21638, 268)]),
            (resolve, [(21959, 0), (21959, 0)]),
        ):
            for first, target in enumerate(expected):
                with self.subTest(peer=peer.__name__, first=first):
                    efficient = missed = exits = 0
                    for left, right in product(types, repeat=2):
                        result = play(left, right, peer, first)
                        self.assertIn(result["reason"], ("deal", "walk"))
                        if not result["feasible"]:
                            self.assertEqual(result["reason"], "walk")
                            exits += 1
                        elif result["reason"] == "walk":
                            missed += 1
                        else:
                            efficient += not any(
                                ordinal.dominates(pair, result["payoffs"])
                                for pair in zip(left, right, strict=True)
                                if all(pair)
                            )
                    self.assertEqual(exits, 242)
                    self.assertEqual((efficient, missed), target)
