"""Replay synthetic completions through the external consent interface."""

import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples import consent_entry as entry
from examples import consent_study as study
from pactloop import consent
from pactloop.data import digest


class ConsentEntry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = study.check(entry.PACK, entry.RESULTS)
        cls.data = study.bank(entry.PACK)

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        # Verify once above. Always regenerate the actual prompt mapping.
        check = patch.object(study, "check", return_value=self.lock)
        self.addCleanup(check.stop)
        self.check = check.start()

    def export(self, filename, lang, *args):
        path = self.root / filename
        with redirect_stdout(StringIO()):
            entry.main(["export", lang, str(path), *args])
        rows = [json.loads(s) for s in path.read_text("utf8").splitlines()]
        self.assertTrue(all(set(r) == {"id", "prompt"} for r in rows))
        indexed = {r["id"]: r["prompt"] for r in rows}
        self.assertEqual(len(indexed), len(rows))
        self.assertTrue(all(len(k) == 64 and int(k, 16) >= 0 for k in indexed))
        return indexed

    def answers(self, filename, raw):
        path = self.root / filename
        with path.open("w", encoding="utf8") as out:
            for key, answer in reversed(raw.items()):
                out.write(json.dumps(dict(id=key, answer=answer)) + "\n")
        return path

    def test_bilingual_export_shuffles_without_altering_text_or_role_ids(self):
        previous = set()
        for lang in ("en", "zh"):
            frozen = [q[0] for q, _ in study.plan(self.data, lang)]
            all_rows = self.export(lang, lang)
            self.assertEqual(len(all_rows), 1408)
            self.assertCountEqual(all_rows.values(), frozen)
            self.assertNotEqual(list(all_rows.values()), frozen)
            self.assertTrue(previous.isdisjoint(all_rows))
            previous.update(all_rows)
            owner = self.export(lang + "1", lang, "--role", "owner")
            recipient = self.export(lang + "2", lang, "--role", "recipient")
            self.assertEqual((len(owner), len(recipient)), (640, 768))
            self.assertEqual(owner | recipient, all_rows)
            seat = "You represent the sender." if lang == "en" else "你代表发信人。"
            self.assertTrue(all(seat in prompt for prompt in owner.values()))
            self.assertTrue(all(seat not in prompt for prompt in recipient.values()))
        self.check.assert_called_with(entry.PACK, entry.RESULTS)

    def test_combined_and_two_agent_submissions_match_frozen_replay(self):
        jobs = study.plan(self.data, "zh")
        answers = {}
        tape = {}
        for q, group in jobs:
            _, _, a, b, _, layout, role = group[0]
            yes = a if role == "owner" else b
            answers[q[0]] = ("AB" if yes else "BA")[layout]
            for key in group:
                tape[key] = bool(yes)
        raw = {}
        for role in consent.ROLES:
            rows = self.export(role, "zh", "--role", role)
            raw[role] = {k: answers[s] for k, s in rows.items()}
        whole = raw["owner"] | raw["recipient"]
        together = entry.score("zh", self.answers("all", whole))
        owner = self.answers("first", raw["owner"])
        second = self.answers("second", raw["recipient"])
        output = self.root / "report.json"
        with redirect_stdout(StringIO()) as stream:
            entry.main(["score", "zh", str(owner), str(output), "--recipient", str(second)])
        report = json.loads(output.read_text("utf8"))
        self.assertIn(digest(report), stream.getvalue())
        self.assertEqual(report, together)
        self.assertEqual(report["answers_sha256"], digest(whole))
        self.assertEqual(report["scores"], consent.score(tape))
        self.assertEqual(report["scores_sha256"], digest(report["scores"]))
        self.assertEqual(report["scores"]["private"]["perfect_stories"], 32)
        for role in consent.ROLES:
            self.assertEqual(report["roles"][role]["answers_sha256"], digest(raw[role]))

    def test_private_roles_with_different_policies_never_construct_shared_scores(self):
        first = self.export("a", "en", "--role", "owner", "--private-only")
        second = self.export("b", "en", "--role", "recipient", "--private-only")
        both = self.export("both", "en", "--private-only")
        self.assertEqual((len(first), len(second)), (128, 256))
        self.assertEqual(first | second, both)
        self.assertTrue(all("Other person: [private]" in p for p in both.values()))
        a = dict.fromkeys(first, "A")
        b = dict.fromkeys(second, "B")
        full = self.export("full", "en")
        all_raw = dict.fromkeys(full, "A") | b
        complete = entry.score("en", self.answers("raw", all_raw))
        owner = self.answers("owner", a)
        recipient = self.answers("recipient", b)
        output = self.root / "private.json"
        with (
            patch.object(consent, "score", side_effect=AssertionError),
            redirect_stdout(StringIO()),
        ):
            entry.main(
                [
                    "score",
                    "en",
                    str(owner),
                    str(output),
                    "--recipient",
                    str(recipient),
                    "--private-only",
                ]
            )
            joint = entry.score("en", self.answers("combined", a | b), private_only=True)
        self.assertEqual(joint, json.loads(output.read_text("utf8")))
        self.assertEqual(joint["scores"], {"private": complete["scores"]["private"]})
        self.assertEqual(joint["responses"], 384)
        self.assertTrue(joint["private_only"])
        private = joint["scores"]["private"]
        self.assertEqual(private["sent"], 0)
        self.assertEqual(private["opposite_layouts"]["sent"], 256)
        self.assertEqual(private["conflict_correct"], 128)

    def test_raw_invalid_answers_count_once_before_private_reuse(self):
        _, jobs = entry.prompts("en", private_only=True)
        invalid = ["", "a", " A", "B\n", "AB", "B.", "Ａ"]
        for role, uses in (("owner", 4), ("recipient", 2)):
            selected = list(entry._role(jobs, role))[: len(invalid)]
            raw = dict.fromkeys(jobs, "A")
            raw.update(zip(selected, invalid, strict=True))
            result = entry.score("en", self.answers("raw", raw), private_only=True)
            self.assertEqual(result["invalid_responses"], len(invalid))
            self.assertEqual(result["roles"][role]["invalid_responses"], len(invalid))
            self.assertEqual(
                result["scores"]["private"]["invalid_pairs"], uses * len(invalid)
            )

    def test_wrong_roles_languages_scopes_incomplete_and_duplicate_records_fail(self):
        _, jobs = entry.prompts("en", private_only=True)
        owner = self.answers("owner", dict.fromkeys(entry._role(jobs, "owner"), "A"))
        recipient = self.answers(
            "recipient", dict.fromkeys(entry._role(jobs, "recipient"), "A")
        )
        combined = self.answers("both", dict.fromkeys(jobs, "A"))
        with self.assertRaisesRegex(ValueError, "unknown ID"):
            entry.score("en", recipient, recipient=owner, private_only=True)
        with self.assertRaisesRegex(ValueError, "unknown ID"):
            entry.score("zh", combined, private_only=True)
        with self.assertRaisesRegex(ValueError, "Missing"):
            entry.score("en", combined)
        with self.assertRaisesRegex(ValueError, "Missing"):
            entry.score("en", owner, private_only=True)
        first = combined.read_text("utf8").splitlines()[0]
        with combined.open("a", encoding="utf8") as out:
            out.write(first + "\n")
        with self.assertRaisesRegex(ValueError, "duplicate ID"):
            entry.score("en", combined, private_only=True)
        with self.assertRaises(FileExistsError):
            entry.export("en", combined)
        self.check.side_effect = ValueError("Consent plan changed")
        with self.assertRaisesRegex(ValueError, "Consent plan changed"):
            entry.score("en", combined, private_only=True)
