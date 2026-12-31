"""Exercise the fixed local reading procedure without loading a model."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from pactloop import bench, reader, robustness
from tests.test_bench import invoke


class LocalReader(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.study = self.root / "public"
        robustness.prepare(self.study, demo=True, language="zh", domain="message")
        self.path = self.study / "questions.json"
        self.packet = bench.read(self.path)
        self.out = self.root / "answers.json"
        self.log = self.root / "answers.log.jsonl"
        self.command = ["reader", "run", self.path, "--model", "dummy", "--out", self.out]

    def test_export_for_scorer_uses_only_visible_prompt_and_first_letter(self):
        self.assertEqual(json.loads(invoke("reader", "plan")), reader.PLAN)
        replies = ["A", "B", " A", ""] * 12
        with patch.object(reader, "_engine") as load:
            load.return_value = call = Mock(side_effect=replies)
            invoke(*self.command)
            invoke(*self.command, expect=2)
            load.assert_called_once()
            self.assertEqual(
                [c.args for c in call.call_args_list],
                [(q["prompt"],) for q in self.packet["questions"]],
            )
        data = bench.read(self.out)
        self.assertEqual(data["reader"], reader.ID)
        self.assertEqual(
            [r["letter"] for r in data["answers"]], ["A", "B", None, None] * 12
        )
        self.assertIn("overall", robustness.score(self.study, data))
        self.assertEqual(reader.verify(self.packet, self.out), data)
        text = self.log.read_text(encoding="utf8")
        self.assertNotIn(self.packet["questions"][0]["prompt"].splitlines()[0], text)
        invoke("reader", "verify", self.path, self.out)
        data["answers"][0]["letter"] = "B"
        self.out.write_text(json.dumps(data), encoding="utf8")
        invoke("reader", "verify", self.path, self.out, expect=2)

    def test_resume_without_reasking_previous_questions(self):
        with patch.object(reader, "_engine") as load:
            load.return_value = Mock(side_effect=["B", "B", RuntimeError("stop")])
            invoke(*self.command, expect=2)
            self.assertFalse(self.out.exists())
            self.assertEqual(len(self.log.read_text().splitlines()), 3)
            load.return_value = retry = Mock(return_value="A")
            invoke(*self.command)
            self.assertEqual(retry.call_count, 46)
        result = reader.verify(self.packet, self.out)
        self.assertEqual([r["letter"] for r in result["answers"][:3]], ["B", "B", "A"])
        lines = self.log.read_text().splitlines()
        self.log.write_text("\n".join(lines), encoding="utf8")
        invoke("reader", "verify", self.path, self.out, expect=2)
        self.log.write_text(
            "\n".join([*lines[:1], lines[2], *lines[2:], ""]), encoding="utf8"
        )
        invoke("reader", "verify", self.path, self.out, expect=2)

    def test_check_packet_and_weights_before_reading(self):
        with self.assertRaisesRegex(ValueError, "Different local model weights"):
            reader.run(self.packet, self.path, self.out)
        self.assertFalse(self.log.exists())
        alt = self.root / "repetitions"
        robustness.prepare(alt, demo=True, language="en", domain="message", repeats=2)
        with patch.object(reader, "_engine") as load:
            with self.assertRaisesRegex(ValueError, "seed 42"):
                reader.run(bench.read(alt / "questions.json"), self.path, self.out)
            self.packet["questions"][0]["prompt"] = "changed"
            with self.assertRaisesRegex(ValueError, "Changed question packet"):
                reader.run(self.packet, self.path, self.out)
            load.assert_not_called()
