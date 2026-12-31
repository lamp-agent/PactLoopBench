"""Rehearsals must never be counted as outside participation."""

import ast
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from pactloop import acceptance as gate
from pactloop import bench, live
from pactloop.pact_policies import ledger


class Receipts(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name) / "study"
        gate.prepare(self.root, practice=True)
        self.teams = sorted((self.root / "teams").iterdir())
        self.external = bench.write(
            self.root / "sample.json", live.run([ledger, "ledger"], domain="message")
        )

    def _return(self, team, report):
        path = team / report["receipt"]
        saved = self.root / "returns" / path.name
        shutil.copyfile(path, saved)
        return saved

    def _test_run(self, team, info):
        return bench.write(
            team / "ours.json",
            live.run([ledger, "ledger"], domain="message", seed=info["seed"]),
        )

    def test_bilingual_instructions_match_mode_and_assignment(self):
        team = self.teams[0]
        assignment = bench.read(team / "assignment.json")
        practice = (team / "START.txt").read_text(encoding="utf-8")
        field = gate._guide({**assignment, "mode": "field"})
        self.assertIn("仅供练习", practice)
        self.assertIn("正式试用", field)
        self.assertNotIn("def decide(", field)
        callback = practice[practice.index("def decide(") : practice.index("1. Install")]
        ast.parse(callback)
        for text, suffix in [(practice, ""), (field, " --confirm")]:
            self.assertIn(f"{team.name}.json", text)
            self.assertIn(
                "python -m pip install --no-index --find-links . "
                f"pactloopbench=={assignment['version']}",
                text.splitlines(),
            )
            self.assertIn("python -m pactloop.cli acceptance start .", text.splitlines())
            for choice in ["--record mine.json", "--blocked interface"]:
                self.assertIn(
                    f"python -m pactloop.cli acceptance finish . {choice}{suffix}",
                    text.splitlines(),
                )

    def test_one_unpacked_folder_works_without_the_registry(self):
        team = self.teams[0]
        bundle = self.root.parent / "team.zip"
        unpacked = self.root.parent / "folder with spaces"
        with ZipFile(bundle, "x") as archive:
            for name in ["assignment.json", "reference.json", "START.txt"]:
                archive.write(team / name, name)
        with ZipFile(bundle) as archive:
            archive.extractall(unpacked)
        info = gate.start(unpacked)
        self.assertEqual(info["mode"], "practice")
        self.assertIn(f"--seed {info['seed']} ", info["next"])
        self.assertEqual(
            info["reference_counts"],
            {"complete": 96, "unauthorized": 16, "missed": 16, "invalid": 0, "reads": 0},
        )
        with self.assertRaises(FileExistsError):
            gate.start(unpacked)
        with (
            patch("time.time_ns", return_value=1),
            self.assertRaisesRegex(ValueError, "local clock"),
        ):
            gate.finish(unpacked, blocked="runtime")
        result = gate.finish(unpacked, self._test_run(unpacked, info))
        self.assertEqual(result["receipt"], team.name + ".json")
        self._return(unpacked, result)
        collected = gate.collect(self.root)
        self.assertEqual(collected["verified_reference"], info["outcomes_sha256"])
        self.assertEqual(collected["connected"], 1)
        self.assertFalse(collected["field_counts_met"])

    def test_timed_practice_and_blocked_attempt(self):
        self.assertEqual(gate.collect(self.root)["attempts"], 0)
        for i, team in enumerate(self.teams):
            with patch("time.time_ns", return_value=1_000_000_000):
                report = gate.start(team)
            self.assertGreater(report["reference_counts"]["unauthorized"], 0)
            self.assertGreater(report["reference_counts"]["missed"], 0)
            run = self._test_run(team, report)
            with patch("time.time_ns", return_value=3_601_000_000_000):
                result = (
                    gate.finish(team, run)
                    if i < 2
                    else gate.finish(team, blocked="interface")
                )
            packet = bench.read(self._return(team, result))
            self.assertNotIn("agents", packet)
            self.assertNotIn("paths", packet)
            self.assertNotIn("memory", str(packet))
        collected = gate.collect(self.root)
        self.assertEqual(collected["attempts"], 3)
        self.assertEqual(collected["connected"], 2)
        self.assertEqual(collected["within_hour"], 2)
        self.assertEqual(collected["distinct_records"], 2)
        self.assertEqual(collected["blockers"]["interface"], 1)
        self.assertFalse(collected["field_counts_met"])

    def test_one_extra_second_is_over_budget(self):
        team = self.teams[0]
        with patch("time.time_ns", return_value=10):
            start = gate.start(team)
        run = self._test_run(team, start)
        with patch("time.time_ns", return_value=3_600_000_000_011):
            receipt = gate.finish(team, run)
        path = self._return(team, receipt)
        observed = gate.collect(self.root)
        self.assertEqual(observed["within_hour"], 0)
        self.assertEqual(observed["connected"], 1)
        with self.assertRaises(FileExistsError):
            gate.finish(team, run)
        path.write_text(
            path.read_text().replace('"seconds":3601', '"seconds":1'), encoding="utf8"
        )
        with self.assertRaises(ValueError):
            gate.collect(self.root)

    def test_require_a_real_attempt_and_refuse_control_and_mixed_modes(self):
        team = self.teams[0]
        gate.start(team)
        with self.assertRaisesRegex(ValueError, "fresh --seed"):
            gate.finish(team, record=self.external)
        with self.assertRaises(ValueError):
            gate.finish(team, record=team / "reference.json")
        with self.assertRaises(ValueError):
            gate.finish(team, record=self.external, confirm=True)
        other = self.root.parent / "field"
        gate.prepare(other)
        real = next((other / "teams").iterdir())
        gate.start(real)
        with self.assertRaises(ValueError):
            gate.finish(real, record=self.external)
        stub = self._return(team, gate.finish(team, blocked="runtime"))
        shutil.copyfile(stub, other / "returns" / stub.name)
        with self.assertRaises(ValueError):
            gate.collect(other)

    def test_wrong_replay_cannot_start(self):
        team = self.teams[0]
        original = team / "reference.json"
        original.write_bytes(self.external.read_bytes())
        with self.assertRaises(ValueError):
            gate.start(team)
        self.assertFalse((team / "started.json").exists())
