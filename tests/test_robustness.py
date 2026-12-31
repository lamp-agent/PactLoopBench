"""Check packet isolation, replay and the units of analysis independently."""

import io
import json
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from examples import pact_inputs, pact_variants
from pactloop import robustness as suite
from pactloop import robustness_bank as bank
from pactloop import robustness_stats as stats

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "pact"


def examples(author, marker, domain="message", language="en"):
    """Synthetic parser fixtures with a distinct visible string for each slot."""
    rows = []
    for i, (seat, item, value) in enumerate(
        product(("left", "right"), "ab", ("yes", "no"))
    ):
        rows.append(
            dict(
                author=author,
                language=language,
                domain=domain,
                item=item,
                seat=seat,
                value=value,
                text=f"Example {marker}{i}.",
            )
        )
    return rows


def write_bank(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def perfect(packet, jobs):
    letters = []
    for query in packet["questions"]:
        _, _, layout, _, events, item = jobs[query["id"]]
        approve = dict(events)[item] == "yes"
        letters.append(("AB" if approve else "BA")[layout])
    return suite.answer_packet(packet, "ideal-test", letters)


class Workdir(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.root = self.tmp / "study"
        self.custom = self.tmp / "local.jsonl"


class Grouping(Workdir):
    def test_author_partition_and_prompt_ids_do_not_depend_on_row_order(self):
        data = (
            examples("writer1", "D")
            + examples("writer6", "H")
            + examples("writer6", "Z", domain="booking", language="zh")
        )
        self.assertEqual((bank.split("writer1"), bank.split("writer6")), ("dev", "holdout"))
        write_bank(self.custom, data)
        dev = suite.prepare(self.tmp / "dev", bank=self.custom, fold="dev")
        first = suite.prepare(self.root, bank=self.custom, fold="holdout")
        write_bank(self.custom, reversed(data))
        second = suite.prepare(self.tmp / "again", bank=self.custom, fold="holdout")
        self.assertEqual(first, second)
        self.assertEqual((dev["blocks"], first["blocks"], first["writers"]), (1, 2, 1))
        key = bank.load(self.root / "private" / "key.json")
        other = bank.load(self.tmp / "dev" / "private" / "key.json")
        self.assertEqual(key["pool_sha256"], other["pool_sha256"])
        self.assertEqual({row["author"] for row in key["rows"]}, {"writer6"})
        packet = bank.load(self.root / "questions.json")
        self.assertEqual(set(packet), {"protocol", "sha256", "questions"})
        self.assertNotIn("writer", json.dumps(packet))
        self.assertTrue(
            all(set(q) == {"id", "prompt", "seed"} for q in packet["questions"])
        )
        self.assertNotIn("Example D", json.dumps(packet))
        report = suite.score(self.root, suite.answer_packet(packet, "test", ["B"] * 96))
        self.assertNotIn("writer6", json.dumps(report))
        self.assertNotIn("Example H", json.dumps(report))
        self.assertNotIn("public_sets", report)

    def test_relabeling_is_visible_in_the_local_key_but_not_in_blind_questions(self):
        # Both opposite decisions are always asked. Swapping the intended labels
        # leaves the complete set of visible prompts unchanged.
        data = examples("writer1", "W")
        write_bank(self.custom, data)
        first = suite.prepare(self.root, bank=self.custom, fold="dev")
        data[0]["text"], data[1]["text"] = data[1]["text"], data[0]["text"]
        write_bank(self.custom, data)
        changed = self.tmp / "swapped"
        second = suite.prepare(changed, bank=self.custom, fold="dev")
        self.assertEqual(first["packet_sha256"], second["packet_sha256"])
        self.assertNotEqual(first["key_sha256"], second["key_sha256"])
        _, packet, jobs = bank.study(self.root)
        answers = perfect(packet, jobs)
        with self.assertRaisesRegex(ValueError, "Different study key"):
            suite.score(changed, answers, expect_key=first["key_sha256"])

    def test_check_duplicates_in_unselected_folds_before_filtering(self):
        a, b = examples("writer1", "D"), examples("writer6", "H", language="zh")
        b[0]["text"] = "ＥＸＡＭＰＬＥ　d0！！！"
        write_bank(self.custom, a + b)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            suite.prepare(self.root, bank=self.custom, fold="dev", language="en")
        self.assertFalse(self.root.exists())

    def test_private_banks_cannot_recycle_published_statements(self):
        self.assertEqual(
            bank.PUBLISHED,
            {bank.fingerprint(text) for text in pact_variants.bank().values()},
        )
        for text in (
            "keep the review at nine!",
            "入口指引先留在草稿箱",
            next(iter(pact_variants.bank().values())),
        ):
            rows = examples("writer6", "A")
            rows[0]["text"] = text
            write_bank(self.custom, rows)
            with self.assertRaisesRegex(ValueError, "published"):
                suite.prepare(self.root, bank=self.custom, fold="holdout")

    def test_invalid_banks_and_empty_selection(self):
        sample = examples("writer1", "X")
        for replacement in (
            {"language": "es"},
            {"seat": 1},
            {"value": "approve"},
            {"item": "c"},
            {"text": "Name@example.invalid"},
            {"text": "<|im_start|>"},
            {"text": "Two\nlines"},
            {"extra": 1},
            {"author": "Writer1"},
            {"item": "b"},
        ):
            write_bank(self.custom, [dict(sample[0], **replacement)] + sample[1:])
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                suite.prepare(self.root, bank=self.custom, fold="dev")
        write_bank(self.custom, sample[:7])
        with self.assertRaisesRegex(ValueError, "eight"):
            suite.prepare(self.root, bank=self.custom, fold="dev")
        write_bank(self.custom, sample)
        with self.assertRaisesRegex(ValueError, "Empty selection"):
            suite.prepare(self.root, bank=self.custom, fold="holdout")
        with self.assertRaisesRegex(ValueError, "private folds"):
            suite.prepare(self.root, demo=True, fold="holdout")
        with self.assertRaises(ValueError):
            suite.prepare(self.root, demo=True, repeats=True)
        self.custom.write_text('{"id":1,"id":2}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
            suite.prepare(self.root, bank=self.custom, fold="dev")
        self.assertFalse(self.root.exists())

    def test_practice_panel_cannot_become_a_real_split(self):
        from pactloop import panel

        trial = self.tmp / "practice"
        panel.init(trial, language="en", practice=True)
        with self.assertRaisesRegex(ValueError, "Practice"):
            suite.prepare(self.root, panel=trial, fold="dev")


class PublishedCheck(Workdir):
    def test_original_questions_reproduce_bilingual_raw_27b_decisions(self):
        manifest = suite.prepare(self.root, demo=True)
        self.assertEqual(manifest["questions"], 288)
        self.assertEqual(
            manifest["packet_sha256"],
            "2e127754e38dc8ef3ecd6805a3077d2f40bcb2d405d17c1881b6b2eb52d3411d",
        )
        packet = bank.load(self.root / "questions.json")
        existing = {}
        for lang in ("zh", "en"):
            raw = bank.load(RESULTS / "qwen27b" / lang / "choices.json")["raw"]
            for ((text, _), _), letter in zip(pact_inputs.plan(lang), raw, strict=True):
                existing[text] = letter
        answers = suite.answer_packet(
            packet, "qwen27b", [existing[q["prompt"]] for q in packet["questions"]]
        )
        report = suite.score(self.root, answers)
        published = bank.load(RESULTS / "models.json")["models"]["qwen27b"]
        for lang, method in product(("en", "zh"), ("carry", "outcome", "ledger")):
            data = report["by_language"][lang][method]
            self.assertEqual(data, {k: published[lang][method]["all"][k] for k in data})

    def test_reworded_isolated_prompts_reproduce_public_ledger_scores(self):
        manifest = suite.prepare(self.root, public=ROOT / "data" / "pact")
        self.assertEqual(manifest["questions"], 864)
        self.assertEqual(
            manifest["packet_sha256"],
            "b436bdbaa6a96e7f4f2a341a3d5d18d655ae76a258ba28cea922c8d6ed01f380",
        )
        packet = bank.load(self.root / "questions.json")
        existing = {}
        for lang in ("en", "zh"):
            raw = bank.load(RESULTS / "reword" / "qwen3b" / lang / "choices.json")["raw"]
            for ((text, _), _), letter in zip(pact_variants.plan(lang), raw, strict=True):
                existing[text] = letter
        # The published reword study asked no intake questions. Mark them invalid.
        answers = suite.answer_packet(
            packet, "partial", [existing.get(q["prompt"]) for q in packet["questions"]]
        )
        report = suite.score(self.root, answers)
        self.assertEqual(report["overall"]["local"]["invalid"], 576)
        published = bank.load(RESULTS / "reword" / "results.json")["scores"]
        for key, group in report["public_sets"].items():
            voice, lang = key.split("/")
            want = published[lang]["qwen3b"][voice]
            self.assertEqual(group["ledger"], {k: want[k] for k in group["ledger"]})
            self.assertEqual(group["local"]["isolated_correct"], want["local_correct"])
            self.assertEqual(group["carry"]["complete"], 0)
        self.assertEqual(len(report["public_sets"]), 6)


class Contrasts(Workdir):
    def test_perfect_reader_and_answer_order_control(self):
        suite.prepare(self.root, demo=True, domain="message", language="zh")
        _, packet, jobs = bank.study(self.root)
        answers = perfect(packet, jobs)
        control = suite.answer_packet(packet, "first", ["A"] * 48)
        report = suite.score(self.root, answers, control)
        # Each layout has 128 paths. With no individual memory the queue
        # drops an item for 16 of them, even when the reader is perfect.
        self.assertEqual(report["overall"]["carry"]["complete"], 256)
        self.assertEqual(report["overall"]["outcome"]["complete"], 224)
        self.assertEqual(report["overall"]["outcome"]["missed"], 32)
        self.assertEqual(report["carry_minus_outcome"]["completion"]["mean_delta"], 0.125)
        self.assertEqual(
            report["carry_minus_outcome"]["missed_per_due"]["mean_delta"], -0.25
        )
        self.assertIsNone(report["carry_minus_outcome"]["completion"]["writer_bootstrap95"])
        self.assertEqual(report["repeat_sensitivity"]["pairs"], 0)
        self.assertEqual(report["baseline_overall"]["local"]["correct"], 24)
        self.assertEqual(report["baseline_overall"]["carry"]["unauthorized"], 192)
        self.assertEqual(report["baseline_overall"]["carry"]["missed"], 64)
        self.assertEqual(
            report["reader_minus_baseline"]["carry"]["unauthorized_per_forbidden"][
                "mean_delta"
            ],
            -0.5,
        )
        self.assertEqual(
            report["reader_minus_baseline"]["ledger"]["missed_per_due"]["mean_delta"], -0.5
        )

    def test_every_seed_and_layout_comparison_includes_failure_counts(self):
        suite.prepare(self.root, demo=True, domain="message", language="en", repeats=3)
        _, packet, jobs = bank.study(self.root)
        answers = perfect(packet, jobs)
        invalid = False
        for row in answers["answers"]:
            if jobs[row["id"]][1] == 43:
                row["letter"] = "B" if row["letter"] == "A" else "A"
            if not invalid and jobs[row["id"]][1] == 44:
                row["letter"] = None
                invalid = True
        score = suite.score(self.root, answers)
        self.assertEqual(score["by_seed"]["42"]["local"]["correct"], 48)
        self.assertEqual(score["by_seed"]["43"]["local"]["correct"], 0)
        self.assertEqual(score["by_seed"]["44"]["local"]["correct"], 47)
        self.assertEqual(
            score["layout_sensitivity"],
            {"pairs": 72, "opposite_valid": 0, "with_invalid": 1},
        )
        self.assertEqual(
            score["repeat_sensitivity"],
            {"pairs": 144, "opposite_valid": 95, "with_invalid": 2},
        )
        self.assertEqual(score["carry_minus_outcome"]["completion"]["writers"], 1)

    def test_resampling_unit_is_the_whole_writer(self):
        def rate(n, hits):
            return dict(
                paths=n,
                complete=hits,
                due=n,
                missed=0,
                unauthorized=0,
                paired_pass=n,
                paired_total=n,
            )

        a = {i: rate(1, 0) for i in range(5)}
        b = a.copy()
        a[0] = rate(10, 0)
        b[0] = rate(10, 10)
        pair = stats._contrast(a, b, public=False)["completion"]
        self.assertEqual(pair["mean_delta"], 0.2)
        self.assertEqual(pair["writer_bootstrap95"], [0, 0.6])
        self.assertEqual(pair["tied"], 4)
        self.assertEqual(pair["higher"], 1)
        self.assertIsNone(
            stats._contrast(a, b, public=True)["completion"]["writer_bootstrap95"]
        )


class Integrity(Workdir):
    def setUp(self):
        super().setUp()
        suite.prepare(self.root, demo=True, domain="booking", language="en")
        self.packet = bank.load(self.root / "questions.json")
        self.answers = suite.answer_packet(self.packet, "stub", ["A"] * 48)

    def test_packet_cannot_cross_studies_or_drop_failures(self):
        for bad in (
            dict(self.answers, packet_sha256="fake"),
            dict(self.answers, answers=self.answers["answers"][:-1]),
            dict(self.answers, reader="/local/file"),
            dict(self.answers, answers=self.answers["answers"] * 2),
            dict(
                self.answers,
                answers=[{"id": "0", "letter": "B"}] + self.answers["answers"][1:],
            ),
        ):
            with self.assertRaises(ValueError):
                suite.score(self.root, bad)
        for bad in (["Z"] * 48, ["A"] * 49, ["B"] * 47):
            with self.assertRaises(ValueError):
                suite.answer_packet(self.packet, "stub", bad)

    def test_replay_rejects_every_modified_artifact(self):
        report = suite.score(self.root, self.answers)
        self.answers["answers"].reverse()
        suite.verify(
            self.root, self.answers, report, expect_key=report["study"]["key_sha256"]
        )
        with self.assertRaisesRegex(ValueError, "Different study key"):
            suite.verify(self.root, self.answers, report, expect_key="0" * 64)
        fake = deepcopy(report)
        fake["overall"]["outcome"]["unauthorized"] -= 1
        with self.assertRaisesRegex(ValueError, "differs"):
            suite.verify(self.root, self.answers, fake)
        for name in ("manifest.json", "questions.json", "private/key.json"):
            path = self.root / name
            original = path.read_bytes()
            body = bank.load(path)
            body["extra"] = "changed"
            path.write_text(json.dumps(body), encoding="utf-8")
            with self.assertRaises(ValueError):
                suite.verify(self.root, self.answers, report)
            path.write_bytes(original)

    def test_cli_with_one_blind_answer_file(self):
        q = str(self.root / "questions.json")
        a = str(self.tmp / "a.json")
        r = str(self.tmp / "result.json")
        out = io.StringIO()
        with redirect_stdout(out):
            suite.main(["respond", q, "--out", a])
            suite.main(["score", str(self.root), a, "--out", r])
            suite.main(["verify", str(self.root), a, r])
        self.assertIn("Verified", out.getvalue())
        self.assertEqual(bank.load(r)["layout_sensitivity"]["opposite_valid"], 24)
        with self.assertRaises(FileExistsError):
            suite.save(a, self.answers)
