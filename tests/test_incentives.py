import io
import json
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from itertools import product
from unittest.mock import patch

from pactloop import incentives as audit
from pactloop import ordinal
from pactloop.data import IDS
from pactloop.engine import negotiate


class IncentiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = audit.run()

    def test_all_legal_omissions_preserve_every_remaining_comparison(self):
        profiles = set(ordinal.profiles())
        count = 0
        for v in profiles:
            permitted = {i for i, x in enumerate(v) if x > 0}
            for i, k in enumerate(IDS):
                if i not in permitted or len(permitted) == 1:
                    with self.assertRaises(ValueError):
                        audit.hide(v, k)
                    continue
                count += 1
                masked = audit.hide(v, k)
                self.assertIn(masked, profiles)
                self.assertEqual({j for j, x in enumerate(masked) if x}, permitted - {i})
                for a, b in product(permitted - {i}, repeat=2):
                    self.assertEqual(v[a] <= v[b], masked[a] <= masked[b])
        self.assertEqual(count, 492)

    def test_pair_and_trial_denominators(self):
        r = self.report
        self.assertEqual(
            (r["types"], r["directed_pairs"], r["truthful_deals"]), (149, 22201, 21959)
        )
        for role, gains, loss_pairs, loss_trials, harm, room, untied in (
            ("opener", 2796, 14372, 16424, 12608, 5974, 756),
            ("responder", 1236, 15554, 16904, 11456, 3352, 360),
        ):
            side = r[role]
            for unit, n, loss in (
                ("eligible_pairs", 145 * 149, loss_pairs),
                ("single_omissions", 492 * 149, loss_trials),
            ):
                row = side[unit]
                for event in (
                    "strict_gain",
                    "gain_and_partner_harmed",
                    "gain_hiding_truthful_choice",
                ):
                    self.assertEqual(row[event], {"hits": gains, "n": n})
                self.assertEqual(row["lost_deal"], {"hits": 1644, "n": n})
                self.assertEqual(row["partner_harmed"], {"hits": harm, "n": n})
                self.assertEqual(row["strict_loss"], {"hits": loss, "n": n})
            self.assertEqual(side["no_profitable_omission"]["hits"], 21605 - gains)
            self.assertEqual(side["gain_given_truthful_deal"], {"hits": gains, "n": 21463})
            self.assertEqual(
                side["gain_given_multiple_joint_options"], {"hits": gains, "n": 19819}
            )
            self.assertEqual(
                side["gain_given_better_joint_option"], {"hits": gains, "n": room}
            )
            self.assertEqual(side["gain_without_ties"], {"hits": untied, "n": 3840})
        self.assertEqual(r["joint"]["either_can_gain"], {"hits": 4032, "n": 22201 - 4 * 4})
        self.assertEqual(r["joint"]["both_can_gain_separately"]["hits"], 0)
        self.assertEqual(r["joint"]["neither_can_gain"]["hits"], 18153)

    def test_examples_match_direct_uncollapsed_reports(self):
        for seat, role in enumerate(("opener", "responder")):
            examples = self.report[role]["examples"]
            good = examples["gain"]
            bad = examples["same_omission_loses_deal"]
            self.assertEqual(good["truth"][seat], bad["truth"][seat])
            self.assertEqual(good["hidden"], bad["hidden"])
            for w in (good, bad):
                truth = w["truth"]
                self.assertEqual(audit.witness(truth, seat, w["hidden"]), w)
                for label in ("truthful", "with_omission"):
                    pair = deepcopy(truth)
                    if label == "with_omission":
                        pair[seat][IDS.index(w["hidden"])] = 0
                    game = negotiate(
                        ordinal._case(*pair), "initial", 0, (ordinal.recall,) * 2, []
                    )
                    self.assertEqual(game["choice"], w[label]["choice"])
                    self.assertEqual(game["payoffs"], w[label]["true_ranks"])
                    moves = [t["action"] for t in game["turns"]]
                    actions = [
                        "offer:" + a["option"] if "option" in a else a["kind"]
                        for a in moves
                    ]
                    self.assertEqual(actions, w[label]["actions"])
            before = good["truthful"]["true_ranks"]
            after = good["with_omission"]["true_ranks"]
            self.assertGreater(after[seat], before[seat])
            self.assertLess(after[1 - seat], before[1 - seat])
            self.assertIsNotNone(bad["truthful"]["choice"])
            self.assertIsNone(bad["with_omission"]["choice"])
            self.assertEqual(bad["with_omission"]["true_ranks"], [0, 0])

    def test_true_ranks_survive_redensification(self):
        w = audit.witness([(0, 0, 1, 2), (0, 0, 2, 1)], 0, "c")
        self.assertEqual(w["truthful"]["true_ranks"], [1, 2])
        self.assertEqual(w["reported_profile"], [0, 0, 0, 1])
        self.assertEqual(w["with_omission"]["true_ranks"], [2, 1])
        for role, n in (("opener", 1704), ("responder", 804)):
            self.assertEqual(
                self.report[role]["gains_missed_if_using_reported_ranks"]["hits"], n
            )

    def test_no_fixed_omission_is_safe_against_all_other_types(self):
        for role, count in (("opener", 168), ("responder", 108)):
            fixed = self.report[role]["fixed_omissions"]
            self.assertEqual(fixed["ever_gain"], {"hits": count, "n": 492})
            self.assertEqual(fixed["ever_lose_deal"], {"hits": 492, "n": 492})
            self.assertEqual(fixed["sometimes_better_never_worse"], {"hits": 0, "n": 492})

    def test_invalid_witness_and_domain_drift(self):
        pair = [(1, 2, 0, 0), (2, 1, 0, 0)]
        for seat, key in ((True, "a"), (2, "a"), (1, "z"), (0, "d")):
            with self.assertRaises(ValueError):
                audit.witness(pair, seat, key)
        with self.assertRaises(ValueError):
            audit.witness([(0, 0, 0, 2), pair[0]], 0, "d")
        with (
            patch.object(ordinal, "profiles", return_value=[pair[0]] * 149),
            self.assertRaises(ValueError),
        ):
            audit.run()
        with (
            patch.object(audit, "negotiate", return_value={"reason": "timeout"}),
            self.assertRaises(ValueError),
        ):
            audit.witness(pair, 0, "a")

    def test_full_replay_and_reject_tampering(self):
        record = json.loads(json.dumps(self.report))
        self.assertEqual(audit.verify(record), self.report)
        with patch.object(audit, "run", return_value=self.report):
            for key, value in (("choices_sha256", "0" * 64), ("joint", {}), ("unknown", 0)):
                with self.assertRaises(ValueError):
                    audit.verify(dict(record, **{key: value}))
            record["opener"]["examples"]["gain"]["truthful"]["actions"].pop()
            with self.assertRaises(ValueError):
                audit.verify(record)

    def test_cli_stdout_without_files(self):
        with (
            patch.object(audit, "run", return_value=self.report),
            redirect_stdout(io.StringIO()) as output,
        ):
            audit.main([])
        self.assertEqual(json.loads(output.getvalue()), self.report)
