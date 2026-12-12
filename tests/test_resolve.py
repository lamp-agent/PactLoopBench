import json
import unittest
from pathlib import Path

from pactloop import certificate, ordinal
from pactloop.engine import negotiate, view
from pactloop.resolve import resolve


def play(left, right, policy=resolve):
    return negotiate(ordinal._case(left, right), "initial", 0, (policy, policy), [])


def trace(result):
    return "".join(t["action"].get("option", t["action"]["kind"]) for t in result["turns"])


class ResolveTests(unittest.TestCase):
    def test_omission_can_stop_or_start_paying(self):
        def choices(left, right):
            return [
                play(left, right, policy)["choice"] for policy in (ordinal.recall, resolve)
            ]

        # The opener omits d. Under recall this improves their true rank from 1 to 2.
        self.assertEqual(choices((2, 0, 2, 1), (1, 3, 1, 2)), ["d", "a"])
        self.assertEqual(choices((1, 0, 1, 0), (1, 3, 1, 2)), ["a", "a"])
        # The responder omits c. Only resolve improves their true rank from 1 to 3.
        self.assertEqual(choices((2, 1, 2, 1), (0, 3, 1, 2)), ["b", "c"])
        self.assertEqual(choices((2, 1, 2, 1), (0, 2, 0, 1)), ["b", "b"])

    def test_both_signals_and_last_turn_fallback(self):
        for left, right, expected in (
            ((2, 0, 2, 1), (0, 3, 1, 2), "abcdacaccept"),
            ((3, 1, 2, 1), (1, 3, 0, 2), "abcdcaaccept"),
            ((3, 1, 2, 0), (1, 3, 0, 2), "abcdcabaccept"),
            ((2, 0, 1, 0), (0, 2, 1, 2), "abcdadcaccept"),
            ((2, 0, 1, 0), (0, 1, 0, 1), "abcdabawalk"),
        ):
            with self.subTest(left=left, right=right):
                result = play(left, right)
                self.assertTrue(result["resolved"])
                self.assertEqual(trace(result), expected)

    def test_phase_reset_and_opener_reversal(self):
        case = ordinal._case((2, 0, 2, 1), (0, 3, 1, 2))
        prior = negotiate(case, "initial", 0, (resolve, resolve), [])["turns"]
        case["disruption"] = "Revised permissions"
        case["owners"][1]["revised"] = (5, 2, 4, 0)
        case["owners"][0]["revised"] = (1, 5, 0, 3)
        revised = negotiate(case, "revised", 1, (resolve, resolve), prior)
        self.assertEqual(trace(revised), "abcdcabaccept")

    def test_peer_repetition_cannot_grant_permission(self):
        # Against a peer who repeats c on turn seven, c is still forbidden.
        case = ordinal._case((2, 0, 1, 0), (0, 2, 0, 1))
        history = [
            {"phase": "initial", "seat": i % 2, "action": {"kind": "offer", "option": k}}
            for i, k in enumerate("abcdabc")
        ]
        local = view(case, "initial", 1, history, pending="c")
        self.assertEqual(resolve(local), {"kind": "walk"})

    def test_full_domain_matches_both_bounds_with_asymmetric_seats(self):
        rows = []
        branches = changed = 0
        types = ordinal.profiles()
        for left in types:
            row = []
            for right in types:
                result = play(left, right)
                self.assertTrue(result["resolved"])
                row.append(result["choice"] or "-")
                moves = result["turns"]
                if len(moves) >= 5 and len({t["action"]["option"] for t in moves[:4]}) == 4:
                    branches += 1
                    changed += (
                        result["choice"] != play(left, right, ordinal.recall)["choice"]
                    )
            rows.append("".join(row))

        path = (
            Path(__file__).resolve().parents[1] / "results" / "optimal" / "conflicts.json"
        )
        proof = certificate.Domain().verify(
            rows, json.loads(path.read_text(encoding="utf-8"))
        )
        self.assertEqual((branches, changed), (2268, 420))
        self.assertEqual(proof["feasible"], 21959)
        self.assertEqual(proof["single_omissions"], 146616)
        self.assertEqual(proof["lower_bound"], 3768)
        self.assertEqual(proof["upper_bound"], 3768)
        self.assertEqual(proof["profitable_omissions"], 3768)
        self.assertEqual(proof["by_seat"], [2676, 1092])
        self.assertEqual(proof["both_seats"], 0)
        self.assertFalse(proof["seat_symmetric"])
