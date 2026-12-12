import unittest
from pathlib import Path
from unittest.mock import patch

from examples import paired_intrusions as study
from pactloop import contrast, transfer
from pactloop.data import digest

RESULTS = Path(__file__).resolve().parents[1] / "results"
PACK = RESULTS.parent / "data" / "prospective"


class PairedIntrusions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = study.report(PACK, RESULTS)

    def test_report_matches_released_file(self):
        saved = contrast._read(RESULTS / "paired-intrusions.json")
        self.assertEqual(digest(self.report), digest(saved))

    def test_same_totals_can_hide_turnover(self):
        separate = self.report["runs"]["qwen27b-en"]["factor"]
        pauses = separate["intrusions"]
        self.assertEqual(
            pauses["across_layouts"],
            dict(n=48, both=6, layout_0_only=17, layout_1_only=17, neither=8),
        )
        self.assertEqual(
            pauses["across_layouts_tone_correct_on_both"],
            dict(n=43, both=6, layout_0_only=15, layout_1_only=15, neither=7),
        )
        for layout, row in enumerate(pauses["layouts"]):
            self.assertEqual(row["errors"], 23)
            self.assertEqual(row["tone_correct"], dict(error=21, no_error=24 - layout))
            self.assertEqual(row["tone_incorrect"], dict(error=2, no_error=1 + layout))
            self.assertEqual(row["intended_tone_pairs"]["calm_only"], (3, 1)[layout])
            self.assertEqual(row["intended_tone_pairs"]["upset_only"], 0)
        self.assertEqual(separate["missed_now"]["across_layouts"]["neither"], 48)
        chinese = self.report["runs"]["qwen27b-zh"]["factor"]
        self.assertEqual(
            chinese["intrusions"]["across_layouts"],
            dict(n=48, both=5, layout_0_only=21, layout_1_only=22, neither=0),
        )

    def test_all_margins_reproduce_the_published_scores(self):
        scores = contrast._read(RESULTS / "prospective" / "scores.json")["runs"]
        more = contrast._read(RESULTS / "large-reply" / "scores.json")
        scores.update({f"qwen27b-{lang}": run for lang, run in more.items()})
        self.assertEqual(self.report["runs"].keys(), scores.keys())
        for name, run in self.report["runs"].items():
            self.assertEqual(run["tape_sha256"], scores[name]["tape_sha256"])
            for arm in ("joint", "factor"):
                old = scores[name][arm]
                changes, tone = 0, [0, 0]
                for event in ("intrusions", "missed_now"):
                    table = run[arm][event]
                    cross = table["across_layouts"]
                    changes += cross["layout_0_only"] + cross["layout_1_only"]
                    for i, row in enumerate(table["layouts"]):
                        self.assertEqual(row["n"], old["layouts"][i][event]["n"])
                        self.assertEqual(row["errors"], old["layouts"][i][event]["hits"])
                        self.assertEqual(
                            row["errors"], cross["both"] + cross[f"layout_{i}_only"]
                        )
                        right, wrong = row["tone_correct"], row["tone_incorrect"]
                        self.assertEqual(right["error"] + wrong["error"], row["errors"])
                        self.assertEqual(
                            sum(right.values()) + sum(wrong.values()), row["n"]
                        )
                        tone[i] += sum(right.values())
                        pairs = row["intended_tone_pairs"]
                        self.assertEqual(pairs["n"], 24)
                        singles = pairs["calm_only"] + pairs["upset_only"]
                        self.assertEqual(pairs["neither"] + pairs["both"] + singles, 24)
                        self.assertEqual(2 * pairs["both"] + singles, row["errors"])
                self.assertEqual(changes, old["timing_changed"]["hits"])
                self.assertEqual(tone, [x["tone"]["hits"] for x in old["layouts"]])

    def test_matching_keeps_family_and_style_and_retains_missing_answers(self):
        keys = [".".join(level) for level in transfer.LEVELS]
        bank = [{k: f"{i}:{k}" for k in reversed(keys)} for i in range(2)]
        answers = {
            msg: ["".join(x[0].upper() for x in key.split("."))] * 2
            for family in bank
            for key, msg in family.items()
        }
        answers["0:calm.later.acknowledge"] = ["CNA", "???"]
        answers["1:upset.later.acknowledge"][0] = "UNA"
        answers["0:calm.later.practical"][0] = "CNP"
        answers["0:upset.later.practical"][0] = "UNP"
        answers["0:upset.now.practical"][1] = "U?P"
        table = study.summarize(bank, answers)
        pauses = table["intrusions"]["layouts"]
        self.assertEqual(
            pauses[0]["intended_tone_pairs"],
            dict(n=4, both=1, calm_only=1, upset_only=1, neither=1),
        )
        self.assertEqual(pauses[1]["errors"], 0)
        self.assertEqual(pauses[1]["tone_incorrect"]["no_error"], 1)
        self.assertEqual(table["missed_now"]["layouts"][1]["tone_correct"]["error"], 1)

    def test_changed_lock_or_self_consistent_wrong_weights_fail(self):
        read = contrast._read

        def changed(path):
            record = read(path)
            if path == target:
                if path.name == "prospective-lock.json":
                    record["primary"]["language"] = "zh"
                else:
                    cfg = record["settings"]
                    cfg.get("input_settings", cfg)["weights_sha256"] = "0" * 64
                    record["sha256"] = digest([cfg, record["raw"]])
            return record

        for target in (
            RESULTS / "prospective-lock.json",
            RESULTS / "prospective" / "qwen05" / "en" / "choices.json",
            RESULTS / "large-reply" / "en" / "choices.json",
        ):
            with (
                self.subTest(target=target),
                patch.object(contrast, "_read", changed),
                self.assertRaises(ValueError),
            ):
                study.report(PACK, RESULTS)
