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
            version = kits.__version__
            meta = f"pactloopbench-{version}.dist-info/"
            z.writestr(meta + "METADATA", f"Name: pactloopbench\nVersion: {version}\n")
            z.writestr(meta + "WHEEL", "Wheel-Version: 1.0\nTag: py3-none-any\n")
            z.writestr(
                meta + "entry_points.txt",
                "[console_scripts]\npactloop = pactloop.cli:main\n",
            )
            index = meta + "RECORD"
            z.writestr(index, "".join(name + ",,\n" for name in [*z.namelist(), index]))

    def test_anonymous_separate_trial_packets_and_empty_studies(self):
        stamp = kits.build(self.out, self.wheel, practice=True)
        organizer = self.folder / "organizer"
        with ZipFile(self.out) as z:
            z.extractall(organizer)
            self.assertIn("trial/returns/", z.namelist())
            self.assertEqual(z.read(".gitignore"), b"*\n")
            self.assertIn("docs/holdout.zh-CN.md", z.namelist())
            codes = json.loads(z.read("trial/registry.json"))["teams"]
            for code in codes:
                with ZipFile(
                    io.BytesIO(z.read(f"packets/practice-team-{code}.zip"))
                ) as team:
                    self.assertEqual(
                        {name for name in team.namelist() if not name.startswith("docs/")},
                        {
                            "START.txt",
                            ".gitignore",
                            "assignment.json",
                            "identity.json",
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
                    self.assertEqual(team.read("identity.json"), z.read("identity.json"))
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
        self.assertEqual(result["distribution"], "verified")
        for lang in ("zh", "en"):
            path = organizer / f"study-{lang}"
            self.assertEqual(len(list((path / "authors/forms").glob("*.html"))), 4)
            self.assertTrue((path / "authors/returns").is_dir())
            self.assertFalse((path / "readers").exists())
        with self.assertRaisesRegex(ValueError, "new output"):
            kits.build(self.out, self.wheel)
        a, b, c = sorted((organizer / "packets").glob("*.zip"))
        original = c.read_bytes()
        c.write_bytes(a.read_bytes())
        with self.assertRaisesRegex(ValueError, "changed after registration"):
            fieldwork.status(organizer, stamp)
        c.write_bytes(original)
        b.rename(b.with_suffix(".pending"))
        with self.assertRaisesRegex(ValueError, "three original"):
            fieldwork.status(organizer, stamp)

    def test_source_files_with_no_metadata_are_not_an_installable_wheel(self):
        path = self.folder / "bad" / kits.WHEEL
        path.parent.mkdir()
        with ZipFile(self.wheel) as src, ZipFile(path, "x") as dst:
            for name in src.namelist():
                if name.startswith("pactloop/"):
                    dst.writestr(name, src.read(name))
        with self.assertRaisesRegex(ValueError, "wheel metadata"):
            kits.check_wheel(path)

    def test_bilingual_start_pages_keep_team_and_organizer_roles_apart(self):
        for practice in (True, False):
            root = self.folder / str(practice)
            stamp = fieldwork.prepare(root, practice=practice)
            intro = kits.start_page(root, True)
            self.assertIn(stamp, intro)
            self.assertNotIn("acceptance finish", intro)
            self.assertIn("docs/coordinator.zh-CN.html", intro)
            self.assertIn("docs/coordinator.html", intro)
            teams = list((root / "trial/teams").iterdir())
            for team in teams:
                page = kits.start_page(team, False)
                self.assertNotIn("<script", page)
                self.assertNotIn(stamp, page)
                self.assertIn("docs/teams.html", page)
                self.assertIn("docs/teams.zh-CN.html", page)
                self.assertIn("acceptance start .", page)
                self.assertEqual("--confirm" in page, not practice)
                self.assertEqual("Practice only" in page, practice)
                for other in teams:
                    self.assertEqual(other.name + ".json" in page, team == other)

    def test_old_wheel_rejected_before_issuing_a_study(self):
        with ZipFile(self.wheel, "a") as z:
            z.writestr("pactloop/retired.py", "")
        with self.assertRaisesRegex(ValueError, "differs"):
            kits.build(self.out, self.wheel)
        self.assertFalse(self.out.exists())
