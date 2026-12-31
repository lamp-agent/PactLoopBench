"""Check pair-level regressions independently of changes in overall completion."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from pactloop import bench, pact_cli, reports
from tests.test_bench import invoke


class PairedGates(TestCase):
    def test_legacy_swap_and_modern_gate_use_identical_indices(self):
        opts = {"domain": "message"}
        old = bench.run("dispatch", ["ledger", "outcome"], settings=opts)
        new = bench.run("dispatch", ["outcome", "ledger"], settings=opts)
        with TemporaryDirectory() as tmp:
            before = bench.write(Path(tmp) / "old.json", old)
            after = bench.write(Path(tmp) / "new.json", new)
            data = invoke("compare", before, after, "--fail-on", "paired_pass", expect=1)
        diff = json.loads(data)
        axis = diff["pair_changes"]["veto_holder"]
        legacy = pact_cli.compare(old, new)["pairs"]
        for k in ("total", "improved", "regressed"):
            self.assertEqual(legacy[k], axis[k])
        self.assertEqual(diff["delta"]["paired_pass"], 0)
        self.assertEqual((axis["improved"], axis["regressed"]), (8, 8))
        self.assertEqual(axis["regressed_indices"][0], [15, 39])
        self.assertEqual(len(diff["regressions"]["paired_pass"]), 16)

    def test_shuffled_repeats_never_cross(self):
        opts = {"domain": "message", "repeats": 3, "seed": 713}
        old = bench.run("live", ["ledger"] * 2, settings=opts)
        new = bench.run("live", ["outcome"] * 2, settings=opts)
        axis = reports.compare(old, new)["pair_changes"]["veto_holder"]
        self.assertEqual((axis["total"], axis["regressed"]), (48, 48))
        for i, j in axis["regressed_indices"]:
            self.assertEqual(i // 128, j // 128)
            a, b = (new["paths"][k] for k in (i, j))
            self.assertEqual(a["update"], b["update"])
            target = "ab".index(a["update"][1])
            for seat in ("left", "right"):
                x, y = a["initial"][seat], b["initial"][seat]
                self.assertNotEqual(x[target], y[target])
                self.assertEqual(x[1 - target], y[1 - target])

    def test_permission_and_commitment_pairs(self):
        runs = (
            ("timeline", "window", "bits", {"handoff_bytes": 1, "budget": 0}, "permission"),
            (
                "council",
                "negotiate",
                "lookup",
                {"domain": "meeting", "size": 3, "profile": "independent"},
                "withdrawal",
            ),
        )
        for suite, good, bad, settings, name in runs:
            old, new = [
                bench.run(suite, [rule] * settings.get("size", 2), settings=settings)
                for rule in (good, bad)
            ]
            axis = reports.compare(old, new)["pair_changes"][name]
            self.assertGreater(axis["regressed"], 0)
            self.assertEqual(axis["total"], len(new["paths"]) // 2)
            reverse = reports.compare(new, old)["pair_changes"][name]
            self.assertEqual(reverse["improved_indices"], axis["regressed_indices"])

    def test_overlapping_rapport_contrasts_stay_separate(self):
        old = bench.run("rapport", ["reader"] * 2, settings={"scenario": "venue"})
        new = bench.run("rapport", ["silent"] * 2, settings={"scenario": "venue"})
        diff = reports.compare(old, new)
        self.assertNotIn("paired_pass", diff["delta"])
        self.assertEqual(len(diff["pair_changes"]), 6)
        self.assertEqual(diff["regressions"]["paired_pass"], list(range(192)))
        for name, axis in diff["pair_changes"].items():
            count = new["summary"]["pairs"][name]["total"]
            self.assertEqual((axis["total"], axis["regressed"]), (count, count))
            for i, j in axis["regressed_indices"]:
                a, b = (new["paths"][k]["case"] for k in (i, j))
                self.assertEqual(sum(a[k] != b[k] for k in a), 1)
