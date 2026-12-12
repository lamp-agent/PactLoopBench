import unittest
from collections import Counter
from copy import deepcopy
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples import prospective as study
from examples import split_reply as sp
from pactloop import format_scores, transfer
from pactloop.data import AXES, digest


class SplitReplies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.bank = transfer.dataset("dev", "en")
        cls.jobs = sp.plan(cls.bank)
        cls.queries = [job[-1] for job in cls.jobs]
        cls.labels = {
            text: dict(zip(AXES, key.split("."), strict=True))
            for group in cls.bank
            for key, text in group.items()
        }
        cls.cfg = sp.settings("a" * 64, "test", "cpu", cls.queries)

    def oracle(self, prompt, task, choices):
        expected = self.labels[prompt["message"]]
        return next(
            k
            for k, item in choices.items()
            if all(expected[name] == x for name, x in item.items())
        )

    def decode(self, bundle):
        return sp.decode(self.bank, bundle, "a" * 64, "test", "cpu")

    def test_balanced_reversal_and_identical_input_order(self):
        first = [sp.menu("joint", i, 0)["A"] for i in range(12)]
        for a, b in combinations(AXES, 2):
            counts = Counter((v[a], v[b]) for v in first)
            self.assertEqual(sorted(counts.values()), [3] * 4)
        for i in range(12):
            for arm in sp.NAMES:
                a, b = [sp.menu(arm, i, j) for j in range(2)]
                self.assertEqual(list(a), list(b))
                self.assertEqual(len(a), 8 if arm == "joint" else 2)
                for k, item in a.items():
                    self.assertTrue(
                        all(b[k][axis] != value for axis, value in item.items())
                    )
        for _, text, _, _, (prompt, _, _) in self.jobs:
            self.assertEqual(prompt, {"message": text})
        bank = [dict(reversed(f.items())) for f in self.bank]
        self.assertEqual(sp.plan(bank), self.jobs)
        prompt, task, menu = self.queries[0]
        self.assertNotEqual(
            sp.fingerprint((prompt, task, menu)),
            sp.fingerprint((prompt, task, dict(reversed(menu.items())))),
        )

    def test_oracle_and_fixed_letter(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            result = sp.experiment(path / "perfect", self.queries, self.cfg, self.oracle)
            j, f = self.decode(result)
            self.assertEqual(j, f)
            self.assertEqual(format_scores.score(self.bank, f)["robust_timing"]["hits"], 24)
            self.assertEqual(len(result["raw"]), 384)
            fixed = sp.experiment(path / "fixed", self.queries, self.cfg, lambda *_: "A")
            for output in self.decode(fixed):
                s = format_scores.score(self.bank, output)
                self.assertEqual(s["robust_timing"]["hits"], 0)
                self.assertEqual(s["timing_changed"]["hits"], 48)
                self.assertEqual(s["layouts"][0]["requests"]["hits"], 12)

    def test_partial_resume_and_bad_tapes(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            available = iter(["invalid"] * 5)
            with self.assertRaises(StopIteration):
                sp.experiment(path, self.queries, self.cfg, lambda *_: next(available))
            with self.assertRaises(ValueError):
                sp.experiment(
                    path, self.queries, {**self.cfg, "device": "other"}, self.oracle
                )
            result = sp.experiment(path, self.queries, self.cfg, self.oracle)
            self.assertEqual(result["raw"].count("invalid"), 5)
            self.assertIn("?", str(self.decode(result)))
            with self.assertRaises(ValueError):
                self.decode({**result, "raw": result["raw"][1:]})
            changed = deepcopy(result)
            changed["settings"]["engine"] = "other"
            changed["sha256"] = digest([changed["settings"], changed["raw"]])
            with self.assertRaises(ValueError):
                self.decode(changed)

    def test_planner_ignores_contact_but_completion_counts_it(self):
        expected = {
            text: ["".join(v[0].upper() for v in fields.values())] * 2
            for text, fields in self.labels.items()
        }
        correct = study.scaffold(self.cases, self.bank, expected, 0)
        bad = study.scaffold(self.cases, self.bank, dict.fromkeys(expected, ["???"] * 2), 0)
        for key in ("initial_resolved", "revised_resolved", "revised_deals"):
            self.assertEqual(correct[key], bad[key])
        self.assertEqual(bad["complete"], {"hits": 0, "n": 192})
        self.assertGreater(correct["complete"]["hits"], 0)
        self.assertEqual(correct["initial_resolved"]["n"], 24)

    def test_review_aligns_by_text_and_keeps_uncertainty(self):
        with patch.object(
            transfer, "dataset", side_effect=lambda split, lang, pack: transfer_data[lang]
        ):
            other_bank = [
                {key: "extra " + msg for key, msg in row.items()} for row in self.bank
            ]
            transfer_data = {"en": (self.cases, self.bank), "zh": (self.cases, other_bank)}
            expected = {
                message: "".join(part[0].upper() for part in key.split("."))
                for group in self.bank + other_bank
                for key, message in group.items()
            }
            missing = next(iter(self.labels))
            expected[missing] = "???"
            orders = [study.review_order(None, n) for n in (1, 2)]
            self.assertNotEqual(orders[0], orders[1])
            passes = [[expected[msg] for msg in order] for order in orders]
            report = study.review(None, passes)
            self.assertEqual(report["en"]["valid_full_agreement"]["hits"], 47)
            self.assertEqual(report["zh"]["valid_full_agreement"]["hits"], 48)
            self.assertEqual(report["en"]["uncertain"][1]["hits"], 1)
            self.assertEqual(report["en"]["agreement_by_axis"]["tone"]["hits"], 47)
            with self.assertRaises(ValueError):
                study.review(None, [passes[0], passes[1][:-1]])
