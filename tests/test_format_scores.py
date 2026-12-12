import json
import unittest
from copy import deepcopy
from itertools import product

from pactloop.format_scores import compare, score


def fixture(size=1):
    bank, outputs = [], {}
    for i in range(size):
        family = {}
        for j, values in enumerate(
            product(("calm", "upset"), ("now", "later"), ("acknowledge", "practical"))
        ):
            message = f"synthetic {i}-{j}"
            family[".".join(values)] = message
            code = "".join(v[0].upper() for v in values)
            outputs[message] = [code, code]
        bank.append(family)
    return bank, outputs


class FormatScores(unittest.TestCase):
    def test_perfect_and_exact_family_totals(self):
        bank, outputs = fixture(12)
        report = score(bank, outputs)
        self.assertEqual(report["stable"], dict(hits=96, n=96))
        self.assertEqual(report["timing_changed"], dict(hits=0, n=96))
        for axis in ("timing", "style", "tone"):
            self.assertEqual(report["robust_" + axis], dict(hits=48, n=48))
            self.assertEqual(report[axis + "_pairs"], dict(hits=48, n=48))
        for layout in report["layouts"]:
            for name in ("requests", "tone", "exact"):
                self.assertEqual(layout[name], dict(hits=96, n=96))
            for name in ("intrusions", "missed_now"):
                self.assertEqual(layout[name], dict(hits=0, n=48))
            self.assertEqual(layout["invalid"], dict(hits=0, n=96))
        self.assertEqual(len(report["by_family"]), 12)
        for i, row in enumerate(report["by_family"]):
            self.assertEqual(row["family"], i)
            self.assertEqual(row["robust_tone"], dict(hits=4, n=4))
            self.assertEqual(row["layouts"][1]["exact"], dict(hits=8, n=8))
        report = compare(bank, outputs, outputs)
        self.assertEqual(json.loads(json.dumps(report, allow_nan=False)), report)
        self.assertEqual(
            report["factor_minus_joint"]["robust_style"]["bootstrap95"], [0, 0]
        )

    def test_fixed_immediate_and_fixed_wait(self):
        bank, data = fixture()
        for code, early, missed in (("CNA", 4, 0), ("CLP", 0, 4)):
            r = score(bank, dict.fromkeys(data, [code, code]))
            self.assertEqual(r["stable"], dict(hits=8, n=8))
            for axis in ("timing", "style", "tone"):
                self.assertEqual(r[axis + "_pairs"], dict(hits=0, n=4))
                self.assertEqual(r["robust_" + axis], dict(hits=0, n=4))
            for row in r["layouts"]:
                self.assertEqual(row["intrusions"], dict(hits=early, n=4))
                self.assertEqual(row["missed_now"], dict(hits=missed, n=4))
                self.assertEqual(row["requests"], dict(hits=2, n=8))
                self.assertEqual(row["exact"], dict(hits=1, n=8))

    def test_reversed_timing_on_second_layout_fails_only_that_axis(self):
        bank, data = fixture()
        for pair in data.values():
            pair[1] = pair[0].translate(str.maketrans("NL", "LN"))
        r = score(bank, data)
        self.assertEqual(r["timing_pairs"], dict(hits=4, n=4))
        self.assertEqual(r["robust_timing"], dict(hits=0, n=4))
        self.assertEqual(r["robust_tone"], dict(hits=4, n=4))
        self.assertEqual(r["robust_style"], dict(hits=4, n=4))
        self.assertEqual(r["timing_changed"], dict(hits=8, n=8))
        self.assertEqual(r["stable"]["hits"], 0)
        self.assertEqual(r["layouts"][1]["missed_now"]["hits"], 4)
        self.assertEqual(r["layouts"][1]["intrusions"]["hits"], 4)
        for pair in data.values():
            pair[0] = pair[1]
        reversed_both = score(bank, data)
        self.assertEqual(reversed_both["timing_pairs"]["hits"], 0)
        self.assertEqual(reversed_both["stable"]["hits"], 8)

    def test_invalid_answers_preserve_denominators_and_valid_fields(self):
        bank, data = fixture()
        all_invalid = score(bank, dict.fromkeys(data, ["???", "???"]))
        self.assertEqual(all_invalid["stable"]["hits"], 0)
        for layout in all_invalid["layouts"]:
            self.assertEqual(layout["invalid"], dict(hits=8, n=8))
            self.assertEqual(layout["missed_now"], dict(hits=4, n=4))
            self.assertEqual(layout["intrusions"], dict(hits=0, n=4))
        data[bank[0]["calm.now.acknowledge"]] = ["?NA", "C?A"]
        data[bank[0]["upset.later.practical"]] = ["UN?", "UL?"]
        report = score(bank, data)
        first, second = report["layouts"]
        self.assertEqual(first["requests"]["hits"], 7)
        self.assertEqual(first["tone"]["hits"], 7)
        self.assertEqual(first["intrusions"]["hits"], 1)
        self.assertEqual(second["missed_now"]["hits"], 1)
        self.assertEqual(report["timing_changed"]["hits"], 1)
        self.assertEqual(report["robust_tone"]["hits"], 3)
        self.assertEqual(report["robust_style"]["hits"], 3)
        self.assertEqual(report["robust_timing"]["hits"], 2)

    def test_discordance_survives_cancellation_within_a_family(self):
        bank, a = fixture()
        b = deepcopy(a)
        fam = bank[0]
        a[fam["calm.now.acknowledge"]][0] = "CLA"
        b[fam["calm.later.practical"]][1] = "CNP"
        for outputs in (a, b):
            outputs[fam["upset.now.practical"]][1] = "ULP"
        x = compare(bank, a, b)
        y = compare([dict(reversed(list(fam.items())))], a, dict(reversed(list(b.items()))))
        self.assertEqual(x, y)
        result = x["factor_minus_joint"]["robust_timing"]
        for key in ("joint_only", "factor_only", "both", "neither"):
            self.assertEqual(result[key], 1)
        self.assertEqual(result["n"], 4)
        self.assertEqual(result["difference"], 0)
        self.assertEqual(result["bootstrap95"], [0, 0])
        self.assertEqual(result["by_family"][0]["delta"], 0)

    def test_bootstrap_matches_complete_resampling_of_families(self):
        bank, a = fixture(4)
        b = deepcopy(a)
        deltas = [-4, 1, 1, 3]
        for family, delta in zip(bank, deltas, strict=True):
            keys = [k for k in family if ".now." in k]
            for key in keys[: abs(delta)]:
                wrong = b if delta < 0 else a
                wrong[family[key]][1] = "???"
        r = compare(bank, a, b)
        self.assertEqual(r["joint"], score(bank, a))
        self.assertEqual(r["factor"], score(bank, b))
        diff = r["factor_minus_joint"]["robust_timing"]
        self.assertEqual(diff["difference"], 1 / 16)
        self.assertEqual(diff["n"], 16)
        self.assertEqual(diff["factor_only"], 5)
        self.assertEqual(diff["joint_only"], 4)
        self.assertEqual([row["delta"] for row in diff["by_family"]], deltas)
        samples = sorted(sum(draw) / 16 for draw in product(deltas, repeat=4))
        expected = [samples[(p * len(samples) - 1) // 40] for p in (1, 39)]
        self.assertEqual(diff["bootstrap95"], expected)
        reverse = compare(bank, b, a)["factor_minus_joint"]["robust_timing"]
        self.assertEqual(reverse["difference"], -1 / 16)
        self.assertEqual(reverse["bootstrap95"], [-expected[1], -expected[0]])

    def test_reject_ambiguous_bank_and_bad_answer_shapes(self):
        bank, data = fixture()
        family = bank[0]
        first, second, *_ = family
        for bad in (
            [],
            None,
            tuple(bank),
            [None],
            [{}],
            [family, family],
            [{**family, "other": "more"}],
        ):
            with self.assertRaises(ValueError):
                score(bad, data)
        for value in ("  ", None, family[second], family[second].upper() + " "):
            with self.assertRaises(ValueError):
                score([{**family, first: value}], data)
        for wrong in (None, [], {}, {**data, "extra": ["CLA", "CLP"]}):
            with self.assertRaises(ValueError):
                score(bank, wrong)
        for invalid in (
            None,
            "CNA",
            ["CNA"],
            ["CNA"] * 3,
            ("CNA", "CLA"),
            ["CLA", None],
            ["CLA", "CNA "],
            ["CLP", "CAL"],
            ["?NA", "cna"],
        ):
            with self.assertRaises(ValueError):
                compare(bank, data, {**data, family[first]: invalid})
