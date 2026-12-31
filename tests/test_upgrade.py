"""Original dispatch data from bb0dda1, captured before running the current engine."""

import gzip
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from pactloop import bench, reports
from pactloop.data import digest
from tests.test_bench import invoke

ROOT = Path(__file__).resolve().parents[1]


class Upgrade(unittest.TestCase):
    def test_original_dispatch_run_is_still_identical_in_the_new_interface(self):
        raw = gzip.decompress((ROOT / "results/pact-1.json.gz").read_bytes())
        old = json.loads(raw)
        self.assertEqual(
            digest(old), "607d626b6bebcc6b3132c9fce46559a792b9e9ddff6ac682cb220ad6f8ea4393"
        )
        self.assertEqual(old["protocol"], "pactloop/pact-1")
        self.assertEqual(bench.verify(old)["all"]["complete"], 381)
        with TemporaryDirectory() as tmp:
            original = Path(tmp) / "previous.json"
            original.write_bytes(raw)
            invoke("verify", original)
            self.assertEqual(original.read_bytes(), raw)
            result = original.with_name("current.json")
            invoke(
                "run",
                "--suite",
                "dispatch",
                "--domain",
                "all",
                "--fault",
                "ack_lost",
                "--language",
                "zh",
                "--budget",
                1,
                "--agent",
                "check",
                "--agent",
                "ledger",
                "--out",
                result,
            )
            new = bench.load(result)
        self.assertEqual(old, new)
        self.assertFalse(any(reports.compare(old, new)["regressions"].values()))

    def test_negotiation_records_still_have_an_entry_point(self):
        for seat in ("left", "right"):
            invoke("legacy", "verify", ROOT / "results" / f"qwen-{seat}.json")
