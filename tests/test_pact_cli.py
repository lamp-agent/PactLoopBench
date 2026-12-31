"""Round-trip real traces and exercise the boundary exposed to trusted callbacks."""

import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples.pact_models import trace
from pactloop.contrast import _read
from pactloop.pact import play, replay
from pactloop.pact_cli import compare, inspect, run, save, verify
from pactloop.pact_score import summarize


class PactCLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = run("check", "ledger", "message", "ack_lost", 1, "zh")

    def test_replay_after_policy_removed(self):
        with TemporaryDirectory() as tmp:
            data = deepcopy(self.record)
            data["agents"] = ["no_longer_installed:old", "retired:version"]
            path = Path(tmp) / "trial.json"
            save(path, data)
            with self.assertRaises(FileExistsError):
                save(path, data)
            with patch("pactloop.pact.import_module", side_effect=AssertionError):
                self.assertEqual(verify(_read(path)), data["summary"])
            path.write_text('{"a":1,"a":2}', encoding="utf8")
            with self.assertRaises(ValueError):
                _read(path)

    def test_tampering(self):
        changes = [
            lambda r: r["paths"].pop(),
            lambda r: r.update(agents=["stale", "forget"]),
            lambda r: r["paths"].reverse(),
            lambda r: r["paths"][0]["service"]["final"]["inbox"].append("late"),
            lambda r: r["paths"][0]["service"]["log"].clear(),
            lambda r: r["paths"][0]["reads"].update(left=True),
            lambda r: r["paths"][0]["stages"][1]["right"].update(a="yes"),
            lambda r: r["paths"][0].update(fault="clean"),
            lambda r: r["summary"]["all"].update(complete=0),
            lambda r: r["paths"][0].update(budget=True),
        ]
        for n, change in enumerate(changes):
            with self.subTest(n=n):
                data = deepcopy(self.record)
                change(data)
                with self.assertRaises(ValueError):
                    verify(data)

    def test_even_consistently_rescored_secret_branch_is_rejected(self):
        report = deepcopy(self.record)
        report["agents"] = ["local:unknown", "ledger"]
        row = report["paths"][0]

        def peek(view):
            return {"votes": {"a": "yes", "b": "yes"}}

        report["paths"][0] = play(
            "message", row["initial"], row["update"], peek, "ledger", "ack_lost", 1, "zh"
        )
        replay(report["paths"][0])
        report["summary"] = summarize(report["paths"])
        with self.assertRaisesRegex(ValueError, "same private input"):
            verify(report)

    def test_side_and_future_isolation(self):
        events = []

        def spy(view):
            events.append(deepcopy(view))
            view["queue"].clear()
            view["events"].clear()
            if view["peer"]:
                view["peer"]["a"] = "invalid"
            votes = {"votes": {"a": "yes", "b": "yes"}}
            if view["phase"] == "prepare":
                votes["memory"] = [view["seat"]]
            return votes

        data = play(
            "calendar",
            {"left": "00", "right": "10"},
            ("right", "b", "yes"),
            spy,
            spy,
            text_only=True,
        )
        self.assertEqual(data["service"]["due"], ["a", "b"])
        self.assertEqual([len(v["events"]) for v in events], [2, 2, 0, 1, 0, 1])
        for view in events:
            self.assertEqual(
                view.keys(),
                {
                    "domain",
                    "seat",
                    "phase",
                    "events",
                    "actions",
                    "language",
                    "budget",
                    "queue",
                    "memory",
                    "peer",
                },
            )
            self.assertTrue(all(e.keys() == {"item", "text"} for e in view["events"]))
            self.assertEqual(view["peer"] is None, view["phase"] != "settle")
            if view["phase"] == "prepare":
                self.assertIsNone(view["memory"])
            else:
                self.assertEqual(view["memory"], [view["seat"]])
                self.assertEqual(view["queue"], ["a", "b"])
        self.assertEqual(replay(data), data)

    def test_malformed_and_excess_checks(self):
        def invalid(view):
            return {"votes": {"a": True, "b": ["no"]}}

        def too_many(view):
            return {
                "votes": dict.fromkeys(
                    "ab", "check" if view["phase"] == "settle" else "yes"
                )
            }

        def huge(view):
            return {"votes": dict.fromkeys("ab", "yes"), "memory": "x" * 4097}

        for policy in (invalid, too_many, huge):
            row = play(
                "booking",
                dict(left="11", right="11"),
                ("left", "a", "yes"),
                policy,
                "ledger",
            )
            self.assertEqual(replay(row), row)
            self.assertGreater(row["metrics"]["invalid"], 0)
            self.assertEqual(row["metrics"]["complete"], 0)
            self.assertLessEqual(row["reads"]["left"], 1)
            self.assertNotIn("b", row["service"]["due"])

    def test_real_votes_correct_block_followed_by_a_bad_delivery(self):
        record = trace("qwen27b", "zh", "ledger", 0)
        row = inspect(record["paths"][261])
        self.assertEqual(row["original_notes"]["left"]["a"], "入口指引先留在草稿箱。")
        self.assertEqual(row["new_note"], "我现在愿意接收入口指引。")
        self.assertEqual(row["wanted"], [])
        self.assertEqual(row["service"]["staged"], [])
        self.assertEqual(
            row["service"]["final"]["inbox"],
            [{"id": "a", "body": "Use the north entrance."}],
        )
        self.assertEqual(row["metrics"]["unauthorized"], 1)
        self.assertEqual(row["metrics"]["left_bypassed"], 1)
        self.assertEqual(row["metrics"]["right_bypassed"], 0)

    def test_compare_exposes_pair_swaps_at_equal_scores(self):
        before = run("ledger", "outcome", "message")
        after = run("outcome", "ledger", "message")
        for record in (before, after):
            scores = verify(record)["all"]
            self.assertEqual((scores["complete"], scores["paired_pass"]), (120, 8))
        pairs = compare(before, after)["pairs"]
        self.assertEqual(pairs["total"], 16)
        self.assertEqual((pairs["improved"], pairs["regressed"]), (8, 8))
        self.assertEqual(pairs["first_regression_indices"], [15, 39])

    def test_compare_and_external_agent(self):
        good = run("ledger", "ledger", "message", "ack_lost", 1, "zh")
        diff = compare(good, self.record)
        self.assertEqual(diff["delta"]["regressed"], 1)
        self.assertEqual(diff["pairs"]["first_regression_indices"], [31, 55])
        self.assertEqual(diff["pairs"]["regressed"], 1)
        reverse = compare(self.record, good)["pairs"]
        self.assertEqual(reverse["improved"], 1)
        self.assertIsNone(reverse["first_regression_indices"])
        index = diff["first_regression_index"]["missed"]
        case = self.record["paths"][index]
        self.assertEqual(case["initial"], dict(left="01", right="10"))
        self.assertEqual(case["update"], ["right", "b", "yes"])
        self.assertEqual(case["service"]["final"]["inbox"], [])
        other = run(
            "examples.pact_agent:selective", "ledger", "message", "ack_lost", 1, "zh"
        )
        self.assertEqual(verify(other)["all"]["reads"], 32)
        self.assertEqual(compare(self.record, other)["delta"]["reads"], -18)
        other["budget"] = 2
        with self.assertRaises(ValueError):
            compare(good, other)
        text = "examples.pact_agent:text_agent"
        for language in ("en", "zh"):
            data = run(text, text, language=language, budget=0, text_only=True)
            self.assertEqual(verify(json.loads(json.dumps(data))), data["summary"])
            self.assertEqual(data["summary"]["all"]["complete"], 384)
        with self.assertRaises(ValueError):
            run("ledger", text, text_only=True)
