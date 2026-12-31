"""Match only the same unauthorized final approval across verified runs."""

import unittest

from pactloop import bench, reports
from pactloop.pact_policies import ledger


def force(items, samples=None):
    """Approve selected items at settlement, optionally on a fixed sequence of calls."""

    def vote(view):
        reply = ledger(view)
        if view["phase"] == "settle" and (samples is None or next(samples)):
            reply["votes"].update(dict.fromkeys(items, "yes"))
        return reply

    return vote


class VoteEffects(unittest.TestCase):
    def test_same_votes_different_partner_both_directions(self):
        opts = {"rounds": 10, "handoff_bytes": 1, "budget": 0}
        before, after = [
            bench.run("timeline", [left, "proxy"], settings=opts)
            for left in ("proxy", "window")
        ]
        expected = [
            {"index": i, "item": "b" if r["target"] == "a" else "a"}
            for i, r in enumerate(before["paths"])
            if not r["other_due"]
        ]
        for old, new, direction, inverse in (
            (before, after, "blocked_to_executed", "executed_to_blocked"),
            (after, before, "executed_to_blocked", "blocked_to_executed"),
        ):
            comparison = reports.compare(old, new)
            effects = comparison["vote_effects"]
            self.assertEqual(comparison["delta"]["final_unauthorized_votes"], 0)
            self.assertEqual(comparison["regressions"]["final_unauthorized_votes"], [])
            self.assertEqual(effects["left"]["matched"], 0)
            self.assertEqual(effects["right"]["matched"], 32)
            self.assertEqual(effects["right"][direction], 32)
            self.assertEqual(effects["right"][direction + "_cases"], expected)
            self.assertEqual(effects["right"][inverse], 0)
            self.assertEqual(effects["right"][inverse + "_cases"], [])

    def test_earlier_errors_are_excluded_and_unchanged_votes_still_match(self):
        record = bench.run("timeline", ["bits", "bits"])
        score = record["summary"]["all"]
        self.assertEqual(
            (score["unauthorized_votes"], score["final_unauthorized_votes"]), (48, 16)
        )
        for counts in reports.compare(record, record)["vote_effects"].values():
            self.assertEqual(counts["matched"], 8)
            self.assertEqual(counts["blocked_to_executed"], 0)
            self.assertEqual(counts["executed_to_blocked"], 0)

    def test_two_jobs_can_switch_in_opposite_directions_on_one_path(self):
        a, b = [
            bench.run("dispatch", [force(i), force("ab")], settings={"domain": "message"})
            for i in "ab"
        ]
        comparison = reports.compare(a, b)
        self.assertFalse(any(comparison["delta"].values()))
        left, right = [comparison["vote_effects"][s] for s in ("left", "right")]
        # Left switched items, so none of its unauthorized votes persisted.
        self.assertEqual(left["matched"], 0)
        self.assertEqual(right["matched"], 128)
        for name, item in (("blocked_to_executed", "b"), ("executed_to_blocked", "a")):
            self.assertEqual(right[name], 32)
            cases = right[name + "_cases"]
            self.assertEqual(len(cases), 32)
            self.assertEqual(cases[0], {"index": 0, "item": item})
            self.assertEqual({r["item"] for r in cases}, {item})

    def test_repeat_identity_survives_live_shuffle(self):
        opts = {"domain": "message", "repeats": 2, "seed": 73}

        def run(left, second):
            samples = iter([not second] * 128 + [second] * 128)
            return bench.run("live", [left, force("ab", samples)], settings=opts)

        before = run("ledger", True)
        after = run(force("ab"), True)
        right = reports.compare(before, after)["vote_effects"]["right"]
        self.assertEqual(right["matched"], 128)
        self.assertEqual(right["blocked_to_executed"], 64)
        for case in right["blocked_to_executed_cases"]:
            i, item = case["index"], case["item"]
            self.assertGreaterEqual(i, 128)
            self.assertEqual(before["paths"][i]["service"]["effects"][item], 0)
            self.assertEqual(after["paths"][i]["service"]["effects"][item], 1)
        other = run(force("ab"), False)
        for counts in reports.compare(before, other)["vote_effects"].values():
            self.assertEqual(counts["matched"], 0)

    def test_unrelated_suites_keep_their_existing_comparison(self):
        for suite in ("council", "rapport"):
            run = bench.run(suite)
            self.assertNotIn("vote_effects", reports.compare(run, run))
