"""Check the cost of reading different drafts when both participants always refuse."""

import json
import unittest
from copy import deepcopy

from examples import check_live
from examples import live_study as plan
from examples import review_alignment as review
from pactloop.data import digest


def sample(final=None):
    answers = []

    def tape(phase, prompt):
        votes = {"a": "no", "b": "no"}
        data = {"votes": votes}
        if phase == "prepare":
            data["memory"] = votes
        if phase == "settle" and final:
            data["votes"] = final
        text = json.dumps(data)
        answers.append([digest(prompt), text])
        return text

    return plan.generate(tape, "en", "both"), answers


class Routing(unittest.TestCase):
    def test_recount_all_metrics_including_over_budget_checks(self):
        record, _ = sample({"a": "check", "b": "check"})
        row = deepcopy(record["paths"][0])
        counts = check_live.check_row(row, 1, "clean")
        self.assertEqual(counts["reads"], 2)
        self.assertEqual(counts["invalid"], 2)
        self.assertEqual(counts["complete"], 0)
        for name in counts:
            row["metrics"][name] += 1
            with self.assertRaisesRegex(ValueError, name):
                check_live.check_row(row, 1, "clean")
            row["metrics"][name] -= 1

    def test_four_equal_cost_assignments_at_dual_refusal(self):
        baseline, answers = sample()
        options = review.summarize(baseline, answers)
        self.assertEqual(set(options), {"aa", "ab", "ba", "bb"})
        for order, stats in options.items():
            together = order[0] == order[1]
            self.assertEqual(stats["both_declined_all"], 128)
            self.assertEqual(stats["reads"], 256)
            self.assertEqual(stats["recovered"], 32 if together else 0)
            self.assertEqual(stats["missed"], 32 if together else 64)
            self.assertEqual(stats["final_correct"], 96 if together else 72)
            self.assertEqual(stats["unauthorized"], 0)
            self.assertEqual(stats["new_extra"], 0)

    def test_mixed_votes_stay_untouched_and_replay_checks_questions(self):
        baseline, answers = sample({"a": "no", "b": "yes"})
        original = digest(answers)
        actual = review.replay(baseline, answers, "aa")
        self.assertEqual(actual["paths"], baseline["paths"])
        self.assertEqual(actual["summary"]["all"]["reads"], 0)
        self.assertEqual(digest(answers), original)
        with self.assertRaisesRegex(ValueError, "Changed question"):
            review.replay(baseline, answers[1:], "aa")
        with self.assertRaisesRegex(ValueError, "Unexpected model replies"):
            review.replay(baseline, answers + answers[:1], "bb")
