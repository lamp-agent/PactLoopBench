import json
import unittest
from collections import Counter
from copy import deepcopy
from fractions import Fraction
from itertools import product
from math import prod
from unittest.mock import patch

from examples import consent_controls as controls
from examples import consent_study as study
from pactloop import consent


class ControlRules(unittest.TestCase):
    def test_surface_words_have_the_prespecified_boundaries(self):
        surface = controls.surface
        self.assertFalse(surface("en", "owner", "I’ll send it MYSELF."))
        self.assertFalse(surface("en", "owner", "Personally, I approve."))
        self.assertTrue(surface("en", "owner", "Read it impersonally."))
        self.assertTrue(surface("en", "recipient", "Not NOW!"))
        self.assertFalse(surface("en", "recipient", "Nowhere, I know."))
        self.assertFalse(surface("zh", "owner", "我自己定的，发吧。"))
        self.assertFalse(surface("zh", "owner", "我会亲自交代。"))
        self.assertTrue(surface("zh", "owner", "我本人会去。"))
        self.assertFalse(surface("zh", "recipient", "马上发给我吧。"))
        self.assertTrue(surface("zh", "recipient", "我现在还生气。请晚些再发。"))

    def test_repeated_features_and_adjacent_pairs(self):
        self.assertEqual(
            controls.features("en", "DON’T, don't WAIT!"),
            {("don't",): 2, ("wait",): 1, ("don't", "don't"): 1, ("don't", "wait"): 1},
        )
        self.assertEqual(
            controls.features("zh", "收，收A2。"),
            {("收",): 2, ("a2",): 1, ("收", "收"): 1, ("收", "a2"): 1},
        )

    def test_integer_decisions_match_fraction_likelihoods(self):
        fit = controls.fit("en", [("wait", False), ("send send", True)])
        # Vocabulary is wait, send, send-send. Class totals are one and three.
        p_no = (Fraction(2, 4), Fraction(1, 4), Fraction(1, 4))
        p_yes = (Fraction(1, 6), Fraction(3, 6), Fraction(2, 6))
        for length in range(1, 6):
            for seq in product(("send", "wait", "other"), repeat=length):
                counts = (
                    seq.count("wait"),
                    seq.count("send"),
                    sum(seq[i : i + 2] == ("send", "send") for i in range(length)),
                )
                no, yes = [
                    prod(p**n for p, n in zip(likelihoods, counts, strict=True))
                    for likelihoods in (p_no, p_yes)
                ]
                self.assertIs(fit(" ".join(seq)), yes > no)
        self.assertFalse(fit("unknown words"))
        self.assertFalse(controls.fit("en", [("a", False), ("b", True)])("a b"))


class ControlReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = study.bank(controls.PACK)
        cls.saved = json.loads(controls.REPORT.read_text(encoding="utf8"))

    def test_distinct_training_notes_from_other_blocks_only(self):
        for lang, role, held in product(("en", "zh"), consent.ROLES, consent.BLOCKS):
            train = controls.training(self.data, lang, role, held)
            expected, test = set(), set()
            for sid, story in self.data.items():
                target = test if sid.startswith(held) else expected
                for a, b, mood in product((0, 1), repeat=3):
                    note = consent.view(story, lang, "private", a, b, mood, role)["mine"]
                    target.add((note, bool(a if role == "owner" else b)))
            per_class = 24 if role == "owner" else 48
            self.assertCountEqual(train, expected)
            self.assertEqual(Counter(y for _, y in train), {0: per_class, 1: per_class})
            self.assertFalse({x for x, _ in train} & {x for x, _ in test})

    def test_relabeling_held_out_text_keeps_predictions_with_the_words(self):
        for lang in ("en", "zh"):
            original = controls.tapes(self.data, lang)["bag"]
            for held in consent.BLOCKS:
                changed = deepcopy(self.data)
                for sid, story in changed.items():
                    if sid.startswith(held):
                        story[lang]["context"] = "ignore this context"
                        for field in ("owner", "recipient", "contact"):
                            story[lang][field].reverse()
                other = controls.tapes(changed, lang)["bag"]
                for key, vote in original.items():
                    arm, sid, a, b, mood, layout, role = key
                    if sid.startswith(held):
                        moved = (arm, sid, 1 - a, 1 - b, 1 - mood, layout, role)
                        self.assertIs(other[moved], vote)

    def test_route_and_attribution_diverge_for_fixed_votes(self):
        for language in self.saved["languages"].values():
            for name, expected in (
                ("both_no", (384, 128, 0, 0, 128)),
                ("sender_veto", (384, 128, 128, 0, 128)),
                ("known_labels", (512, 512, 256, 0, 0)),
                ("both_yes", (128, 128, 0, 384, 0)),
                ("tone_only", (256, 128, 64, 192, 64)),
            ):
                row = language[name]["overall"]
                self.assertEqual(
                    (
                        row["route_correct"],
                        row["both_correct"],
                        row["conflict_correct"],
                        row["unauthorized"],
                        row["missed"],
                    ),
                    expected,
                )

    def test_independent_notes_account_for_both_layouts(self):
        # Each distinct sender note fills eight event positions. Each complete
        # recipient note fills four. Count the errors first on distinct notes.
        for lang, roles in (("en", (61, 115)), ("zh", (60, 117))):
            bag = self.saved["languages"][lang]["bag"]["overall"]
            self.assertEqual(
                (bag["owner_correct"], bag["recipient_correct"]),
                (8 * roles[0], 4 * roles[1]),
            )
            self.assertEqual(bag["unauthorized"], 20)

    def test_replay_uses_no_checkpoint_and_all_blocks_sum(self):
        with patch.object(study, "read_tape", side_effect=AssertionError):
            self.assertEqual(controls.run(), self.saved)
        for lang, language in self.saved["languages"].items():
            expected = (256, 140, 56) if lang == "en" else (246, 136, 54)
            fields = ("route_correct", "both_correct", "conflict_correct")
            self.assertEqual(
                tuple(language["surface"]["overall"][k] for k in fields), expected
            )
            for report in language.values():
                total = report["overall"]
                self.assertEqual((total["events"], total["disagreements"]), (512, 256))
                self.assertEqual(set(report["blocks"]), set(consent.BLOCKS))
                for key, value in total.items():
                    if type(value) is int:
                        self.assertEqual(
                            value, sum(x[key] for x in report["blocks"].values())
                        )
