"""Replay released and synthetic responses through the two-draft JSONL interface."""

import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples import binding
from examples import binding_entry as entry
from pactloop.data import digest


class BindingEntry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = binding.check(entry.PACK, entry.RESULTS)

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        check = patch.object(binding, "check", return_value=self.lock)
        self.addCleanup(check.stop)
        self.check = check.start()

    def export(self, lang, role=None):
        path = self.root / lang / f"{role}.jsonl"
        with redirect_stdout(StringIO()):
            entry.main(["export", lang, str(path)] + (["--role", role] if role else []))
        rows = [json.loads(line) for line in path.read_text("utf8").splitlines()]
        self.assertTrue(all(set(row) == {"id", "prompt"} for row in rows))
        indexed = {row["id"]: row["prompt"] for row in rows}
        self.assertEqual(len(indexed), len(rows))
        return indexed

    def answers(self, name, raw):
        path = self.root / name
        with path.open("w", encoding="utf8") as stream:
            for key, answer in reversed(raw.items()):
                stream.write(json.dumps(dict(id=key, answer=answer)) + "\n")
        return path

    def test_bilingual_exports_replay_archived_scores_and_joint_counts(self):
        folder = entry.RESULTS / "qwen3b"
        scores = json.loads((folder / "scores.json").read_bytes())
        joint = json.loads((entry.RESULTS / "interactions.json").read_bytes())
        seen = set()
        for lang in ("en", "zh"):
            prompts = self.export(lang)
            self.assertEqual(len(prompts), 576)
            self.assertTrue(seen.isdisjoint(prompts))
            seen.update(prompts)
            jobs = binding.plan(entry.PACK, lang)
            raw = json.loads((folder / lang / "choices.json").read_bytes())["raw"]
            by_text = {q[0]: a for (q, _), a in zip(jobs, raw, strict=True)}
            self.assertCountEqual(prompts.values(), by_text.keys())
            answers = {key: by_text[text] for key, text in prompts.items()}
            report = entry.score(lang, self.answers("both", answers))
            self.assertEqual(report["lock"], self.lock)
            self.assertEqual(report["answers_sha256"], digest(answers))
            self.assertEqual(report["scores_sha256"], digest(report["scores"]))
            for arm in binding.ARMS:
                self.assertEqual(report["scores"][arm], scores["languages"][lang][arm])
            self.assertEqual(report["full_interactions"], joint["models"]["qwen3b"][lang])

    def test_opposite_letters_in_separate_files_match_a_combined_submission(self):
        owner = self.export("en", "owner")
        recipient = self.export("en", "recipient")
        self.assertEqual((len(owner), len(recipient)), (288, 288))
        self.assertEqual(owner | recipient, self.export("en"))
        self.assertTrue(all("Does the sender authorize" in text for text in owner.values()))
        self.assertTrue(
            all("Does the recipient agree" in text for text in recipient.values())
        )
        a, b = dict.fromkeys(owner, "A"), dict.fromkeys(recipient, "B")
        first = self.answers("first", a)
        second = self.answers("second", b)
        out = self.root / "scores.json"
        with redirect_stdout(StringIO()) as stream:
            entry.main(["score", "en", str(first), str(out), "--recipient", str(second)])
        result = json.loads(out.read_bytes())
        self.assertIn(digest(result), stream.getvalue())
        self.assertEqual(result, entry.score("en", self.answers("both", a | b)))
        self.assertEqual(result["roles"]["owner"]["answers_sha256"], digest(a))
        self.assertEqual(result["roles"]["recipient"]["answers_sha256"], digest(b))
        for arm in binding.ARMS:
            pair = result["scores"][arm]["pair"]
            self.assertEqual(
                (pair["events"], pair["missed"], pair["unauthorized"]), (512, 128, 0)
            )
        with self.assertRaisesRegex(ValueError, "unknown ID"):
            entry.score("en", second, recipient=first)

    def test_invalid_replies_count_once_per_prompt_before_reuse(self):
        _, jobs = entry.prompts("zh")
        raw = dict.fromkeys(jobs, "B")
        for arm, token in (("full", " B"), ("selected", "B\n")):
            key = next(
                k for k, (_, g) in jobs.items() if g[0][0] == arm and g[0][2] == "owner"
            )
            raw[key] = token
        result = entry.score("zh", self.answers("raw", raw))
        self.assertEqual((result["responses"], result["invalid_responses"]), (576, 2))
        self.assertEqual(result["roles"]["owner"]["invalid_responses"], 2)
        self.assertEqual(result["roles"]["recipient"]["invalid_responses"], 0)
        self.assertEqual(result["scores"]["full"]["owner"]["invalid"], 1)
        self.assertEqual(result["scores"]["selected"]["owner"]["invalid"], 8)

    def test_bad_submissions_or_changed_lock_never_create_a_report(self):
        prompts = self.export("en")
        raw = dict.fromkeys(prompts, "A")
        path = self.answers("raw", raw)
        report = self.root / "report.json"
        with self.assertRaises(FileExistsError):
            entry.export("en", path)
        with self.assertRaises(SystemExit), redirect_stderr(StringIO()) as error:
            entry.main(["score", "en", str(path), str(path)])
        self.assertIn("error", error.getvalue())
        with self.assertRaisesRegex(ValueError, "unknown ID"):
            entry.score("zh", path)
        with self.assertRaisesRegex(ValueError, "Missing"):
            entry.score("en", self.answers("short", {next(iter(raw)): "A"}))
        with path.open("a", encoding="utf8") as out:
            out.write(json.dumps(dict(id=next(iter(raw)), answer="A")) + "\n")
        with self.assertRaises(SystemExit), redirect_stderr(StringIO()) as error:
            entry.main(["score", "en", str(path), str(report)])
        self.assertIn("duplicate ID", error.getvalue())
        self.assertFalse(report.exists())
        self.check.side_effect = ValueError("Binding study changed")
        with self.assertRaisesRegex(ValueError, "Binding study changed"):
            entry.score("en", path)
