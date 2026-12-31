"""Recount the public wording contrasts using independent two-bit state changes."""

from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from examples import memory_replication as experiment
from tests.test_pact_models import digest, recount


class Replication(TestCase):
    def test_48_public_reader_prompts_match_across_cpu_and_vulkan(self):
        with TemporaryDirectory() as tmp:
            packets = experiment.packets(Path(tmp))
        folder = experiment.DEST
        tape = experiment.study.load(folder / "qwen3b/zh/choices.json")
        gpu = {
            qid: letter
            for (qid, _, _), letter in zip(
                experiment.mapping(packets, "zh"), tape["raw"], strict=True
            )
        }
        cpu = experiment.study.load(folder.parent / "reader/answers.json")
        self.assertEqual(len(cpu["answers"]), 48)
        for item in cpu["answers"]:
            self.assertEqual(gpu[item["id"]], item["letter"])

    def test_recovered_histories_and_layouts(self):
        with TemporaryDirectory() as tmp:
            packets = experiment.packets(Path(tmp))
        folder = experiment.DEST
        data = experiment.study.load(folder / "results.json")
        self.assertEqual(experiment.check(packets), data["input_sha256"])
        for model in experiment.WEIGHTS:
            result = data["models"][model]
            for lang in ("en", "zh"):
                tape = experiment.study.load(folder / model / lang / "choices.json")
                self.assertEqual(
                    digest([tape["settings"], tape["raw"]]), result["raw"][lang]
                )
                self.assertEqual(len(tape["raw"]), 576)
                by_set = defaultdict(dict)
                for (qid, label, prompt), letter in zip(
                    experiment.mapping(packets, lang), tape["raw"], strict=True
                ):
                    self.assertIn(letter, ("A", "B"))
                    (writer, code, domain), seed, layout, seat, events, item = packets[
                        label
                    ][2][qid]
                    self.assertEqual(code, lang)
                    self.assertEqual(seed, 42)
                    self.assertIn("<|im_start|>assistant", prompt)
                    by_set[writer][domain, seat, layout, events, item] = (
                        letter == "AB"[layout]
                    )
                self.assertEqual(len(by_set), 4)
                for writer, votes in by_set.items():
                    row = result["sets"][f"{writer}/{lang}"]
                    self.assertEqual(len(votes), 144)
                    for method in ("carry", "outcome", "ledger"):
                        for key, n in recount(votes, method).items():
                            self.assertEqual(
                                n, row[method][key], (model, lang, writer, method, key)
                            )
