"""Reorder two previous studies into a synthetic mixed run, then perturb one letter."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from examples import memory_replication as plan
from examples import pact_inputs, pact_variants, repeated_prompts
from pactloop.data import digest


def earlier(name, lang):
    # Compare complete prompt strings, including the system's option key.
    allow = {0: "A", 1: "B"}
    letters = {}
    for label, jobs, folder in (
        ("original", pact_inputs.plan(lang), pact_inputs.RESULTS),
        ("rewritten", pact_variants.plan(lang), pact_variants.FOLDER),
    ):
        tape = plan.study.load(folder / name / lang / "choices.json")
        for ((prompt, _), key), letter in zip(jobs, tape["raw"], strict=True):
            layout = key[-3]
            yes = " = yes." if lang == "en" else " 表示是，"
            if prompt.splitlines()[1].split(yes)[0][-1] != allow[layout]:
                raise AssertionError("Unexpected A/B presentation")
            letters[prompt] = (label, layout, letter)
    return letters


def fixture(folder, data, name):
    for lang in ("en", "zh"):
        prompts = plan.inputs(data, lang)
        old = earlier(name, lang) if name == "qwen3b" else {}
        raw = []
        altered = set()
        for text, _ in prompts:
            if text not in old:
                raw.append("A")
                continue
            label, layout, letter = old[text]
            # Reverse one answer for the first key and record one failure for
            # the opposite key in each earlier study.
            if (label, layout) not in altered:
                altered.add((label, layout))
                letter = {"A": "B", "B": "A"}[letter] if layout == 0 else ""
            raw.append(letter)
        settings = plan.model.settings(name, prompts)
        plan.study.save(
            folder / name / lang / "choices.json",
            {"settings": settings, "raw": raw, "sha256": digest([settings, raw])},
        )


class PromptHistory(TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.source = Path(tmp.name)
        cls.data = plan.packets(cls.source)
        for name in ("qwen3b", "smol17"):
            fixture(cls.source, cls.data, name)

    def test_matches_both_banks_by_text_with_malformed_and_changed_answers(self):
        results = repeated_prompts.compare("qwen3b", self.data, self.source)
        self.assertEqual(set(results), {"en", "zh"})
        for lang, row in results.items():
            self.assertEqual(row["questions"], 576)
            self.assertEqual(row["new_prompts"], 288)
            self.assertEqual(row["repeated_prompts"], 288)
            self.assertEqual(row["first_for_model"], 288)
            self.assertEqual(row["no_history"], 0)
            for label, folder in (
                ("original", pact_inputs.RESULTS),
                ("rewritten", pact_variants.FOLDER),
            ):
                previous = plan.study.load(folder / "qwen3b" / lang / "choices.json")
                self.assertEqual(
                    row[label],
                    {
                        "repeated": 144,
                        "paired": 144,
                        "agree": 142,
                        "disagree": 1,
                        "invalid": 1,
                        "prior_sha256": previous["sha256"],
                    },
                )

    def test_unobserved_checkpoint_has_no_agreement_estimate(self):
        results = repeated_prompts.compare("smol17", self.data, self.source)
        for row in results.values():
            self.assertEqual(row["first_for_model"], 576)
            self.assertEqual(row["no_history"], 288)
            self.assertEqual(row["repeated_prompts"], 288)
            self.assertEqual(row["new_prompts"], 288)
            for label in ("original", "rewritten"):
                self.assertEqual(row[label]["paired"], 0)
                self.assertEqual(row[label]["repeated"], 144)
                for key in ("agree", "disagree", "invalid", "prior_sha256"):
                    self.assertIsNone(row[label][key])

    def test_same_text_with_wrong_option_key_is_rejected(self):
        altered = deepcopy(self.data)
        jobs = altered["original"][2]
        qid = next(iter(jobs))
        group, seed, layout, seat, events, target = jobs[qid]
        jobs[qid] = (group, seed, 1 - layout, seat, events, target)
        with self.assertRaisesRegex(ValueError, "answer order"):
            repeated_prompts.compare("qwen3b", altered, self.source)

    def test_changed_tape_and_unknown_checkpoint_are_rejected(self):
        name = "qwen3b"
        with TemporaryDirectory() as tmp:
            relative = Path(name) / "en" / "choices.json"
            tape = plan.study.load(self.source / relative)
            tape["raw"].pop()
            plan.study.save(Path(tmp) / relative, tape)
            with self.assertRaises(ValueError):
                repeated_prompts.compare(name, self.data, tmp)
        with self.assertRaisesRegex(ValueError, "Unknown"):
            repeated_prompts.compare("other", self.data, self.source)
