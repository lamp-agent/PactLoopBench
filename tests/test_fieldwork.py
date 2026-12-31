"""The organizer sees counts, never a programmatic claim of a human release."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from pactloop import bench, fieldwork, panel
from pactloop.data import digest
from tests.test_bench import invoke
from tests.test_panel import fake_authors, fake_readers


class Fieldwork(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "organizer"

    def test_empty_field_is_not_a_pass(self):
        stamp = fieldwork.prepare(self.root)
        args = ("fieldwork", self.root, "--expect-registration", stamp)
        data = json.loads(invoke(*args))
        self.assertEqual(data["status"], "collecting")
        self.assertEqual(data["teams"]["attempts"], 0)
        self.assertEqual(data["distribution"], "unsealed")
        self.assertEqual(data["panels"]["zh"]["authors_expected"], 4)
        self.assertEqual(data["panels"]["en"]["readers"], 0)
        self.assertEqual(data["holdout_available"], {"en": False, "zh": False})
        self.assertEqual(data, json.loads(invoke(*args, "--require-counts", expect=1)))
        invoke("fieldwork", self.root, "--expect-registration", "0" * 64, expect=2)
        for folder in ("study-en", "study-zh"):
            for code in panel._study(self.root / folder)["authors"]:
                self.assertNotIn(code, str(data))
        with self.assertRaises(FileExistsError):
            fieldwork.prepare(self.root)
        team = next((self.root / "trial/teams").iterdir())
        (team / "assignment.json").write_text("{}", encoding="utf8")
        invoke(*args, expect=2)

    def test_same_reports_in_a_rehearsal_can_never_count(self):
        stamp = fieldwork.prepare(self.root, practice=True)
        for lang in ("zh", "en"):
            path = self.root / f"study-{lang}"
            fake_authors(path)
            panel.blind(path)
            fake_readers(path)
            panel.score(path, path / "report.json")
        data = fieldwork.status(self.root, stamp)
        self.assertEqual(data["status"], "rehearsal")
        self.assertFalse(data["field_counts_met"])
        self.assertTrue(data["panels"]["zh"]["verified"])
        self.assertFalse(any(data["holdout_available"].values()))
        reported = json.dumps(data)
        self.assertNotIn("Test only", reported)
        self.assertNotIn("answers", reported)
        report = self.root / "study-en/report.json"
        report.write_text("{}", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "Aggregate"):
            fieldwork.status(self.root)

    def test_registered_team_and_language_bindings(self):
        fieldwork.prepare(self.root, practice=True)
        path = self.root / "registration.json"
        setup = bench.read(path)
        setup.pop("sha256")
        for modified, match in (
            (setup | {"registry": "x" * 64}, "Trial"),
            (
                setup | {"studies": dict.fromkeys(("zh", "en"), setup["studies"]["en"])},
                "registration",
            ),
            (setup | {"studies": dict.fromkeys(("zh", "en"))}, "registration"),
        ):
            path.write_text(
                json.dumps(modified | {"sha256": digest(modified)}), encoding="utf8"
            )
            with self.assertRaisesRegex(ValueError, match):
                fieldwork.status(self.root)
