"""Check the organizer and team distribution boundaries on a new local archive."""

import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from examples import field_kits as kits
from pactloop import fieldwork


class OfflineDistribution(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.wheel = self.folder / kits.WHEEL
        self.out = self.folder / "trial.zip"
        with ZipFile(self.wheel, "x") as z:
            for f in (kits.ROOT / "pactloop").iterdir():
                if f.suffix in (".py", ".json"):
                    z.write(f, f"pactloop/{f.name}")

    def test_anonymous_separate_trial_packets_and_empty_studies(self):
        stamp = kits.build(self.out, self.wheel, practice=True)
        organizer = self.folder / "organizer"
        with ZipFile(self.out) as z:
            z.extractall(organizer)
            self.assertIn("trial/returns/", z.namelist())
            codes = json.loads(z.read("trial/registry.json"))["teams"]
            for code in codes:
                with ZipFile(
                    io.BytesIO(z.read(f"packets/practice-team-{code}.zip"))
                ) as team:
                    self.assertEqual(
                        {name for name in team.namelist() if not name.startswith("docs/")},
                        {
                            "START.txt",
                            "assignment.json",
                            "reference.json",
                            "LICENSE",
                            kits.WHEEL,
                        },
                    )
                    for file in (
                        "wire",
                        "quickstart",
                        "quickstart.zh-CN",
                        "teams",
                        "teams.zh-CN",
                    ):
                        self.assertIn(f"docs/{file}.md", team.namelist())
                    self.assertEqual(team.read(kits.WHEEL), self.wheel.read_bytes())
                    self.assertEqual(json.loads(team.read("assignment.json"))["code"], code)
                    self.assertEqual(
                        z.read(f"trial/teams/{code}/reference.json"),
                        team.read("reference.json"),
                    )
                    self.assertIn(code, team.read("START.txt").decode())
                    for other in set(codes) - {code}:
                        self.assertNotIn(other.encode(), team.read("assignment.json"))
        result = fieldwork.status(organizer, stamp)
        self.assertEqual(result["teams"]["mode"], "practice")
        for lang in ("zh", "en"):
            path = organizer / f"study-{lang}"
            self.assertEqual(len(list((path / "authors/forms").glob("*.html"))), 4)
            self.assertTrue((path / "authors/returns").is_dir())
            self.assertFalse((path / "readers").exists())
        with self.assertRaisesRegex(ValueError, "new output"):
            kits.build(self.out, self.wheel)

    def test_old_wheel_rejected_before_issuing_a_study(self):
        with ZipFile(self.wheel, "a") as z:
            z.writestr("pactloop/retired.py", "")
        with self.assertRaisesRegex(ValueError, "differs"):
            kits.build(self.out, self.wheel)
        self.assertFalse(self.out.exists())
