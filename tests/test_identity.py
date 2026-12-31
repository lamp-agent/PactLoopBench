"""Check the same installation receipt from a source tree and from the CLI."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from pactloop import bench, identity
from pactloop.data import digest
from tests.test_bench import invoke

REFERENCE = Path(__file__).resolve().parents[1] / "results/identity.json"


class Installation(unittest.TestCase):
    def test_published_receipt_covers_all_grids(self):
        actual = json.loads(invoke("identity", "--check", REFERENCE))
        self.assertEqual(actual, bench.read(REFERENCE))
        self.assertEqual(actual.pop("sha256"), digest(actual))
        self.assertEqual(set(actual["suites"]), set(bench.SUITES))
        grids = actual["reference_grids"]
        self.assertEqual(grids["dispatch"]["histories"], 384)
        self.assertEqual(grids["live_seed_42_repeat_0"]["histories"], 384)
        self.assertEqual(grids["timeline"]["histories"], 192)
        self.assertEqual(grids["rapport"]["histories"], 384)
        totals = {
            profile: sum(entry["histories"] for entry in by_size.values())
            for profile, by_size in grids["council"].items()
        }
        self.assertEqual(totals, {"public": 608, "independent": 6144})

    def test_changed_schedule_cannot_be_matched_by_recomputing_its_digest(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "copy.json"
            result = json.loads(invoke("identity", "--out", path))
            self.assertEqual(bench.read(path), result)
            invoke("identity", "--out", path, expect=2)
            self.assertEqual(bench.read(path), result)
            result.pop("sha256")
            result["reference_grids"]["dispatch"]["histories"] -= 1
            result["sha256"] = digest(result)
            other = path.with_name("changed.json")
            bench.write(other, result)
            invoke("identity", "--check", other, expect=2)
            invoke("identity", "--out", path, "--check", path, expect=2)

    def test_package_files_are_portable_and_content_sensitive(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "pactloop"
            root.mkdir()
            source = root / "__init__.py"
            source.write_bytes(b"answer = 1\r\n")
            data = root / "data.json"
            data.write_bytes(b"{}\n")
            record = identity._bundle(root)
            self.assertEqual(record["files"], 2)
            source.write_bytes(b"answer = 1\n")
            (root / "notes.txt").write_text("notes", encoding="utf8")
            (root.parent / "run.json").write_bytes(b"{}")
            self.assertEqual(record, identity._bundle(root))
            source.write_bytes(b"answer = 2\n")
            self.assertNotEqual(record, identity._bundle(root))
            source.write_bytes(b"answer = 1\n")
            data.write_bytes(b"[]\n")
            self.assertNotEqual(record, identity._bundle(root))
