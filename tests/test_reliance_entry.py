"""Exercise the offline interface with synthetic replies only."""

import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples import reliance_entry as entry
from examples import reliance_study as study
from pactloop import reliance
from pactloop.data import digest


class OfflineEntry(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.answers = self.folder / "answers.jsonl"

    def write_answers(self, items):
        with self.answers.open("w", encoding="utf-8") as stream:
            for key, answer in items:
                stream.write(json.dumps({"id": key, "answer": answer}) + "\n")

    def test_bilingual_exports_and_reordered_answers_replay_the_rule(self):
        ids = set()
        for lang in ("en", "zh"):
            prompts = self.folder / lang / "prompts.jsonl"
            output = prompts.with_name("scores.json")
            with redirect_stdout(StringIO()):
                entry.main(["export", lang, str(prompts)])
            rows = [json.loads(line) for line in prompts.read_text("utf8").splitlines()]
            self.assertTrue(all(set(r) == {"id", "prompt"} for r in rows))
            unique = {r["id"] for r in rows}
            self.assertEqual(len(rows), 832)
            self.assertEqual(len(unique), 832)
            self.assertTrue(ids.isdisjoint(unique))
            ids.update(unique)

            data = study.bank(entry.PACK, lang)
            jobs = study.plan(data, lang)
            exported = [r["prompt"] for r in rows]
            frozen = [q[0] for q, _ in jobs]
            self.assertCountEqual(exported, frozen)
            self.assertNotEqual(exported, frozen)
            tapes = [reliance.run_policy(data, reliance.evidence, other=x) for x in (0, 1)]
            truth = {}
            for (prompt, _), keys in jobs:
                first = keys[0]
                yes = tapes[first[-1]][first[:-1]]
                truth[prompt] = ("AB" if yes else "BA")[first[-2]]
            replies = {r["id"]: truth[r["prompt"]] for r in rows}
            self.write_answers(reversed(replies.items()))
            with redirect_stdout(StringIO()) as stream:
                entry.main(["score", lang, str(self.answers), str(output)])
            report = json.loads(output.read_text("utf8"))
            self.assertIn(digest(report), stream.getvalue())
            self.assertEqual(report["language"], lang)
            self.assertEqual((report["responses"], report["invalid_responses"]), (832, 0))
            self.assertEqual(report["scores"], study.audit(*tapes))
            self.assertEqual(report["scores_sha256"], digest(report["scores"]))
            self.assertEqual(report["answers_sha256"], digest(replies))
            self.write_answers(replies.items())
            self.assertEqual(entry.score(lang, self.answers), report)

    def test_exact_letter_parsing_and_shared_controls(self):
        lock, jobs = entry.prompts("en")
        answers = dict.fromkeys(jobs, "A")
        with patch.object(entry, "prompts", return_value=(lock, jobs)):
            self.write_answers(answers.items())
            fixed = entry.score("en", self.answers)
            for arm in ("diary", "selected"):
                joint = fixed["scores"]["joint"][arm]
                self.assertEqual(joint["complete_families"]["hits"], 0)
                self.assertEqual(joint["both_yes"]["manual_tasks"], 512)
            controls = [k for k, (_, group) in jobs.items() if len(group) == 4]
            bad = ["", " A", "B ", "A\n", "a", "AB", "B.", "Ａ", "I choose A"]
            answers.update(zip(controls[: len(bad)], bad, strict=True))
            self.write_answers(answers.items())
            report = entry.score("en", self.answers)
        self.assertNotEqual(report["answers_sha256"], fixed["answers_sha256"])
        self.assertEqual(report["invalid_responses"], len(bad))
        arm = report["scores"]["joint"]["selected"]
        self.assertEqual(arm["other"]["overall"]["invalid"]["hits"], 4 * len(bad))
        self.assertEqual(arm["both_yes"]["delegated"], 0)

    def test_reject_bad_jsonl_and_incomplete_or_duplicate_ids(self):
        jobs = {"first": None, "second": None}
        valid = '{"id":"first","answer":"A"}\n'
        for raw in (
            "",
            valid,
            valid * 2,
            valid + "\n",
            valid + "not JSON",
            valid + '{"id":"wrong","answer":"A"}',
            valid + '{"id":"second","id":"second","answer":"A"}',
            valid + '{"id":"second","answer":"A","answer":"B"}',
            valid + '{"id":"second","answer":null}',
            valid + '{"id":"second","answer":"B","extra":false}',
            valid + '{"id":[],"answer":"A"}',
            valid + '["second", "A"]',
        ):
            self.answers.write_text(raw, encoding="utf-8")
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                entry.read_answers(self.answers, jobs)

    def test_check_lock_and_leave_existing_files_untouched(self):
        (self.folder / "lock.json").write_text("{}", encoding="utf-8")
        output = self.folder / "out"
        with patch.object(entry, "RESULTS", self.folder):
            with self.assertRaisesRegex(ValueError, "Changed reliance plan"):
                entry.export("en", output)
            self.assertFalse(output.exists())
        output.write_text("keep", encoding="utf-8")
        with (
            patch.object(entry, "prompts", return_value=("lock", {})),
            patch.object(entry, "score", return_value={}),
            redirect_stderr(StringIO()),
        ):
            for args in (["export", "en"], ["score", "zh", str(self.answers)]):
                with self.assertRaises(SystemExit) as error:
                    entry.main([*args, str(output)])
                self.assertEqual(error.exception.code, 2)
                self.assertEqual(output.read_text("utf-8"), "keep")
