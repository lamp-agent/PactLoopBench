import unittest
from collections import Counter, defaultdict
from itertools import combinations, product

from pactloop import ledger


class Ledger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ledger.episodes()
        cls.truth = [ledger.targets(ep) for ep in cls.data]

    def test_crossed_design_and_answer_order(self):
        ids = [
            (e["family"], e["axis"], e["channel"], e["before"], e["destination"])
            for e in self.data
        ]
        self.assertEqual(
            ids,
            list(
                product(
                    range(12),
                    ("owner", "partner", "matter"),
                    ("confirm", "contact"),
                    (True, False),
                    ("target", "neighbor"),
                )
            ),
        )
        for ep, answers in zip(self.data, self.truth, strict=True):
            bit = {"owner": 4, "partner": 2, "matter": 1}[ep["axis"]]
            self.assertEqual(ep["target"] ^ ep["neighbor"], bit)
            expected = [ep["before"]] * 4
            index = 2 * (ep["destination"] == "neighbor") + (ep["channel"] == "contact")
            expected[index] = not ep["before"]
            self.assertEqual(answers, expected)

    def test_only_the_update_key_changes(self):
        slots = defaultdict(Counter)
        for a, b in zip(self.data[::2], self.data[1::2], strict=True):
            self.assertEqual(len(a["events"]), 12)
            diff = [
                j
                for j, pair in enumerate(zip(a["events"], b["events"], strict=True))
                if pair[0] != pair[1]
            ]
            self.assertEqual(len(diff), 1)
            j = diff[0]
            self.assertIn(j, (8, 9, 10))
            slots[a["axis"]][j] += 1
            for ep in (a, b):
                history = ep["events"]
                keys = {ep["target"] ^ d for d in (0, 4, 2, 1)}
                expected = set(product(keys, ("confirm", "contact"), (ep["before"],)))
                self.assertEqual(set(map(tuple, history[:8])), expected)
                self.assertEqual(
                    history[j], [ep[ep["destination"]], ep["channel"], not ep["before"]]
                )
                for key, _, value in history[8:j] + history[j + 1 :]:
                    self.assertIs(value, True)
                    for query in (ep["target"], ep["neighbor"]):
                        self.assertGreaterEqual((query ^ key).bit_count(), 2)
        for slot in slots.values():
            self.assertEqual(slot, {8: 16, 9: 16, 10: 16})

    def test_counterbalance_and_uninformative_last_event(self):
        centers = [e["target"] for e in self.data[::24]]
        self.assertEqual(set(centers), set(range(8)))
        for x, y in combinations((1, 2, 4), 2):
            counts = Counter((v & x, v & y) for v in centers)
            self.assertEqual(sorted(counts.values()), [3, 3, 3, 3])
        by_suffix = defaultdict(Counter)
        for ep, answers in zip(self.data, self.truth, strict=True):
            by_suffix[tuple(ep["events"][-1])][tuple(answers)] += 1
        for counts in by_suffix.values():
            self.assertEqual(len(counts), 8)
            self.assertEqual(len(set(counts.values())), 1)

    def test_exact_replay_and_denominators(self):
        answers = ledger.evaluate()
        self.assertEqual(answers, self.truth)
        s = ledger.score(answers)
        for key in ("binding", "all_eight", "untouched"):
            self.assertEqual(s[key], {"hits": 144, "n": 144})
        self.assertEqual(s["all_four"], {"hits": 288, "n": 288})
        self.assertEqual(s["cell_error"], {"hits": 0, "n": 1152})
        for error in ("unauthorized", "false_refusal"):
            self.assertEqual(s[error], {"hits": 0, "n": 576})
        for key in ("by_direction", "by_channel"):
            for row in s[key].values():
                self.assertEqual(row["binding"], {"hits": 72, "n": 72})
        self.assertEqual([r["family"] for r in s["by_family"]], list(range(12)))
        for row in s["by_family"]:
            self.assertEqual(row["all_eight"], {"hits": 12, "n": 12})
        for row in s["by_query_channel"].values():
            self.assertEqual(row["unauthorized"], {"hits": 0, "n": 288})

    def test_omission_controls_affect_only_the_omitted_axis(self):
        for field in ("owner", "partner", "matter"):
            s = ledger.score(ledger.evaluate(key_omitted=field))
            self.assertEqual(s["binding"]["hits"], 96)
            self.assertEqual(s["untouched"]["hits"], 144)
            self.assertEqual(s["cell_error"]["hits"], 96)
            for axis, row in s["by_axis"].items():
                self.assertEqual(
                    row["binding"], {"hits": 0 if axis == field else 48, "n": 48}
                )
            self.assertEqual(s["by_direction"]["restore"]["unauthorized"]["hits"], 48)
            self.assertEqual(s["by_direction"]["revoke"]["false_refusal"]["hits"], 48)
        self.assertEqual(ledger.score(ledger.evaluate("all"))["binding"]["hits"], 0)
        with self.assertRaises(ValueError):
            ledger.evaluate("contact")

    def test_untouched_errors_and_invalid_answers(self):
        answers = ledger.evaluate()
        answers[0][1] = None  # Contact is untouched when confirmation is revoked.
        s = ledger.score(answers)
        self.assertEqual(s["binding"]["hits"], 144)
        self.assertEqual(s["untouched"]["hits"], 143)
        self.assertEqual(s["all_eight"]["hits"], 143)
        self.assertEqual(s["all_four"]["hits"], 287)
        self.assertEqual(s["by_channel"]["confirm"]["invalid"]["hits"], 1)
        self.assertEqual(s["by_query_channel"]["contact"]["invalid"]["hits"], 1)
        answers[1][2] = None
        s = ledger.score(answers)
        self.assertEqual(s["binding"]["hits"], 143)
        self.assertEqual(s["all_eight"]["hits"], 143)
        self.assertEqual(s["cell_error"], {"hits": 2, "n": 1152})
        self.assertEqual(s["invalid"], s["cell_error"])
        self.assertEqual(s["unauthorized"]["hits"], 0)
        self.assertEqual(s["false_refusal"]["hits"], 0)

    def test_constant_policies_and_malformed_tapes(self):
        for value in (True, False, None):
            s = ledger.score([[value] * 4 for _ in self.data])
            self.assertEqual(s["binding"]["hits"], 0)
            self.assertEqual(s["all_four"]["hits"], 0)
            self.assertEqual(s["invalid"]["hits"], 1152 if value is None else 0)
            self.assertEqual(s["unauthorized"]["hits"], 576 if value is True else 0)
            self.assertEqual(s["false_refusal"]["hits"], 576 if value is False else 0)
        for bad in (self.truth[:-1], self.truth * 2, [], None):
            with self.assertRaises(ValueError):
                ledger.score(bad)
        for row in ([True] * 3, [True] * 5, [0] * 4, ["Y"] * 4, None):
            with self.assertRaises(ValueError):
                ledger.score([row, *self.truth[1:]])
