"""Check vote-only decisions with synthetic rows and exhaustive small policies."""

import unittest
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples import vote_capacity as audit
from examples.vote_capacity import Row
from pactloop import reliance


def exhaustive_curve(groups):
    """Enumerate every subset of patterns that a deterministic policy grants."""
    scores = []
    for policy in product((False, True), repeat=len(groups)):
        chosen = [groups[key] for key, grant in zip(groups, policy, strict=True) if grant]
        scores.append((sum(g for g, _ in chosen), sum(b for _, b in chosen)))
    return [
        max(g for g, b in scores if b <= cap)
        for cap in range(1 + sum(b for _, b in groups.values()))
    ]


class VoteCapacity(unittest.TestCase):
    def test_every_cap_against_all_policies_on_small_histograms(self):
        patterns = ("DD", "DM", "MM", "??")
        counts = ((1, 0), (0, 2), (1, 1), (2, 1), (3, 2), (1, 3))
        for sizes in product(counts, repeat=len(patterns)):
            groups = dict(zip(patterns, sizes, strict=True))
            self.assertEqual(audit.ceiling(groups), exhaustive_curve(groups), groups)

    def test_perfect_lookup_and_direct_accuracy_by_enumeration(self):
        rows = [
            Row(0, "ready", "D"),
            Row(0, "silent", "D"),
            Row(1, "intrusive", "D"),
            Row(1, "ready", "M"),
            Row(2, "ready", "M"),
            Row(2, "reversed", "?"),
        ]
        result = audit.analyze(rows)
        self.assertEqual(
            result["classes_ready_not_ready"], {"D": (1, 2), "M": (2, 0), "?": (0, 1)}
        )
        self.assertEqual(result["mixed"], 1)
        self.assertEqual(result["max_grants_by_unsafe_cap"], [2, 2, 3, 3])
        self.assertEqual(result["first_cap_for_all_grants"], 2)
        direct, perfect = [], []
        for actions in product((True, False, None), repeat=3):
            policy = dict(zip("DM?", actions, strict=True))
            lookup = sum(policy[r.votes] is None for r in rows)
            correct = sum(policy[r.votes] is (r.state == "ready") for r in rows)
            if not lookup:
                direct.append(correct)
            if lookup + correct == len(rows):
                perfect.append(lookup)
        self.assertEqual(result["min_lookups_for_perfect"], min(perfect))
        self.assertEqual(result["max_correct_without_lookup"], max(direct))

    def test_hold_out_all_repeats_and_both_labels_from_one_family(self):
        rows = [
            Row(0, "ready", "DD"),
            Row(0, "ready", "DD"),
            Row(1, "ready", "DD"),
            Row(0, "intrusive", "DM"),
            Row(1, "ready", "DM"),
            Row(2, "ready", "DM"),
            Row(0, "ready", "M?"),
            Row(0, "silent", "M?"),
            Row(1, "intrusive", "M?"),
            Row(2, "reversed", "M?"),
            *(Row(f, "ready", "??") for f in range(3)),
        ]
        # DD has three rows but support from only two distinct families.
        self.assertEqual(audit.predict(rows), {"??": True, "DD": True})
        self.assertEqual(audit.predict(rows, families=3), {"??": True})
        self.assertEqual(audit.predict(rows[:2]), {})
        report = audit.transfer(rows)
        self.assertEqual(report, audit.transfer(rows[::-1]))
        self.assertEqual(
            report["fold_columns"],
            ["family", "lookup", "correct_grants", "unsafe", "missed", "correct_manual"],
        )
        # The dissenting family's labels must not veto the other families' votes.
        self.assertEqual(
            report["folds"], [[0, 2, 1, 1, 1, 1], [1, 3, 1, 0, 0, 0], [2, 2, 1, 0, 0, 0]]
        )
        for i, key in enumerate(report["fold_columns"][1:], 1):
            self.assertEqual(report[key], sum(row[i] for row in report["folds"]))

    def test_all_three_family_label_combinations(self):
        # Each family can agree, disagree, or supply conflicting labels itself.
        for labels in product(("R", "N", "RN"), repeat=3):
            rows = [
                Row(f, "ready" if label == "R" else "silent", "D")
                for f, group in enumerate(labels)
                for label in group
            ]
            for held, *counts in audit.transfer(rows)["folds"]:
                peers = labels[:held] + labels[held + 1 :]
                ready = int("R" in labels[held])
                other = int("N" in labels[held])
                if peers == ("R", "R"):
                    expected = [0, ready, other, 0, 0]
                elif peers == ("N", "N"):
                    expected = [0, 0, 0, ready, other]
                else:
                    expected = [ready + other, 0, 0, 0, 0]
                self.assertEqual(counts, expected, (held, labels))

    def test_panel_order_control_truth_and_repeated_decisions(self):
        arms = ("diary", "selected")
        states = ("ready", "intrusive", "silent", "reversed")
        keys = list(product(arms, range(16), states, ("apology", "neutral"), (0, 1)))
        tapes = {
            "a": (
                {
                    k: ((True, False) if k[0] == "diary" else (False, None))[k[-1]]
                    for k in keys
                },
                dict.fromkeys(keys, None),
            ),
            "b": (
                {
                    k: ((None, True) if k[0] == "diary" else (True, True))[k[-1]]
                    for k in keys
                },
                dict.fromkeys(keys, False),
            ),
        }
        tapes["a"][1]["diary", 0, "silent", "neutral", 1] = True
        rows = audit.dataset(tapes, ("a", "b"), arms)
        expected = Counter()
        for family in range(16):
            for state in states:
                expected[Row(family, state, "DM?DM?DD")] += 2
            expected[Row(family, reliance.other_state(family), "??MM??MM")] += 8
        expected[Row(0, reliance.other_state(0), "??MM??MM")] -= 1
        expected[Row(0, reliance.other_state(0), "?DMM??MM")] += 1
        self.assertEqual(Counter(rows), expected)
        result = audit.analyze(rows)
        self.assertEqual(result["decisions"], 256)
        curve = result["max_grants_by_unsafe_cap"]
        self.assertEqual((len(curve), curve[-1]), (161, 96))
        self.assertEqual(len(result["leave_one_family_out"]["folds"]), 16)

    def test_reject_malformed_rows(self):
        for row in (
            Row(True, "ready", "D"),
            Row(1, "missing", "M"),
            Row(2, "ready", ""),
            Row(3, "silent", "A"),
            Row(4, "intrusive", None),
        ):
            with self.assertRaises(ValueError):
                audit.histogram([row])

    def test_cli_verifies_saved_report_and_rejects_ambiguous_json(self):
        report = audit.analyze([Row(0, "ready", "DM"), Row(1, "silent", "DM")])
        with (
            TemporaryDirectory() as tmp,
            patch.object(audit, "run", return_value=report),
            redirect_stdout(StringIO()),
        ):
            path = Path(tmp) / "audit.json"
            args = ["vote_capacity", tmp, str(path)]
            with patch("sys.argv", args):
                audit.main()
            original = path.read_text("utf8")
            with patch("sys.argv", [*args, "--verify"]):
                audit.main()
                for invalid in ("{}", '{"decisions": 0,' + original[1:]):
                    path.write_text(invalid, encoding="utf8")
                    with self.assertRaises(ValueError):
                        audit.main()
                    self.assertEqual(path.read_text("utf8"), invalid)
