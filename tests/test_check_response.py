import unittest

from examples import check_response as check


def _fixed(view, label):
    if view["pending"] is None:
        return {"kind": "offer", "option": label}
    return {"kind": "accept" if view["pending"] == label else "walk"}


def choose_a(view):
    return _fixed(view, "a")


def choose_b(view):
    return _fixed(view, "b")


class ResponseCheckTests(unittest.TestCase):
    def test_hidden_choice_and_public_signal(self):
        # Both options tie. A hidden identity forces a single opening offer.
        types = [(1, 1, 0, 0)]
        peers = [choose_b, choose_a]
        _, shared = check.compute(peers, types)
        self.assertEqual(shared["choose_a"]["opener"]["efficient"], 1)
        self.assertEqual(shared["choose_b"]["opener"]["efficient"], 0)
        for p in peers:
            # Seeing the partner's opening offer reveals which option works.
            self.assertEqual(shared[p.__name__]["responder"]["efficient"], 1)
            _, known = check.compute([p], types)
            self.assertEqual(known[p.__name__]["opener"]["efficient"], 1)
            self.assertEqual(known[p.__name__]["opener"]["actions"], 2)

    def test_frontier_ties_and_dominated_outcome(self):
        rewards = check._rewards((3, 3, 2, 1), (1, 1, 1, 2))
        vectors = [
            tuple(check._counts(r, 1)[key] for key in check.FIELDS[:4]) for r in rewards
        ]
        self.assertEqual(vectors, [(1, 1, 1, 0), (1, 1, 1, 0), (0, 1, 0, 0), (1, 1, 0, 1)])

    def test_disjoint_permissions_and_early_exit(self):
        _, rows = check.compute([check.bargain], [(1, 0, 0, 0), (0, 1, 0, 0)])
        self.assertEqual(rows["bargain"]["opener"]["deals"], 2)
        self.assertEqual(rows["bargain"]["responder"]["deals"], 2)
        self.assertEqual(rows["bargain"]["opener"]["actions"], 10)
        self.assertEqual(rows["bargain"]["responder"]["actions"], 8)

    def test_forbidden_offer_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Illegal partner action"):
            check.compute([choose_b], [(1, 0, 0, 0)])

    def test_unexpected_guest_commitment_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "guest commitment"):
            check.verify({"protocol": "pactloop/strangers-1", "guest_code_sha256": "wrong"})
