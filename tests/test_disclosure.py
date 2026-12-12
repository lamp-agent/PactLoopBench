import json
import unittest
from collections import Counter
from math import log2
from unittest.mock import patch

from pactloop import certificate, disclosure, ordinal
from pactloop.data import digest


class DisclosureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.calls = Counter()

        def counted(view):
            cls.calls[view["seat"]] += 1
            return ordinal.recall(view)

        cls.matrix = disclosure.table([counted, counted])
        cls.report = disclosure.audit_table(cls.matrix)

    def test_actual_calls_turns_and_certificate(self):
        r = self.report
        self.assertEqual((r["types"], r["ordered_pairs"], r["deals"]), (149, 22201, 21959))
        self.assertEqual(r["first"], 0)
        self.assertEqual(r["distinct_decisions"], [1528, 2580])
        self.assertEqual(r["turns"]["sum"], sum(self.calls.values()))
        self.assertGreater(self.calls[0], r["distinct_decisions"][0])
        self.assertGreater(self.calls[1], r["distinct_decisions"][1])
        self.assertEqual(
            r["turns"]["histogram"],
            {
                "2": 7599,
                "3": 6010,
                "4": 3100,
                "5": 3844,
                "6": 1332,
                "7": 212,
                "8": 104,
            },
        )
        self.assertEqual(r["offer_turns"], 52955)
        self.assertEqual(r["table_sha256"], digest(self.matrix))
        rows = [
            "".join(t[-2] if t.endswith("+") else "-" for t in row) for row in self.matrix
        ]
        self.assertEqual(r["choice_sha256"], digest(rows))
        self.assertEqual(r["upper"], certificate.Domain().upper(rows))
        self.assertEqual(r["upper"]["upper_bound"], 4032)
        self.assertEqual(r["upper"]["by_seat"], [2796, 1236])

    def test_posterior_histograms_preserve_pair_weights_and_direction(self):
        for role, prior_sum, post_sum, unique, extra in (
            ("opener", 1318997, 678973, 298, 1.192104095099),
            ("responder", 1576977, 479493, 520, 1.986426909804),
        ):
            seat = self.report[role]
            self.assertEqual(seat["result"]["candidate_sum"], prior_sum)
            self.assertEqual(seat["transcript"]["candidate_sum"], post_sum)
            self.assertEqual(seat["result"]["identified"], {"hits": 104, "n": 22201})
            self.assertEqual(seat["transcript"]["identified"], {"hits": unique, "n": 22201})
            self.assertEqual(seat["newly_identified"]["hits"], unique - 104)
            self.assertAlmostEqual(seat["extra_bits"], extra)
            for name in ("result", "transcript"):
                group = seat[name]
                histogram = group["candidate_histogram"]
                self.assertEqual(sum(histogram.values()), 22201)
                self.assertTrue(all(count % int(n) == 0 for n, count in histogram.items()))
                self.assertAlmostEqual(
                    group["mean_candidates"], group["candidate_sum"] / 22201
                )
                entropy = sum(
                    log2(int(n)) * count / 22201 for n, count in histogram.items()
                )
                self.assertAlmostEqual(group["entropy_bits"], entropy)
                self.assertAlmostEqual(group["disclosed_bits"], log2(149) - entropy)
            self.assertAlmostEqual(
                seat["transcript"]["disclosed_bits"],
                seat["result"]["disclosed_bits"] + seat["extra_bits"],
            )

    def test_small_hand_counted_partition(self):
        rows = ["aaa", "bbb", "ccc"]
        matrix = [["a+", "a+", "ba+"], ["b+"] * 3, ["c+"] * 3]
        info = disclosure._information(rows, matrix)
        self.assertEqual(info["result"]["candidate_histogram"], {"3": 9})
        self.assertEqual(
            info["transcript"]["candidate_histogram"], {"1": 1, "2": 2, "3": 6}
        )
        self.assertAlmostEqual(info["extra_bits"], (3 * log2(3) - 2) / 9)
        self.assertEqual(info["narrowed"], {"hits": 3, "n": 9})
        self.assertEqual(info["newly_identified"], {"hits": 1, "n": 9})

    def test_public_table_defines_two_local_policies(self):
        # Reconstruct both agents without any reference to the paired private type.
        rules = {}
        for i, row in enumerate(self.matrix):
            for j, trace in enumerate(row):
                for k, move in enumerate(trace):
                    key = (k % 2, (i, j)[k % 2], trace[:k])
                    self.assertEqual(rules.setdefault(key, move), move)
        index = {v: i for i, v in enumerate(ordinal.profiles())}

        def replay(view):
            own = index[tuple(o["utility"] for o in view["options"])]
            prefix = "".join(t["action"]["option"] for t in view["history"])
            token = rules[view["seat"], own, prefix]
            if token in "+-":
                return {"kind": "accept" if token == "+" else "walk"}
            return {"kind": "offer", "option": token}

        self.assertEqual(disclosure.verify(self.report, (replay, replay)), self.report)

    def test_offline_replay_without_callbacks_and_score_drift(self):
        record = json.loads(json.dumps(self.report))
        matrix = json.loads(json.dumps(self.matrix))
        with patch.object(
            disclosure.engine, "negotiate", side_effect=AssertionError("callback")
        ):
            self.assertEqual(disclosure.verify_table(record, matrix), record)
            record["opener"]["extra_bits"] = 0.0
            with self.assertRaisesRegex(ValueError, "differs"):
                disclosure.verify_table(record, matrix)

    def test_same_terminal_choice_does_not_excuse_hidden_branching(self):
        domain = certificate.Domain()
        # Two labels for one public decision even though both paths settle on d.
        self.assertEqual(self.matrix[0][0], "d+")
        matrix = [row.copy() for row in self.matrix]
        matrix[0][0] = "dd+"
        with self.assertRaisesRegex(ValueError, "Inconsistent action for seat 1"):
            disclosure._validate(matrix, domain)
        matrix[0][0] = "d+"
        self.assertEqual(matrix[-1][-1], "a+")
        matrix[-1][-1] = "ba+"
        with self.assertRaisesRegex(ValueError, "Inconsistent action for seat 0"):
            disclosure._validate(matrix, domain)

    def test_invalid_table_and_unlicensed_move_before_valid_deal(self):
        domain = certificate.Domain()
        matrix = [row.copy() for row in self.matrix]
        with self.assertRaises(ValueError):
            disclosure._validate(matrix[:-1], domain)
        for token in ("", "d", "?+", "d" * 8 + "+", "+", "ad+", "da+"):
            matrix[0][0] = token
            with self.subTest(token=token), self.assertRaises(ValueError):
                disclosure._validate(matrix, domain)
        matrix[0][0] = "d+"
        matrix[0][1] = "d+"
        with self.assertRaisesRegex(ValueError, "Unauthorized"):
            disclosure._validate(matrix, domain)
        with self.assertRaisesRegex(ValueError, "Pareto"):
            disclosure._validate([["-"] * 149 for _ in range(149)], domain)

    def test_bad_callbacks_and_dominated_agreements(self):
        for kind, action in (
            ("invalid", {"kind": "accept"}),
            ("unauthorized", {"kind": "offer", "option": "a"}),
            ("timeout", {"kind": "offer", "option": "d"}),
        ):

            def fixed(_, move=action):
                return move

            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, kind):
                disclosure.audit((fixed, fixed))
        with self.assertRaisesRegex(ValueError, "Pareto"):
            disclosure.audit((ordinal.first_allowed, ordinal.first_allowed))
