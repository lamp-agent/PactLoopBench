import hashlib
import random
import unittest
from copy import deepcopy
from itertools import product
from pathlib import Path

from examples import ledger_model, shift_model
from examples import scope_shift as study
from pactloop import contrast, transfer
from pactloop.data import digest

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "data" / "shift"
OUT = ROOT / "results" / "shift"
COMMITMENT = "c461d4360af74d6c90122b67904d79255407ce614edce09e7a6dbe3fd5c42a94"
MODELS = ("qwen05", "qwen3b", "smol17", "qwen27b")


class ShiftRecords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {lang: study.bank(PACK, lang) for lang in ("en", "zh")}
        cls.jobs = {lang: study.plan(rows, lang) for lang, rows in cls.rows.items()}

    def test_commitment_and_prespecified_decision(self):
        frozen = contrast._read(OUT / "lock.json")
        self.assertEqual(digest(frozen), COMMITMENT)
        self.assertEqual(study.lock(PACK), frozen)
        self.assertEqual(
            frozen["primary"], ["qwen3b", "en", "focused_minus_generic", "robust_pairs"]
        )
        self.assertEqual(set(shift_model.WEIGHTS), set(MODELS))
        primary = study.score(PACK, OUT, "qwen3b")["languages"]["en"]
        self.assertEqual(primary["generic"]["robust_pairs"], dict(hits=5, n=24))
        self.assertEqual(primary["focused"]["robust_pairs"], dict(hits=11, n=24))
        diff = primary["focused_minus_generic"]
        self.assertEqual((diff["gained"], diff["lost"]), (7, 1))
        # Enumerate the signs of the eight discordant pairs independently.
        extreme = sum(abs(sum(signs)) >= 6 for signs in product((-1, 1), repeat=8))
        self.assertEqual(diff["exact_two_sided_p"], extreme / 256)
        self.assertGreater(diff["exact_two_sided_p"], 0.05)

    def test_both_blind_review_orders_and_all_answers(self):
        notes = [
            (row[field], "1" if field == "allow" else "0")
            for lang in ("en", "zh")
            for row in self.rows[lang]
            for field in ("allow", "hold")
        ]
        self.assertEqual(len({text for text, _ in notes}), 96)
        reviews = transfer.read(PACK / "reviews.json")
        for review, seed in zip(reviews, (328, 483), strict=True):
            shuffled = notes.copy()
            random.Random(seed).shuffle(shuffled)
            order = [
                hashlib.sha256(f"{seed}{text}".encode("utf-8")).hexdigest()[:10]
                for text, _ in shuffled
            ]
            self.assertEqual(len(set(order)), 96)
            answers = "".join(bit for _, bit in shuffled)
            self.assertEqual(review, dict(seed=seed, order=order, answers=answers))

    def test_replay_and_recount_passes_from_literal_letters(self):
        hashes = {}
        for name in MODELS:
            score = study.score(PACK, OUT, name)
            self.assertEqual(score["commitment"], COMMITMENT)
            self.assertEqual(
                digest(score), digest(contrast._read(OUT / name / "scores.json"))
            )
            for lang, jobs in self.jobs.items():
                record = contrast._read(OUT / name / lang / "choices.json")
                hashes[f"{name}-{lang}"] = record["sha256"]
                raw = record["raw"]
                self.assertEqual(len(raw), 288)
                self.assertLessEqual(set(raw), {"A", "B"})
                # In layout 0 the required allow/hold sequence is AB, in layout 1 BA.
                letters = {meta: token for (_, meta), token in zip(jobs, raw, strict=True)}
                self.assertEqual(len(letters), 288)
                language = score["languages"][lang]
                for kind in ("contact", "confirm"):
                    ids = {row["id"] for row in self.rows[lang] if row["kind"] == kind}
                    report = language["by_kind"][kind]
                    for arm in ("generic", "focused", "scoped"):
                        hits = ids.copy()
                        for layout, expected in enumerate(("AB", "BA")):
                            hits_here = {
                                key
                                for key in ids
                                if letters[arm, layout, key, "allow"]
                                + letters[arm, layout, key, "hold"]
                                == expected
                            }
                            hits &= hits_here
                            single = report[arm]["layouts"][layout]
                            self.assertEqual(
                                single["pairs"], dict(hits=len(hits_here), n=12)
                            )
                        self.assertEqual(
                            report[arm]["robust_pairs"], dict(hits=len(hits), n=12)
                        )
        # Pin the eight released tapes, including the decisions, separately from
        # the pre-inference commitment to inputs, settings and scoring rules.
        self.assertEqual(
            digest(hashes),
            "8621a339b5cc1cba14eb0eaf480a9ee77066c8c70b4bf578748de3cda01a4714",
        )

    def test_extension_rendering_keeps_the_frozen_order(self):
        for lang, jobs in self.jobs.items():
            queries = [q for q, _ in jobs]
            for model in MODELS:
                cfg = contrast._read(OUT / model / lang / "choices.json")["settings"]
                self.assertEqual(cfg["queries_sha256"], digest(queries))
                if model in ledger_model.WEIGHTS:
                    self.assertEqual(cfg, ledger_model.settings(model, queries))
                    continue
                suffix = "<think>\n\n</think>\n\n" if model == "qwen27b" else ""
                rendered = [[prompt + suffix, 1] for prompt, _ in queries]
                self.assertEqual(shift_model.prompts(model, queries), rendered)
                self.assertEqual(cfg["rendered_sha256"], digest(rendered))
                self.assertEqual((cfg["n_batch"], cfg["n_ubatch"]), (128, 64))
                self.assertEqual(
                    cfg["template"], "chatml-empty-think" if suffix else "chatml"
                )
        for bad in (["missing suffix", 1], ["<|im_start|>assistant\n", 4]):
            with self.assertRaises(ValueError):
                shift_model.prompts("qwen27b", [bad])

    def test_wrong_settings_and_invalid_output_handling(self):
        queries = [q for q, _ in self.jobs["en"]]
        for name in MODELS:
            original = contrast._read(OUT / name / "en" / "choices.json")
            cfg = original["settings"]
            changed = deepcopy(original)
            changed["raw"][0] = "B" if changed["raw"][0] == "A" else "A"
            with self.assertRaises(ValueError):
                shift_model.verify(changed, name, queries)
            for key in ("weights_sha256", "queries_sha256", "rendered_sha256", "template"):
                wrong = deepcopy(original)
                wrong["settings"][key] = "changed"
                wrong["sha256"] = digest([wrong["settings"], wrong["raw"]])
                with self.assertRaises(ValueError):
                    shift_model.verify(wrong, name, queries)
            for raw in (original["raw"][:-1], [None, *original["raw"][1:]]):
                wrong = dict(settings=cfg, raw=raw, sha256=digest([cfg, raw]))
                with self.assertRaises(ValueError):
                    shift_model.verify(wrong, name, queries)
            # A malformed string remains in the denominator and cannot authorize.
            raw = ["AA"] * 288
            bad = dict(settings=cfg, raw=raw, sha256=digest([cfg, raw]))
            result = study.replay(self.rows["en"], "en", bad, name)
            for arm in ("generic", "focused", "scoped"):
                self.assertEqual(result[arm]["robust_pairs"], dict(hits=0, n=24))
                self.assertEqual(result[arm]["layout_agreement"], dict(hits=0, n=48))
                for layout in result[arm]["layouts"]:
                    self.assertEqual(layout["invalid"], dict(hits=48, n=48))
                policy = result[arm]["both_yes"]
                self.assertEqual(policy["false_yes"], dict(hits=0, n=24))
                self.assertEqual(policy["missed_yes"], dict(hits=24, n=24))
