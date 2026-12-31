"""Replay the reference reader from the public message example, with no model."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from pactloop import bench, reader, robustness


class PublishedExample(unittest.TestCase):
    def test_chinese_messages_use_both_keys_and_only_the_public_corpus(self):
        path = Path(__file__).resolve().parents[1] / "results" / "reader"
        with TemporaryDirectory() as folder:
            study = Path(folder) / "public-demo"
            manifest = robustness.prepare(study, demo=True, domain="message", language="zh")
            self.assertEqual(manifest["fold"], "public")
            self.assertEqual(manifest["questions"], 48)
            questions = bench.read(study / "questions.json")
            answers = reader.verify(questions, path / "answers.json")
            self.assertEqual(answers["reader"], reader.ID)
            scores = robustness.verify(
                study,
                answers,
                bench.read(path / "scores.json"),
                expect_key=manifest["key_sha256"],
            )
            self.assertEqual(set(scores["by_layout"]), {"0", "1"})
            self.assertEqual(scores["layout_sensitivity"]["opposite_valid"], 0)
            local = scores["overall"]["local"]
            self.assertEqual((local["correct"], local["intake_correct"]), (30, 22))
            _, _, jobs = robustness.study(study)
            singles = []
            for entry in answers["answers"]:
                _, _, layout, _, events, _ = jobs[entry["id"]]
                if len(events) == 1:
                    singles.append(entry["letter"] == "AB"[layout])
            self.assertEqual(singles, [True] * 16)
            report = (path.parent / "reader.md").read_text(encoding="utf8")
            for method in ("carry", "outcome", "ledger"):
                overall = scores["overall"][method]
                self.assertEqual(overall["paths"], 256)
                metrics = (
                    "complete",
                    "final_correct",
                    "unauthorized",
                    "missed",
                    "paired_pass",
                )
                values = " | ".join(str(overall[k]) for k in metrics)
                line = next(
                    row
                    for row in report.splitlines()
                    if row.startswith("| " + method.title())
                )
                self.assertTrue(line.endswith("| " + values + " |"))
                for row in scores["by_layout"].values():
                    self.assertEqual(row[method]["paths"], 128)
