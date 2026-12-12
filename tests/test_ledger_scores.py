import unittest

from pactloop import ledger, ledger_scores


class LedgerScores(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.truth = [ledger.targets(ep) for ep in ledger.episodes()]

    def test_single_layout_scores_and_omission_strata(self):
        omitted = ledger.evaluate("partner")
        perfect = [self.truth, self.truth]
        result = ledger_scores.compare([omitted, self.truth], perfect)
        log = result["log"]
        for tape, actual in zip((omitted, self.truth), log["layouts"], strict=True):
            expected = ledger.score(tape)
            del expected["by_family"]
            self.assertEqual(actual, expected)
        for metric in ("robust_binding", "robust_all_eight"):
            self.assertEqual(log[metric], dict(hits=96, n=144, rate=2 / 3))
            self.assertEqual(result["indexed"][metric], dict(hits=144, n=144, rate=1))
            self.assertEqual(log["by_axis"]["partner"][metric]["hits"], 0)
            diff = result["indexed_minus_log"][metric]
            self.assertEqual(diff["by_axis"]["partner"]["indexed_only"], 48)
            self.assertEqual(diff["by_axis"]["owner"]["both"], 48)
            self.assertEqual(diff["by_direction"]["revoke"]["indexed_only"], 24)
            self.assertEqual(diff["by_channel"]["contact"]["indexed_only"], 24)
            self.assertEqual(diff["difference"], 1 / 3)
            self.assertEqual(diff["bootstrap95"], [1 / 3, 1 / 3])
        self.assertEqual(log["robust_untouched"], dict(hits=144, n=144, rate=1))
        self.assertEqual(result["indexed_minus_log"]["robust_untouched"]["discordant"], 0)

    def test_equal_layout_totals_can_fail_on_different_pairs(self):
        a, b, c, d = [ledger.evaluate() for _ in range(4)]
        a[0][0] = None  # Log fails pair 0 under layout 0.
        b[3][2] = None  # Log fails pair 1 under layout 1.
        c[1][2] = None  # Indexed fails pair 0 on a different history.
        d[4][1] = None  # Indexed fails pair 2 on contact.
        d[6][0] = None  # Pair 3 fails only on the untouched channel.
        result = ledger_scores.compare([a, b], [c, d])
        for arm in ("log", "indexed"):
            self.assertEqual(
                [r["binding"]["hits"] for r in result[arm]["layouts"]], [143, 143]
            )
            self.assertEqual(result[arm]["robust_binding"]["hits"], 142)
        self.assertEqual(result["indexed"]["robust_untouched"]["hits"], 143)
        self.assertEqual(result["indexed"]["robust_all_eight"]["hits"], 141)
        metrics = result["indexed_minus_log"]
        diff = metrics["robust_binding"]
        self.assertEqual(diff["both"], 141)
        self.assertEqual(diff["neither"], 1)
        self.assertEqual(diff["indexed_only"], 1)
        self.assertEqual(diff["log_only"], 1)
        self.assertEqual(diff["discordant"], 2)
        self.assertEqual(diff["difference"], 0)
        self.assertEqual(diff["by_channel"]["confirm"]["delta"], 1)
        self.assertEqual(diff["by_channel"]["contact"]["delta"], -1)
        self.assertEqual(metrics["robust_all_eight"]["difference"], -1 / 144)
        self.assertEqual(metrics["robust_untouched"]["log_only"], 1)
        self.assertEqual(result["indexed"]["layouts"][1]["invalid"]["hits"], 2)

    def test_exact_percentiles_resample_whole_families(self):
        # Six family deltas of +12 and six of -12. The 2.5% and 97.5%
        # quantiles of Binomial(12, 1/2) are three and nine winning families.
        missing = [[None] * 4 for _ in range(144)]
        a = missing + self.truth[144:]
        b = self.truth[:144] + missing
        result = ledger_scores.compare([a, self.truth], [self.truth, b])
        for diff in result["indexed_minus_log"].values():
            self.assertEqual(diff["discordant"], 144)
            self.assertEqual(diff["difference"], 0)
            self.assertEqual(diff["bootstrap95"], [-0.5, 0.5])
            families = diff["by_family"]
            self.assertEqual([r["family"] for r in families], list(range(12)))
            self.assertEqual([r["delta"] for r in families], [12] * 6 + [-12] * 6)

    def test_matching_missing_answers_never_pass(self):
        missing = [[None] * 4 for _ in self.truth]
        arm = [missing, missing]
        result = ledger_scores.compare(arm, arm)
        for field, diff in result["indexed_minus_log"].items():
            self.assertEqual(result["log"][field], dict(hits=0, n=144, rate=0))
            self.assertEqual(diff["neither"], 144)
            self.assertEqual(diff["bootstrap95"], [0, 0])

    def test_bad_shape_and_nonboolean_values_raise(self):
        t = self.truth
        for arm in (None, [], [t], [t, t, t], (t, t)):
            with self.assertRaises(ValueError):
                ledger_scores.compare(arm, [t, t])
        tapes = [None, t[:-1], [*t, t[0]]]
        for row in (None, [True] * 3, [True] * 5, [0] * 4, [1] * 4, ["yes"] * 4):
            tapes.append([*t[:-1], row])
        for tape in tapes:
            with self.assertRaises(ValueError):
                ledger_scores.compare([t, t], [t, tape])
