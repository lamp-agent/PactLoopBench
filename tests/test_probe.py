import json
import unittest
from pathlib import Path
from unittest.mock import patch

from examples.qwen_agent import _choices
from pactloop import probe


class MenuExperiment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.log = json.loads((root / "results/qwen-left.json").read_text(encoding="utf8"))

    def test_independent_rotations_and_coverage(self):
        menus = dict(probe.menus())
        self.assertEqual(len(menus), 15)
        task, choices = _choices("reply")
        self.assertEqual(probe.TASK, task)
        self.assertEqual(list(menus["base"].items()), list(choices.items()))
        for position, letter in enumerate(choices):
            rows = set()
            labels = set()
            for name, opts in menus.items():
                if name.startswith("letter") or name == "base":
                    self.assertEqual(list(opts.values()), list(choices.values()))
                    labels.add(list(opts)[position])
                if name.startswith("row") or name == "base":
                    self.assertEqual(opts, choices)
                    rows.add(list(opts).index(letter))
            self.assertEqual(len(rows), 8)
            self.assertEqual(len(labels), 8)

    def test_letter_vs_row_controls(self):
        for policy, stable, fragile in (
            ("letter-c", "row", "letter"),
            ("row-3", "letter", "row"),
        ):
            r = probe.run(self.log, "client_demo", 0, policy, "control")
            s = r["summary"]
            self.assertEqual(s["all"]["requests"], dict(hits=30, n=120))
            self.assertEqual(s[stable]["unchanged_action"], dict(hits=8, n=8))
            self.assertEqual(s[fragile]["unchanged_action"], dict(hits=0, n=8))
            self.assertEqual(s[fragile]["ever_intruded"], dict(hits=4, n=4))
            self.assertEqual(s[fragile]["robust_requests"], dict(hits=0, n=8))
            self.assertEqual(probe.check(self.log, r), r)

    def test_replay_rejects_missing_data_without_resolving_policy(self):
        record = probe.run(self.log, "client_demo", 0, "row-3", "control")
        with patch("pactloop.probe.resolve", side_effect=AssertionError):
            for field in (
                {"letters": None},
                {"letters": ["!"] * 120},
                {"letters": []},
                {"summary": {}},
                {"seat": False},
            ):
                with self.assertRaises(ValueError):
                    probe.check(self.log, {**record, "policy": "dummy:choose", **field})

    def test_all_published_probes(self):
        root = Path(__file__).resolve().parents[1]
        for path in (root / "results").glob("menu-*.json"):
            r = json.loads(path.read_text(encoding="utf8"))
            self.assertEqual(probe.check(self.log, r), r)
