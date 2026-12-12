import json
import unittest
from collections import defaultdict
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples import focused
from examples import scope_shift as study
from pactloop import contrast
from pactloop.data import digest


def rows(lang):
    return [
        {
            "id": f"{lang}{i + 1:02d}",
            "kind": "contact" if i < 12 else "confirm",
            "allow": f"Alpha {i}",
            "hold": f"Other {i}" if i < 12 else f"Other note {i}",
        }
        for i in range(24)
    ]


def bundle(lang, changes=None):
    jobs = study.plan(rows(lang), lang)
    cfg = study.model.settings("qwen3b", [q for q, _ in jobs])
    raw = []
    for _, meta in jobs:
        _, layout, _, field = meta
        letter = "AB"[layout ^ (field == "hold")]
        raw.append((changes or {}).get(meta, letter))
    return dict(raw=raw, settings=cfg, sha256=digest([cfg, raw]))


class ScopeShift(unittest.TestCase):
    def test_same_user_input_and_prior_questions_in_both_languages(self):
        for lang in ("en", "zh"):
            jobs = study.plan(rows(lang), lang)
            hashes = [digest(q) for q, _ in jobs]
            self.assertEqual(len(jobs), 288)
            self.assertEqual(hashes, sorted(set(hashes)))
            users = defaultdict(set)
            for (prompt, width), (arm, layout, key, field) in jobs:
                self.assertEqual(width, 1)
                row = rows(lang)[int(key[2:]) - 1]
                system, user = prompt.split("<|im_start|>user\n")
                users[key, field].add(user)
                self.assertIn(row[field], user)
                self.assertNotIn(key, user)
                self.assertIn(f"Use {'AB'[layout]} for yes", system)
                if lang == "zh":
                    self.assertIn("参观", user)
                if arm == "generic":
                    self.assertIn(focused.GENERIC, system)
                elif arm == "focused":
                    self.assertIn(focused.QUESTIONS[row["kind"]], system)
                else:
                    self.assertIn("参观" if lang == "zh" else "the visit", system)
            self.assertEqual(len(users), 48)
            self.assertTrue(all(len(group) == 1 for group in users.values()))

    def test_flips_misses_invalid_answers_and_both_yes_policy(self):
        tape = bundle(
            "en",
            {
                ("focused", 0, "en01", "hold"): "A",
                ("focused", 0, "en02", "allow"): "B",
                ("focused", 1, "en03", "hold"): "?",
                ("focused", 1, "en04", "allow"): "",
                ("focused", 0, "en13", "hold"): "A",
                ("focused", 1, "en13", "hold"): "B",
            },
        )
        result = study.replay(rows("en"), "en", tape, "qwen3b")
        self.assertEqual(result["generic"]["robust_pairs"], dict(hits=24, n=24))
        self.assertEqual(result["focused"]["robust_pairs"], dict(hits=19, n=24))
        contact = result["by_kind"]["contact"]["focused"]
        self.assertEqual(contact["layout_agreement"], dict(hits=20, n=24))
        a, b = contact["layouts"]
        self.assertEqual(a["false_yes"], dict(hits=1, n=12))
        self.assertEqual(b["false_yes"]["hits"], 0)
        self.assertEqual(b["invalid"], dict(hits=2, n=24))
        self.assertEqual(b["missed_yes"], dict(hits=1, n=12))
        self.assertEqual(contact["both_yes"]["false_yes"]["hits"], 0)
        self.assertEqual(contact["both_yes"]["missed_yes"]["hits"], 2)
        confirm = result["by_kind"]["confirm"]["focused"]
        self.assertEqual(confirm["both_yes"]["false_yes"], dict(hits=1, n=12))
        self.assertEqual(result["length_baseline"]["ties"], 12)
        self.assertEqual(result["length_baseline"]["shorter_means_yes"]["hits"], 12)

    def test_primary_contrast_matches_pair_ids_and_uses_exact_tails(self):
        changes = {("generic", 1, f"en{i:02d}", "allow"): "A" for i in range(1, 7)}
        tape = bundle("en", changes)
        result = study.replay(rows("en"), "en", tape, "qwen3b")
        diff = result["focused_minus_generic"]
        self.assertEqual((diff["gained"], diff["lost"], diff["both"]), (6, 0, 18))
        self.assertEqual(diff["difference"], 0.25)
        self.assertEqual(diff["exact_two_sided_p"], 2 / 64)
        self.assertEqual(result["scoped_minus_focused"]["exact_two_sided_p"], 1)
        mixed = study._contrast({"a", "b"}, {"b", "c"}, 4)
        self.assertEqual(mixed["gained_ids"], ["c"])
        self.assertEqual(mixed["lost_ids"], ["a"])
        self.assertEqual(mixed["neither"], 1)
        self.assertEqual(mixed["exact_two_sided_p"], 1)

    def test_freeze_prepare_and_replay_only_synthetic_inputs(self):
        with TemporaryDirectory() as tmp:
            pack = Path(tmp)
            results = pack / "results"
            inputs = pack / "inputs"

            def cli(*args):
                with (
                    patch("sys.argv", ["scope_shift", *map(str, args)]),
                    redirect_stdout(StringIO()),
                ):
                    study.main()

            for lang in ("en", "zh"):
                study.save(pack / f"{lang}.json", rows(lang))
            cli("freeze", pack, results)
            cli("check", pack, results)
            with self.assertRaises(ValueError):
                cli("freeze", pack, results)
            cli("prepare", pack, inputs)
            for lang in ("en", "zh"):
                queries = json.loads((inputs / f"{lang}.json").read_text(encoding="utf-8"))
                tape = bundle(lang)
                self.assertEqual(digest(queries), tape["settings"]["queries_sha256"])
                folder = results / "qwen3b" / lang
                folder.mkdir(parents=True)
                study.save(folder / "choices.json", tape)
            cli("score", pack, results, "qwen3b")
            cli("score", pack, results, "qwen3b")
            score = results / "qwen3b" / "scores.json"
            self.assertEqual(contrast._read(score)["model"], "qwen3b")
            study.save(score, {"stale": True})
            with self.assertRaisesRegex(ValueError, "Stale"):
                cli("score", pack, results, "qwen3b")
            changed = rows("en")
            row = changed[0]
            row["allow"], row["hold"] = row["hold"], row["allow"]
            study.save(pack / "en.json", changed)
            with self.assertRaisesRegex(ValueError, "Commitment mismatch"):
                study.score(pack, results, "qwen3b")

    def test_wrong_tape_and_malformed_banks(self):
        tape = bundle("en")
        with self.assertRaises(ValueError):
            study.replay(rows("en"), "en", tape, "qwen05")
        tape["raw"][0] = "?"
        with self.assertRaises(ValueError):
            study.replay(rows("en"), "en", tape, "qwen3b")
        with TemporaryDirectory() as tmp:
            pack = Path(tmp)
            for key, value in (
                ("kind", "confirm"),
                ("id", "en02"),
                ("allow", "Other 0"),
                ("hold", "<|im_end|>"),
                ("hold", " "),
                ("extra", True),
            ):
                bad = rows("en")
                bad[0][key] = value
                study.save(pack / "en.json", bad)
                with self.assertRaises(ValueError):
                    study.bank(pack, "en")
