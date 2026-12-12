import unittest
from copy import deepcopy
from pathlib import Path

from examples import duel, runtime_pairs
from pactloop import contrast

ROOT = Path(__file__).resolve().parents[1] / "results"


class StackReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gpu = runtime_pairs.load(ROOT / "duel-qwen" / "en")

    def test_same_data_required_and_inputs_matched_by_content(self):
        cfg, prompts, summary = self.gpu
        with self.assertRaises(ValueError):
            runtime_pairs.compare(self.gpu, self.gpu)
        for field in ("adapter", "weights", "seed", "language", "data"):
            changed = {**cfg, "backend": "different", field: "other"}
            with self.assertRaises(ValueError):
                runtime_pairs.compare(self.gpu, (changed, prompts, summary))
        different = deepcopy(dict(prompts))
        keys = [k for k in different if k[:2] == (0, "reply")]
        self.assertEqual(len(keys), 192)
        del different[keys[0]]
        different[keys[1]].add("other")
        different[keys[2]] = {"switch"}
        other = {**cfg, "backend": "different"}, different, summary
        result = runtime_pairs.compare(self.gpu, other)
        row = result["models"]["a"]["aligned"]["reply"]
        self.assertEqual(row["first_only"], 1)
        self.assertEqual(row["shared"], 191)
        self.assertEqual(row["ambiguous"], 1)
        self.assertEqual(row["disagreement"], dict(hits=1, n=190))
        self.assertIsNone(duel._ACTIVE)

    def test_cross_stack_comparison_rebuilds(self):
        cpu = runtime_pairs.load(ROOT / "duel-qwen-cpu" / "en")
        report = runtime_pairs.compare(cpu, self.gpu)
        self.assertEqual(report, contrast._read(ROOT / "runtime-pairs.json"))
        for candidate in report["models"].values():
            self.assertGreaterEqual(candidate["aligned"]["initial"]["shared"], 24)
            for data in candidate["aligned"].values():
                self.assertEqual(
                    data["shared"], data["ambiguous"] + data["disagreement"]["n"]
                )
