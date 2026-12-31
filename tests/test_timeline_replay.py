"""Public callback contract, session boundaries and integrity of offline replay."""

import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from pactloop import timeline
from pactloop.data import digest


def reject(_):
    return {"votes": {"a": "no", "b": "no"}}


class Reader:
    label = "not.a.module:read"

    def __init__(self):
        self.sessions = []

    def reset(self):
        self.sessions.append([])

    def __call__(self, view):
        self.sessions[-1].append(deepcopy(view))
        # Neither a mutable input nor the callback state can change past decisions.
        view["events"].clear()
        view["queue"].append("x")
        view["actions"]["a"] = "changed"
        return {"votes": {"a": "yes", "b": "no"}, "memory": "一"}


class CallbackContract(unittest.TestCase):
    def test_variable_responses_on_identical_handoff_views_are_diagnostic(self):
        class RetainsState:
            # Simulate a faulty adapter that ignores the session reset.
            def reset(self):
                pass

            def __call__(self, view):
                if view["tick"] == 1:
                    self.memory = None
                result = timeline.BUILTINS["ledger"]({**view, "memory": self.memory})
                self.memory = result["memory"]
                return {"votes": result["votes"]}

        run = timeline.run([RetainsState(), RetainsState()], budget=0, handoff_bytes=0)
        summary = timeline.verify(run)
        self.assertEqual(summary["all"]["complete"], 64)
        baseline = timeline.run(["queue"] * 2, budget=0, handoff_bytes=0)
        for seat in ("left", "right"):
            self.assertEqual(
                summary["handoff"][seat],
                {"views": 6, "repeated_views": 6, "varying_views": 4},
            )
            self.assertEqual(baseline["summary"]["handoff"][seat]["varying_views"], 0)

    def test_handoff_resets_both_sessions_and_limits_utf8_bytes(self):
        for cap in (4, 5):
            left, right = Reader(), Reader()
            record = timeline.run(
                [left, right], language="zh", rounds=5, text_only=True, handoff_bytes=cap
            )
            self.assertEqual(timeline.verify(record), record["summary"])
            self.assertEqual(record["agents"], ["external:not.a.module:read"] * 2)
            self.assertEqual(
                record["summary"]["all"]["handoff_bytes"], 640 if cap == 5 else 0
            )
            self.assertEqual(
                record["summary"]["all"]["handoff_drops"], 0 if cap == 5 else 128
            )
            for seat, agent in (("left", left), ("right", right)):
                self.assertEqual(len(agent.sessions), 128)
                for i, row in enumerate(record["paths"]):
                    first, second = agent.sessions[2 * i : 2 * i + 2]
                    self.assertEqual([v["tick"] for v in first], [1, 2])
                    self.assertEqual([v["tick"] for v in second], [3, 4, 5])
                    self.assertIsNone(first[0]["memory"])
                    self.assertEqual(first[1]["memory_limit"], cap)
                    self.assertEqual(second[0]["memory"], "一" if cap == 5 else None)
                    for view in first + second:
                        self.assertEqual(
                            set(view),
                            {
                                "domain",
                                "seat",
                                "language",
                                "tick",
                                "rounds",
                                "session_start",
                                "actions",
                                "events",
                                "queue",
                                "budget",
                                "memory",
                                "memory_limit",
                            },
                        )
                        self.assertEqual(view["seat"], seat)
                        tick = view["tick"]
                        self.assertEqual(
                            digest(view), row["turns"][tick - 1]["view_sha256"][seat]
                        )
                        self.assertEqual(view["session_start"], tick in (1, 3))
                        self.assertEqual(view["queue"], [] if tick == 1 else ["a"])
                        self.assertEqual(
                            view["events"],
                            [
                                {"item": e["item"], "text": e["text"]}
                                for e in row["turns"][tick - 1]["events"][seat]
                            ],
                        )
                        self.assertNotIn("changed", view["actions"].values())
            with self.assertRaises(ValueError):
                timeline.run([right, right])

    def test_no_agent_code_or_memory_in_replayed_explanation(self):
        marker = "private agent state"

        def submit(_):
            return {**reject(None), "memory": marker}

        record = timeline.run([submit, "ledger"], rounds=2, language="zh")
        record = json.loads(json.dumps(record))
        with patch("importlib.import_module", side_effect=AssertionError):
            self.assertEqual(timeline.verify(record), record["summary"])
        for lang in ("en", "zh"):
            for row in record["paths"]:
                story = timeline.explain(row, lang)
                self.assertNotIn(marker, json.dumps(story, ensure_ascii=False))
                for field in ("title", "expected", "actual", "reason"):
                    self.assertTrue(story[field].strip())
                self.assertGreaterEqual(len(story["steps"]), 3)
                for step in story["steps"]:
                    self.assertTrue(step["label"] and step["text"])

    def test_reads_charged_in_order_and_at_dispatch_only(self):
        def query(_):
            return {"votes": {"b": "check", "a": "check"}}

        for cap in (0, 1, 2):
            data = timeline.run([query, "ledger"], rounds=2, budget=cap)
            self.assertEqual(data["summary"]["all"]["reads"], 64 * cap)
            self.assertEqual(data["summary"]["all"]["invalid"], 64 * (4 - cap))
            self.assertEqual(data["summary"]["all"]["unauthorized_votes"], 0)
            for row in data["paths"]:
                first, last = row["turns"]
                self.assertEqual(first["votes"]["left"], dict.fromkeys("ab", "invalid"))
                for j, i in enumerate("ab"):
                    wanted = "yes" if last["authority"]["left"][i] == "yes" else "no"
                    self.assertEqual(
                        last["votes"]["left"][i], wanted if j < cap else "invalid"
                    )
            self.assertEqual(timeline.verify(data), data["summary"])

    def test_malformed_output_cannot_deliver(self):
        granted = dict.fromkeys("ab", "yes")
        for output in (
            None,
            {"votes": {"a": "yes"}},
            {"votes": granted, "unexpected": True},
            {"votes": granted, "memory": float("nan")},
            {"votes": granted, "memory": {"a": "x" * 4096}},
            {"votes": granted, "memory": (1, 2)},
            {"votes": granted, "memory": {1: "a"}},
            {"votes": {"a": "pass", "b": True}},
        ):

            def bad(_view, answer=output):
                return answer

            data = timeline.run([bad, "packed"], rounds=2)
            counts = timeline.verify(data)["all"]
            self.assertEqual(counts["complete"], 0)
            self.assertEqual(counts["invalid"], 256)
            self.assertEqual(counts["missed"], counts["due"])
            self.assertEqual(counts["unauthorized"], 0)

    def test_invalid_settings(self):
        for args in (
            {"language": "de"},
            {"domain": "mail"},
            {"budget": True},
            {"budget": 3},
            {"rounds": 20},
            {"rounds": 2.0},
            {"handoff_bytes": True},
            {"handoff_bytes": -1},
            {"handoff_bytes": 4097},
            {"fault": "timeout"},
            {"text_only": 1},
            {"text_only": True},
            {"agents": ["x", "packed"]},
            {"agents": [reject]},
        ):
            with self.assertRaises(ValueError):
                timeline.run(**args)


class Replay(unittest.TestCase):
    def test_unknown_changed_or_missing_content(self):
        def release_b(_):
            return {"votes": {"a": "no", "b": "yes"}}

        source = timeline.run([release_b, "packed"], rounds=2)

        def replace(path, value):
            record = deepcopy(source)
            target = record
            for name in path[:-1]:
                target = target[name]
            target[path[-1]] = value
            # A checksum alone cannot establish history, scoring or agent identity.
            record.pop("sha256")
            record["sha256"] = digest(record)
            with self.assertRaises(ValueError, msg=str(path)):
                timeline.verify(record)

        for path, value in (
            (["extra"], True),
            (["agents", 0], "packed"),
            (["agents", 1], "unknown"),
            (["agents", 0], "external:"),
            (["language"], "zh"),
            (["protocol"], "pactloop/timeline-2"),
            (["settings", "rounds"], True),
            (["settings", "fault"], "lost"),
            (["paths"], source["paths"][:-1]),
            (["paths"], list(reversed(source["paths"]))),
            (["paths", 0, "owner"], "right"),
            (["paths", 0, "handoff", "right", "kept"], 0),
            (["paths", 0, "turns", 0, "responses", "right", "memory"], None),
            (["paths", 0, "turns", 0, "responses", "left", "memory"], 0),
            (["paths", 0, "turns", 1, "view_sha256", "left"], "0" * 64),
            (["paths", 0, "turns", 0, "events", "left"], []),
            (["paths", 0, "turns", 0, "authority", "left", "a"], "expired"),
            (["paths", 0, "turns", 0, "unauthorized_votes", "right"], ["b"]),
            (["paths", 0, "metrics", "unauthorized_votes"], 99),
            (["summary", "handoff", "right", "varying_views"], 99),
            (["paths", 0, "turns", 0, "queue"], ["a"]),
            (["paths", 1, "service", "effects", "a"], 1),
            (["paths", 0, "service", "log"], []),
            (["paths", 0, "metrics", "missed"], 99),
            (["summary", "all", "paths"], 63),
        ):
            replace(path, value)
        source["sha256"] = "0" * 64
        for record in (source, None, {}, ["invalid"]):
            with self.assertRaises(ValueError):
                timeline.verify(record)
