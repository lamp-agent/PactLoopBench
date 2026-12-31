"""Independently check the two examples highlighted in the live report."""

from itertools import product
from unittest import TestCase

from examples import live_evidence, live_study
from pactloop import bench
from pactloop.data import digest


class PublicReplays(TestCase):
    def test_recorded_calls_and_counterfactuals(self):
        plan = live_study
        result = bench.read(live_evidence.DEST)
        self.assertEqual(result["input_sha256"], plan.check())
        observed = 0
        for lang, role in product(plan.LANGUAGES, plan.ROLES):
            recorded = bench.read(plan.RELEASE / f"{lang}-{role}.json")
            expected = result["conditions"][f"{lang}/{role}"]
            self.assertEqual(recorded["identity"], [result["input_sha256"], lang, role])
            answers = recorded["answers"]
            observed += len(answers)
            self.assertEqual(len(answers), 768 if role == "both" else 384)
            self.assertEqual(digest([recorded["identity"], answers]), recorded["sha256"])
            self.assertEqual(expected["answers_sha256"], recorded["sha256"])
            self.assertEqual(set(expected["methods"]), set(plan.METHODS))
            if role == "both":
                self.assertEqual(set(expected["fixed_reads"]), {"aa", "ab", "ba", "bb"})
        self.assertEqual(observed, 3072)

    def test_one_delivery_repairs_one_history_but_not_the_other(self):
        for lang in ("en", "zh"):
            a = live_study.replay(lang, "left")
            b = live_study.replay(lang, "left", "review_refusal")
            self.assertEqual(a["observations"], b["observations"])
            for n, needed, completed in ((9, ["a"], 1), (2, ["a", "b"], 0)):
                before, after = a["paths"][n], b["paths"][n]
                self.assertEqual(before["wanted"], needed)
                self.assertEqual(before["service"]["effects"], {"a": 0, "b": 0})
                self.assertEqual(after["service"]["effects"], {"a": 1, "b": 0})
                self.assertEqual(after["reads"], {"left": 1, "right": 0})
                self.assertEqual(after["metrics"]["complete"], completed)
                self.assertEqual(before["service"]["staged"], [])
                self.assertEqual(after["service"]["staged"], [])
