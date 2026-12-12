import unittest
from pathlib import Path

from examples import prospective as study
from pactloop import contrast, transfer
from pactloop.data import digest

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "data" / "prospective"
RUNS = ROOT / "results" / "prospective"
LOCK = ROOT / "results" / "prospective-lock.json"


class CommittedStudy(unittest.TestCase):
    def test_pack_matches_original_commitment(self):
        lock = contrast._read(LOCK)
        self.assertEqual(
            digest(lock),
            "20189850e6f9278db22ac529eef0a9d61efa7e48540b531a9e3adc592e0f978c",
        )
        self.assertEqual(study.audit(PACK), lock)
        self.assertEqual(
            lock["primary"],
            {"metric": "robust_timing", "model": "qwen3b", "language": "en"},
        )

    def test_saved_shuffled_review(self):
        actual = study.review(PACK, transfer.read(RUNS / "annotations.json"))
        self.assertEqual(actual, contrast._read(RUNS / "review.json"))
        for lang in ("en", "zh"):
            self.assertEqual(actual[lang]["valid_full_agreement"]["n"], 96)

    def test_all_six_response_tapes_and_repeated_planner(self):
        lock = contrast._read(LOCK)
        report = study.score(PACK, RUNS, lock)
        self.assertEqual(report, contrast._read(RUNS / "scores.json"))
        self.assertEqual(len(report["runs"]), 6)
        for run in report["runs"].values():
            delta = run["factor_minus_joint"]["robust_timing"]
            self.assertEqual(delta["n"], 48)
            self.assertEqual(len(delta["by_family"]), 12)
            self.assertEqual(
                delta["factor_only"] - delta["joint_only"],
                run["factor"]["robust_timing"]["hits"]
                - run["joint"]["robust_timing"]["hits"],
            )
            for condition in ("joint", "factor"):
                for item in run["scaffold"][condition]:
                    self.assertEqual(item["complete"]["n"], 384)
                    self.assertEqual(item["revised_deals"]["n"], 36)
                    self.assertEqual(item["revised_exits"]["n"], 12)
