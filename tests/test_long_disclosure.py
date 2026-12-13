import json
import unittest
from collections import Counter
from copy import deepcopy
from itertools import product
from math import log2
from pathlib import Path

from pactloop import long_disclosure as repeated
from pactloop.data import digest

ROOT = Path(__file__).resolve().parents[1] / "results"
TOY = ["0011", "0100", "0001"]


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class RepeatedPrivacyTests(unittest.TestCase):
    def test_adapting_the_second_input_beats_every_fixed_pair(self):
        report = repeated.audit(TOY)
        first, second = report["curve"][:2]
        # The balanced first input minimizes entropy while the others
        # each identify one type. The two objectives can disagree.
        self.assertEqual(first["adaptive_max_identified"], 1)
        self.assertEqual(first["adaptive_min_remaining_bits"], 1)
        self.assertEqual(report["fixed_two"]["max_identified"], 2)
        self.assertEqual(second["adaptive_max_identified"], 4)
        self.assertEqual(second["adaptive_min_remaining_bits"], 0)
        self.assertEqual(repeated.verify_tree(TOY, report["identify_all"]), 2)

    def test_uniform_reference_matches_direct_sequence_enumeration(self):
        for entry in repeated.audit(TOY)["curve"]:
            hits = total = 0
            bits = 0.0
            for inputs in product(TOY, repeat=entry["sessions"]):
                sizes = Counter(zip(*inputs, strict=True))
                for n in sizes.values():
                    total += n
                    hits += n == 1
                    bits += n * log2(n)
            self.assertEqual(entry["uniform_identified"], {"hits": hits, "n": total})
            self.assertAlmostEqual(entry["uniform_remaining_bits"], bits / total, places=9)

    def test_unseparable_types_remain_together(self):
        report = repeated.audit(["aab", "bbc"])
        self.assertIsNone(report["identify_all"])
        self.assertEqual(report["eventual_identified"], 1)
        for entry in report["curve"]:
            self.assertEqual(entry["adaptive_max_identified"], 1)
            self.assertAlmostEqual(entry["adaptive_min_remaining_bits"], 2 / 3)

    def test_witness_rejects_bad_inputs_missing_branches_and_short_budgets(self):
        good = repeated.audit(TOY)["identify_all"]
        bad = deepcopy(good)
        bad["tree"]["input"] = False
        with self.assertRaisesRegex(ValueError, "input"):
            repeated.verify_tree(TOY, bad)
        bad = deepcopy(good)
        bad["tree"]["continue"].clear()
        with self.assertRaisesRegex(ValueError, "branches"):
            repeated.verify_tree(TOY, bad)
        with self.assertRaisesRegex(ValueError, "budget"):
            repeated.verify_tree(TOY, {**good, "sessions": 1})

    def test_recompute_the_outcome_depth_and_first_two_sessions(self):
        rows = read("optimal/choices.json")
        record = read("repeated-privacy.json")
        self.assertEqual(record["choice_sha256"], digest(rows))
        actual = repeated.audit(rows, sessions=2)
        expected = record["outcome"]
        self.assertEqual(actual["curve"], expected["curve"][:2])
        self.assertEqual(actual["fixed_two"], expected["fixed_two"])
        self.assertEqual(actual["identify_all"], expected["identify_all"])
        self.assertEqual(repeated.verify_tree(rows, expected["identify_all"]), 6)
        self.assertEqual(repeated.permission_control(rows), expected["permission_only"])

    def test_protocols_match_their_single_session_audits(self):
        record = read("repeated-privacy.json")
        controls = {
            "seven": read("protocols.json")["protocols"]["seven"],
            "shorter": read("shorter.json")["audit"],
            "quieter": read("quieter.json")["audit"],
        }
        for name, report in controls.items():
            protocol = record["protocols"][name]
            self.assertEqual(report["table_sha256"], protocol["table_sha256"])
            for role in ("opener", "responder"):
                observer = protocol[role]
                first = observer["curve"][0]
                self.assertEqual(
                    first["uniform_identified"], report[role]["transcript"]["identified"]
                )
                self.assertAlmostEqual(
                    first["uniform_extra_bits"], report[role]["extra_bits"], places=9
                )
                self.assertEqual(len(observer["permission_only"]), 24)
                for control in observer["permission_only"]:
                    self.assertEqual(control["adaptive_four"], control["all_masks"])

    def test_rejects_malformed_observations(self):
        for matrix in ([], ["a"], ["ab", "c"], [["", "a"]]):
            with self.assertRaises(ValueError):
                repeated.audit(matrix)
        with self.assertRaises(ValueError):
            repeated.permission_control(TOY)
