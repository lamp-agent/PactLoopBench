"""All forms and scores here are synthetic fixtures in temporary directories."""

import contextlib
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pactloop import fieldwork, holdout, panel, reader, robustness, robustness_bank
from pactloop.data import digest
from tests.test_panel import fake_authors, fake_readers

READER = "test-reader-17473"


def overwrite(path, obj):
    path.write_text(json.dumps(obj), encoding="utf8")


def seal(study, exclude=0):
    fake_authors(study)
    panel.blind(study)
    first = fake_readers(study)[0]
    if exclude:
        registration = panel._study(study)
        writers = panel._split(registration)["holdout"][:exclude]
        data = robustness.load(first)
        _, index = panel._form(
            registration, data["code"], panel._writing(study, registration)
        )
        for author in writers:
            q = next(k for k, (writer, _) in index.items() if writer == author)
            data["answers"][q] = "unclear"
        overwrite(first, data)
    panel.score(study, study / "report.json")


def answers(folder):
    packet = robustness.load(folder / "questions.json")
    return robustness.answer_packet(packet, READER, ["A"] * len(packet["questions"]))


def snapshot(path):
    return {
        p.relative_to(path): (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
        for p in path.rglob("*")
    }


class Holdout(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "private-collector"
        self.zh = self.root / "study-zh"

    def invoke(self, stamp, code, reader=READER):
        out, err = io.StringIO(), io.StringIO()
        args = [str(self.root), "--expect-registration", stamp, "--reader", reader]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                actual = holdout.main(args)
            except SystemExit as exc:
                actual = exc.code
        self.assertEqual(actual, code, (out.getvalue(), err.getvalue()))
        for private in (READER, str(self.root), "Test only", stamp):
            self.assertNotIn(private, out.getvalue() + err.getvalue())
        if code == 2:
            self.assertFalse(out.getvalue())
            self.assertTrue(err.getvalue())
            return None
        return json.loads(out.getvalue())

    def test_registered_synthetic_batches_without_team_receipts_are_read_only(self):
        stamp = fieldwork.prepare(self.root)
        initial = self.invoke(stamp, 1)
        self.assertFalse(initial["verified"])
        self.assertEqual(initial["languages"]["zh"]["status"], "pending_panel")
        self.invoke("0" * 64, 2)
        self.invoke(stamp, 2, "invalid label")
        for lang, n in (("zh", 2), ("en", 1)):
            study = self.root / f"study-{lang}"
            seal(study, exclude=2 - n)
            folder = study / "holdout"
            manifest = robustness.prepare(folder, panel=study, fold="holdout")
            self.assertEqual(manifest["writers"], n)
            submitted = answers(folder)
            robustness.save(folder / "answers.json", submitted)
            robustness.save(folder / "scores.json", robustness.score(folder, submitted))
        before = snapshot(self.root)
        report = self.invoke(stamp, 0)
        self.assertEqual(before, snapshot(self.root))
        self.assertTrue(report["verified"])
        self.assertTrue(report["manual_review_required"])
        for lang, n in (("zh", 2), ("en", 1)):
            row = report["languages"][lang]
            self.assertEqual(row["status"], "verified")
            self.assertEqual(row["eligible_authors"], n)
            self.assertEqual(row["overall"]["local"]["questions"], 144 * n)
            self.assertEqual(row["overall"]["local"]["correct"], 72 * n)
            self.assertEqual(row["overall"]["ledger"]["paths"], 768 * n)
            self.assertEqual(row["layout_sensitivity"]["opposite_valid"], 72 * n)
            for role in ("authors", "readers"):
                for code in panel._study(self.root / f"study-{lang}")[role]:
                    self.assertNotIn(code, str(report))
        self.invoke(stamp, 2, "different-reader")
        overwrite(self.zh / "report.json", {})
        self.invoke(stamp, 2)

    def test_no_substituting_for_an_empty_fold(self):
        stamp = fieldwork.prepare(self.root)
        seal(self.zh, exclude=2)
        summary = self.invoke(stamp, 1)["languages"]
        self.assertEqual(summary["zh"], {"status": "empty_holdout", "eligible_authors": 0})
        self.assertEqual(summary["en"]["status"], "pending_panel")
        robustness.prepare(self.zh / "holdout", panel=self.zh, fold="dev")
        self.invoke(stamp, 2)

    def test_rehearsal_and_premature_material(self):
        stamp = fieldwork.prepare(self.root, practice=True)
        seal(self.zh)
        report = self.invoke(stamp, 1)
        self.assertEqual(report["mode"], "practice")
        self.assertEqual(report["languages"]["zh"]["status"], "rehearsal")
        self.assertNotIn("overall", report["languages"]["zh"])
        robustness.prepare(self.zh / "holdout", demo=True)
        self.invoke(stamp, 2)

    def test_pending_packet_answers_scores_and_conflicts(self):
        stamp = fieldwork.prepare(self.root)
        seal(self.zh)
        self.assertEqual(
            self.invoke(stamp, 1)["languages"]["zh"]["status"], "pending_packet"
        )
        folder = self.zh / "holdout"
        key = robustness.prepare(folder, panel=self.zh, fold="holdout")["key_sha256"]
        self.assertEqual(
            self.invoke(stamp, 1)["languages"]["zh"]["status"], "pending_answers"
        )
        reply = answers(folder)
        path = folder / "answers.json"
        overwrite(path, reply | {"answers": reply["answers"][:-1]})
        with self.assertRaises(ValueError):
            holdout._packet(folder, READER, key)
        overwrite(path, reply)
        self.assertEqual(
            self.invoke(stamp, 1)["languages"]["zh"]["status"], "pending_scores"
        )
        scores = folder / "scores.json"
        overwrite(scores, robustness.score(folder, reply, baseline=reply))
        with self.assertRaises(ValueError):
            holdout._packet(folder, READER, key)
        actual = robustness.score(folder, reply)
        overwrite(scores, actual)
        partial = self.invoke(stamp, 1)
        self.assertEqual(partial["languages"]["zh"]["status"], "verified")
        self.assertEqual(partial["languages"]["en"]["status"], "pending_panel")
        self.assertFalse(partial["verified"])
        actual["overall"]["ledger"]["complete"] += 1
        overwrite(scores, actual)
        with self.assertRaises(ValueError):
            holdout._packet(folder, READER, key)
        path.rename(folder / "missing")
        with self.assertRaises(ValueError):
            holdout._packet(folder, READER, key)

    def test_reference_reader_needs_the_matching_local_log_even_before_scoring(self):
        folder = self.root / "synthetic"
        manifest = robustness.prepare(folder, demo=True, domain="message", language="zh")
        expected = manifest["key_sha256"]
        packet = robustness.load(folder / "questions.json")
        with patch.object(reader, "_engine", return_value=lambda text: "A"):
            submitted = reader.run(packet, "unused", folder / "answers.json")
        log = folder / "answers.log.jsonl"
        held = folder / "held"
        log.rename(held)
        with self.assertRaises(FileNotFoundError):
            holdout._packet(folder, reader.ID, expected)
        held.rename(log)
        self.assertEqual(
            holdout._packet(folder, reader.ID, expected)["status"], "pending_scores"
        )
        robustness.save(folder / "scores.json", robustness.score(folder, submitted))
        self.assertEqual(holdout._packet(folder, reader.ID, expected)["status"], "verified")
        log.write_text(
            log.read_text(encoding="utf8").replace(',"A"]', ',"B"]', 1), encoding="utf8"
        )
        with self.assertRaisesRegex(ValueError, "differ from the log"):
            holdout._packet(folder, reader.ID, expected)

    def test_self_consistent_lookalikes_still_conflict_with_registration(self):
        fieldwork.prepare(self.root)
        seal(self.zh)
        source = self.zh / "holdout"
        frozen = robustness.prepare(source, panel=self.zh, fold="holdout")
        expected = holdout._expected_key(self.zh, 2)
        self.assertEqual(expected, frozen["key_sha256"])
        key = robustness.load(source / "private/key.json")
        rows = key["rows"]
        one = rows[0]["author"]
        flipped = [dict(row, value="yes" if row["value"] == "no" else "no") for row in rows]
        for name, changes in {
            "swapped-labels": {"rows": flipped},
            "cherry-picked": {"rows": [r for r in rows if r["domain"] == "calendar"]},
            "writer": {"rows": [r for r in rows if r["author"] == one]},
            "repeat": {"repeats": 2},
            "other-batch": {"pool_sha256": "a" * 64},
            "other-fold": {"fold": "dev"},
        }.items():
            with self.subTest(name=name):
                altered = key | changes
                if "rows" in changes:
                    altered["pool_sha256"] = digest(altered["rows"])
                manifest, packet, _ = robustness_bank._rebuild(altered)
                if name == "swapped-labels":
                    self.assertEqual(manifest["packet_sha256"], frozen["packet_sha256"])
                folder = self.root / name
                robustness.save(folder / "private/key.json", altered)
                robustness.save(folder / "questions.json", packet)
                robustness.save(folder / "manifest.json", manifest)
                self.assertEqual(robustness.study(folder)[0], manifest)
                with self.assertRaisesRegex(ValueError, "registered holdout"):
                    holdout._packet(folder, READER, expected)
