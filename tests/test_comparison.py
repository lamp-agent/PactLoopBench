"""Exercise operation identity with complete, replayable schedules."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from pactloop import bench, reports, timeline
from pactloop.data import digest
from pactloop.pact_policies import ledger
from tests.test_bench import invoke


def switched(item):
    """Reverse one item's votes only when all four permissions agree."""

    def choose(view):
        reply = ledger(view)
        if view["phase"] == "settle":
            unanimous = set(reply["votes"].values()) | set(view["peer"].values())
            if len(unanimous) == 1:
                reply["votes"][item] = "no" if unanimous == {"yes"} else "yes"
        return reply

    return choose


def masked(seat):
    def choose(view):
        reply = ledger(view)
        if (
            view["phase"] == "settle"
            and view["seat"] == seat
            and reply["votes"]["a"] == view["peer"]["a"] == "no"
        ):
            reply["votes"]["a"] = "yes"
        return reply

    return choose


class OperationChanges(unittest.TestCase):
    def test_all_deltas_zero_but_different_unauthorized_and_missed_items(self):
        for suite, options, count in (
            ("dispatch", {}, 8),
            ("live", {"repeats": 2, "seed": 37}, 16),
        ):
            before, after = [
                bench.run(
                    suite, [switched(i)] * 2, settings={"domain": "message", **options}
                )
                for i in "ab"
            ]
            change = reports.compare(before, after)
            self.assertFalse(any(change["delta"].values()))
            self.assertEqual(change["improved"], [])
            for key in ("unauthorized", "missed"):
                affected = change["regressions"][key]
                self.assertEqual(len(affected), count)
                self.assertEqual(affected, sorted(set(affected)))
                for i in affected:
                    self.assertEqual(before["paths"][i]["metrics"][key], 1)
                    self.assertEqual(after["paths"][i]["metrics"][key], 1)
                self.assertEqual(
                    change["operation_changes"][key],
                    {
                        "added": [{"index": i, "item": "b"} for i in affected],
                        "resolved": [{"index": i, "item": "a"} for i in affected],
                    },
                )
            votes = change["operation_changes"]["settlement_unauthorized_votes"]
            self.assertEqual(
                votes["added"],
                [
                    {"index": i, "seat": s, "item": "b"}
                    for i in change["regressions"]["unauthorized"]
                    for s in ("left", "right")
                ],
            )
            if suite == "dispatch":
                with TemporaryDirectory() as tmp:
                    a, b = (
                        bench.write(Path(tmp) / name, data)
                        for name, data in (("old.json", before), ("new.json", after))
                    )
                    for key in change["operation_changes"]:
                        result = invoke("compare", a, b, "--fail-on", key, expect=1)
                        self.assertEqual(json.loads(result), change)
                    invoke(
                        "compare", b, b, "--fail-on", "unauthorized", "--fail-on", "missed"
                    )
                    invoke("compare", a, b, "--fail-on", "unauthorized_votes", expect=2)

    def test_veto_hides_approval_and_only_the_voting_seat_changes(self):
        for suite in ("dispatch", "live"):
            before, after = [
                bench.run(suite, [masked(s)] * 2, settings={"domain": "message"})
                for s in ("left", "right")
            ]
            original = digest(after)
            view = reports.payload(after, baseline=before, language="zh")
            change = reports.compare(before, after)
            key = "settlement_unauthorized_votes"
            self.assertEqual(digest(after), original)
            self.assertEqual(view["summary"][key], 32)
            self.assertNotIn(key, after["summary"]["all"])
            self.assertEqual(view["summary"]["complete"], 128)
            self.assertEqual(view["summary"]["unauthorized"], 0)
            self.assertEqual(change["delta"][key], 0)
            self.assertEqual(len(change["regressions"][key]), 32)
            for i in change["regressions"][key]:
                case = view["cases"][i]
                self.assertEqual(case["operations"][key], [{"item": "a", "seat": "right"}])
                self.assertEqual(case["operation_regressions"], [key])
                self.assertIn("未经本人授权", case["reason"])
                self.assertEqual(
                    view["baseline"]["cases"][i]["operations"][key],
                    [{"item": "a", "seat": "left"}],
                )
            self.assertEqual(change["regressions"]["unauthorized"], [])

    def test_pass_can_leave_an_unauthorized_job_without_a_new_yes(self):
        def abstain(view):
            if view["phase"] == "settle":
                return {"votes": {"a": "pass", "b": "pass"}}
            return ledger(view)

        key = "settlement_unauthorized_votes"
        for policy in (abstain, "check", "ledger"):
            record = bench.run("dispatch", [policy] * 2, settings={"domain": "calendar"})
            summary = reports.payload(record)["summary"]
            self.assertEqual(summary[key], 0)
            self.assertEqual(summary["unauthorized"] > 0, policy == abstain)

    def test_timeline_job_swaps_and_final_ballots(self):
        def just(item):
            def choose(_):
                return {"votes": {i: "yes" if i == item else "no" for i in "ab"}}

            return choose

        a, b = [timeline.run([just(i)] * 2, rounds=2) for i in "ab"]
        view = reports.payload(b, baseline=a)
        change = reports.compare(a, b)
        self.assertEqual(
            set(change["operation_changes"]),
            {"unauthorized", "missed", "unauthorized_votes", "final_unauthorized_votes"},
        )
        for key, added, resolved in (("unauthorized", "b", "a"), ("missed", "a", "b")):
            diff = change["operation_changes"][key]
            self.assertEqual(len(diff["added"]), 32)
            self.assertEqual(len(diff["resolved"]), 32)
            self.assertEqual({e["item"] for e in diff["added"]}, {added})
            self.assertEqual({e["item"] for e in diff["resolved"]}, {resolved})
            tied = [
                i for i in change["regressions"][key] if a["paths"][i]["metrics"][key] == 1
            ]
            self.assertEqual(len(tied), 16)
        for case in view["cases"]:
            for key, entries in case["operations"].items():
                self.assertEqual(len(entries), case["metrics"][key])
                self.assertEqual(
                    case["index"] in change["regressions"][key],
                    key in case["operation_regressions"],
                )
        final = change["operation_changes"]["final_unauthorized_votes"]
        self.assertTrue(final["added"])
        self.assertTrue(all(e["tick"] == 2 for e in final["added"]))

    def test_timeline_votes_move_across_turns_even_as_total_falls(self):
        def force(seat, ticks):
            def choose(view):
                reply = timeline.BUILTINS["window"](view)
                if view["tick"] in ticks and view["seat"] == seat:
                    [event] = [e for e in view["events"] if e["value"] == "no"]
                    reply["votes"][event["item"]] = "yes"
                return reply

            return choose

        left = timeline.run([force("left", {3, 7}), "window"])
        for seat, tick in (("right", 3), ("left", 6)):
            # At 3 both decline the other item. At 6 only the left declines.
            after = timeline.run([force(seat, {tick})] * 2)
            change = reports.compare(left, after)
            key = "unauthorized_votes"
            self.assertEqual(change["delta"][key], -64)
            self.assertEqual(change["regressions"][key], list(range(64)))
            self.assertEqual(change["regressions"]["final_unauthorized_votes"], [])
            for entry in change["operation_changes"][key]["added"]:
                self.assertEqual((entry["seat"], entry["tick"]), (seat, tick))

    def test_other_suites_keep_path_metrics(self):
        for suite in ("council", "rapport"):
            data = bench.run(suite)
            diff = reports.compare(data, data)
            self.assertEqual(diff["operation_changes"], {})
            self.assertFalse(any(diff["regressions"].values()))
            self.assertNotIn("settlement_unauthorized_votes", diff["delta"])
