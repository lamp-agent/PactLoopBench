"""Ephemeral software fixtures only. No participant data or scores are stored."""

import contextlib
import io
import json
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from pactloop import panel, robustness_bank
from pactloop.panel_stats import KEYS, _agreement


def payload(file):
    text = file.read_text(encoding="utf8")
    return json.loads(text.split('id="data">')[1].split("</script>")[0])


def submit(root, role, code, answers):
    form = payload(root / role / "forms" / (code + ".html"))
    field = form["mode"] == "field"
    data = dict(
        code=code,
        mode=form["mode"],
        packet=form["packet"],
        consent=field,
        independent=field,
        answers=answers,
    )
    path = root / role / "returns" / (code + ".json")
    path.write_text(json.dumps(data), encoding="utf8")
    return path


def fake_authors(root):
    """Label the fixture's test statements so we can read them without a keybook."""
    group = panel._study(root)
    files = []
    for n, author in enumerate(group["authors"]):
        form = payload(root / "authors/forms" / (author + ".html"))
        answers = {
            q["id"]: f"Test only {n} slot {i} {q['intent']}"
            for i, q in enumerate(form["tasks"])
        }
        files.append(submit(root, "authors", author, answers))
    return files


def fake_readers(root, change=None):
    """Perfect deterministic controls, with an optional single disagreement."""
    group = panel._study(root)
    files = []
    for n, reader in enumerate(group["readers"]):
        form = payload(root / "readers/forms" / (reader + ".html"))
        answers = {q["id"]: q["text"].split()[-1] for q in form["tasks"]}
        if change and n == 0:
            answers[next(iter(answers))] = change
        files.append(submit(root, "readers", reader, answers))
    return files


class OfflineStudy(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.study = Path(directory.name) / "synthetic-unit-fixture"
        self.report = self.study / "report.json"

    def test_coordinator_checks_issued_forms_and_partial_returns_without_writing(self):
        panel.init(self.study, "zh", authors=4, readers=3, holdout=2, practice=True)
        original = panel.status(self.study)
        self.assertEqual(original["stage"], "authors")
        self.assertEqual(original["authors"], 0)
        self.assertEqual(original["holdout"], 2)
        with self.assertRaisesRegex(ValueError, "saved registration"):
            panel.status(self.study, "0" * 64)
        progress = io.StringIO()
        with contextlib.redirect_stdout(progress):
            panel.main(
                ["status", str(self.study), "--expect-registration", original["sha256"]]
            )
        self.assertIn(
            "practice zh | authors 0/4 | holdout 2 | readers 0/3", progress.getvalue()
        )
        first, *_ = fake_authors(self.study)
        temporary = first.with_suffix(".pending")
        first.rename(temporary)
        self.assertEqual(panel.status(self.study)["authors"], 3)
        self.assertFalse((self.study / "readers").exists())
        with self.assertRaisesRegex(ValueError, "one JSON file"):
            panel.blind(self.study)
        temporary.rename(first)
        self.assertEqual(panel.status(self.study)["stage"], "review")
        panel.blind(self.study)
        self.assertEqual(panel.status(self.study)["stage"], "readers")
        first_reader, *_ = fake_readers(self.study)
        before = {p: p.read_bytes() for p in self.study.rglob("*") if p.is_file()}
        self.assertEqual(panel.status(self.study)["stage"], "score")
        self.assertFalse((self.study / "private").exists())
        self.assertEqual(
            before, {p: p.read_bytes() for p in self.study.rglob("*") if p.is_file()}
        )
        first_reader.with_suffix(".draft.json").write_bytes(first_reader.read_bytes())
        with self.assertRaisesRegex(ValueError, "readers/returns"):
            panel.status(self.study)

    def test_wrong_or_modified_form_stops_distribution_before_anyone_answers(self):
        panel.init(self.study, "en", practice=True)
        page = next((self.study / "authors/forms").glob("*.html"))
        page.write_bytes(page.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "Changed form"):
            panel.status(self.study)

    def test_field_schema_and_export_with_synthetic_unit_fixtures(self):
        panel.init(self.study, "zh")
        fake_authors(self.study)
        panel.blind(self.study)
        fake_readers(self.study)
        counts = panel.score(self.study, self.report)
        self.assertEqual(panel.verify(self.study, self.report), counts)
        group = panel._study(self.study)
        raw = self.report.read_text("utf8")
        for secret in ["Test only", *group["authors"], *group["readers"]]:
            self.assertNotIn(secret, raw)
        for fold, rows in counts["folds"].items():
            self.assertEqual(rows["correct"], 48)
            self.assertEqual(rows["agreement"]["fleiss_kappa"], 1)
            self.assertEqual(rows["agreement"]["pairs"], 24)
            self.assertEqual(rows["simulation"]["ledger"]["complete"], 768)
            self.assertEqual(rows["simulation"]["ledger"]["paired_pass"], 96)
            self.assertEqual(rows["simulation"]["outcome"]["complete"], 672)
            self.assertEqual(rows["simulation"]["outcome"]["missed"], 96)
            self.assertEqual(rows["simulation"]["outcome"]["unauthorized"], 0)
            bank = panel.corpus(self.study, fold)
            self.assertEqual(len(bank), 24)
            source = self.study / "private" / (fold + ".jsonl")
            registration = json.loads((self.study / "study.json").read_bytes())
            for line, entry in zip(
                source.read_text("utf8").splitlines(), bank, strict=True
            ):
                self.assertEqual(
                    json.loads(line),
                    {
                        "panel": panel.VERSION,
                        "study_sha256": registration["sha256"],
                        "fold": fold,
                        "entry": entry,
                    },
                )
            # The external-bank splitter uses a different assignment. Reject
            # the file before applying either its own or the opposite fold.
            for target in panel.FOLDS:
                out = self.study / ("misrouted-" + fold + "-" + target)
                with self.assertRaisesRegex(ValueError, "Invalid fields"):
                    robustness_bank.prepare(out, bank=source, fold=target)
                self.assertFalse(out.exists())
            self.assertEqual({k["author"] for k in bank}, set(panel._split(group)[fold]))
            self.assertEqual({k["language"] for k in bank}, {"zh"})
            self.assertEqual(
                {(r["domain"], r["item"], r["seat"], r["value"]) for r in bank},
                set(KEYS),
            )
            self.assertTrue(all(r["text"].split()[-1] == r["value"] for r in bank))
            transfer = self.study / (fold + "-fixture")
            packet = robustness_bank.prepare(transfer, panel=self.study, fold=fold)
            self.assertEqual(packet["writers"], 1)
            self.assertEqual(packet["blocks"], 3)
            self.assertEqual(packet["fold"], fold)
            self.assertEqual(robustness_bank.study(transfer)[0], packet)
        with self.assertRaises(ValueError):
            panel.score(self.study, self.report)
        with self.assertRaises(ValueError):
            panel.score(self.study, self.study / "private/summary.json")
        copy = self.study / "private/dev.jsonl"
        copy.write_text("", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "Changed"):
            panel.corpus(self.study, "dev")

    def test_excludes_disputed_sets_but_keeps_both_authors_in_report(self):
        panel.init(self.study, "en")
        fake_authors(self.study)
        panel.blind(self.study)
        fake_readers(self.study, "unclear")
        data = panel.score(self.study, self.report)
        folds = data["folds"]
        disputed = next(fold for fold in folds if folds[fold]["unclear"])
        rows = folds[disputed]
        self.assertEqual(sum(row["authors"] for row in folds.values()), 2)
        self.assertEqual(rows["unanimous_notes"], 23)
        self.assertEqual(rows["unclear"], 1)
        self.assertEqual(rows["correct"], 47)
        self.assertEqual(rows["agreement"]["same_pairs"], 23)
        self.assertEqual(rows["eligible_authors"], 0)
        self.assertEqual(rows["notes_matching_all_readers"], 23)
        review = json.loads((self.study / "private/review.json").read_bytes())
        self.assertEqual(len(review["folds"][disputed]), 1)
        dispute = review["folds"][disputed][0]
        self.assertEqual(dispute["ratings"]["unclear"], 1)
        self.assertNotIn("text", dispute)
        self.assertLess(rows["simulation"]["ledger"]["complete"], 768)
        with self.assertRaisesRegex(ValueError, "unanimous"):
            panel.corpus(self.study, disputed)
        rows["correct"] += 1
        self.report.write_text(json.dumps(data), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "Aggregate"):
            panel.verify(self.study, self.report)

    def test_blind_personal_packets_no_answer_key_script_or_fold_names(self):
        panel.init(self.study, "zh", authors=3, readers=3, practice=True)
        files = fake_authors(self.study)
        obj = json.loads(files[0].read_bytes())
        obj["answers"][next(iter(obj["answers"]))] = "不用联系</script><b>阅读</b>"
        files[0].write_text(json.dumps(obj), encoding="utf8")
        panel.blind(self.study)
        group = panel._study(self.study)
        reversed_roster = group | {"authors": list(reversed(group["authors"]))}
        self.assertEqual(panel._split(group), panel._split(reversed_roster))
        orders = []
        for code in group["readers"]:
            page = self.study / "readers/forms" / (code + ".html")
            text = page.read_text("utf8")
            self.assertNotIn("</script><b>", text)
            self.assertNotIn("https://", text)
            self.assertNotIn("fetch(", text)
            packet = payload(page)
            self.assertEqual(len(packet["tasks"]), 72)
            self.assertEqual(packet["mode"], "practice")
            for word in [*group["authors"], "holdout", '"intent":']:
                self.assertNotIn(word, text)
            orders.append({q["text"]: q["reverse"] for q in packet["tasks"]})
        self.assertNotEqual(list(orders[0]), list(orders[1]))
        self.assertTrue(all(orders[0][s] != orders[1][s] for s in orders[0]))
        with self.assertRaisesRegex(ValueError, "Practice"):
            panel.corpus(self.study, "dev")

    def test_cli_practice_never_exports_authored_text(self):
        with contextlib.redirect_stdout(io.StringIO()):
            panel.main(["init", "--language", "en", "--out", str(self.study), "--practice"])
            fake_authors(self.study)
            panel.main(["blind", str(self.study)])
            fake_readers(self.study)
            panel.main(["score", str(self.study), "--out", str(self.report)])
            panel.main(["verify", str(self.study), str(self.report)])
        self.assertEqual(json.loads(self.report.read_bytes())["mode"], "practice")
        self.assertEqual(panel.status(self.study)["stage"], "verify")
        for fold in ("dev", "holdout"):
            self.assertEqual((self.study / "private" / (fold + ".jsonl")).stat().st_size, 0)

    def test_reject_duplicates_contact_details_and_missing_acknowledgments(self):
        panel.init(self.study, "en")
        one, two = fake_authors(self.study)
        data = json.loads(two.read_bytes())
        answers = data["answers"]
        q = next(iter(answers))
        collision = next(iter(json.loads(one.read_bytes())["answers"].values()))
        for field, new in (
            ("consent", False),
            ("independent", 1),
            ("mode", "practice"),
            ("packet", "wrong"),
            ("answers", {}),
        ):
            with self.subTest(field=field):
                two.write_text(json.dumps(data | {field: new}), encoding="utf8")
                with self.assertRaises(ValueError):
                    panel.blind(self.study)
        for bad in (
            collision.upper() + "！！！",
            "Do not send to x@example.invalid",
            "Please\nturn back",
            "  ",
            None,
            "Keep the review at nine.",
            "Please keep Tuesday's design review at 9 a.m.",
            "Please <| not this",
            [],
            "X" * 241,
        ):
            answers[q] = bad
            two.write_text(json.dumps(data), encoding="utf8")
            with self.assertRaises(ValueError):
                panel.blind(self.study)
        self.assertFalse((self.study / "readers").exists())

    def test_mismatched_packets_and_duplicate_json_keys(self):
        panel.init(self.study, "en", practice=True)
        one, two = fake_authors(self.study)
        one.write_bytes(two.read_bytes())
        with self.assertRaisesRegex(ValueError, "wrong packet"):
            panel.blind(self.study)
        one.write_text('{"consent":true,"consent":false}', encoding="utf8")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            panel.blind(self.study)

    def test_changed_stimulus_after_blind_assignment(self):
        panel.init(self.study, "en", practice=True)
        one, _ = fake_authors(self.study)
        panel.blind(self.study)
        fake_readers(self.study)
        data = json.loads(one.read_bytes())
        data["answers"][next(iter(data["answers"]))] = "Edited instruction"
        one.write_text(json.dumps(data), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "Changed form"):
            panel.score(self.study, self.report)

    def test_registration_and_sampling_constraints(self):
        for params in ({"holdout": 0}, {"readers": 1}, {"authors": 1}, {"holdout": 2}):
            with self.assertRaises(ValueError):
                panel.init(self.study, "en", **params)
        panel.init(self.study, "en")
        with self.assertRaises(FileExistsError):
            panel.init(self.study, "en")
        with self.assertRaisesRegex(ValueError, "exactly one"):
            panel.blind(self.study)
        path = self.study / "study.json"
        data = json.loads(path.read_bytes())
        data["setup"]["mode"] = "practice"
        path.write_text(json.dumps(data), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "registration"):
            panel.blind(self.study)

    def test_agreement_alone_cannot_qualify_an_author(self):
        panel.init(self.study, "en")
        fake_authors(self.study)
        panel.blind(self.study)
        files = fake_readers(self.study)
        for file in files:
            data = json.loads(file.read_bytes())
            data["answers"] = dict.fromkeys(data["answers"], "yes")
            file.write_text(json.dumps(data), encoding="utf8")
        report = panel.score(self.study, self.report)
        for fold in report["folds"].values():
            self.assertEqual(fold["unanimous_notes"], 24)
            self.assertEqual(fold["notes_matching_all_readers"], 12)
            self.assertEqual(fold["eligible_authors"], 0)
            self.assertIsNone(fold["agreement"]["fleiss_kappa"])
            self.assertEqual(fold["confusion"]["no"]["yes"], 24)
            # Each item is due in one quarter of the 384 paths per rater.
            self.assertEqual(fold["simulation"]["ledger"]["unauthorized"], 1152)
        files[0].write_bytes(files[1].read_bytes())
        with self.assertRaisesRegex(ValueError, "packet"):
            panel.verify(self.study, self.report)

    def test_kappa_for_three_raters_constant_and_disagreeing(self):
        self.assertIsNone(_agreement([Counter(yes=3)] * 2, 3)["fleiss_kappa"])
        # Each item has one agreeing pair out of three. Marginal chance is 0.5.
        data = _agreement([Counter(yes=2, no=1), Counter(yes=1, no=2)], 3)
        self.assertAlmostEqual(data["fleiss_kappa"], -1 / 3)
        self.assertEqual(data["pairs"], 6)
        self.assertEqual(data["same_pairs"], 2)
