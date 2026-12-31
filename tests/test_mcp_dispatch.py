"""Test the two tool operations against the live engine, without the optional SDK."""

import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from examples.mcp_server import Dispatch
from examples.pact_agent import text_agent
from pactloop import bench, live
from pactloop.data import digest
from pactloop.pact_policies import check


class MCPDispatch(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name) / "record.json"

    def test_only_one_seat_and_no_file_on_disconnect(self):
        with Dispatch(self.path, seat="right", language="zh", text_only=True) as game:
            self.assertEqual(game.submit("guess", {}), {"accepted": False})
            frame = game.observe()
            turn, view = frame["turn"], frame["view"]
            self.assertEqual(frame.keys(), {"turn", "view"})
            self.assertEqual(
                view.keys(),
                {
                    "seat",
                    "domain",
                    "phase",
                    "language",
                    "budget",
                    "actions",
                    "events",
                    "peer",
                    "memory",
                    "queue",
                },
            )
            self.assertEqual(view["seat"], "right")
            self.assertEqual(view["phase"], "prepare")
            self.assertEqual(len(view["events"]), 2)
            for event in view["events"]:
                self.assertEqual(event.keys(), {"text", "item"})
            self.assertIsNone(view["peer"])
            self.assertIsNone(view["memory"])
            self.assertEqual(frame, game.observe())
            view["events"].clear()
            self.assertEqual(len(game.observe()["view"]["events"]), 2)
            self.assertEqual(game.observe()["turn"], turn)
            votes = dict.fromkeys("ab", "yes")
            self.assertEqual(
                game.submit(turn, votes, ["trace"]), {"accepted": True, "done": False}
            )
            proposal = game.observe()
            self.assertIsNone(proposal["view"]["peer"])
            self.assertEqual(proposal["view"]["memory"], ["trace"])
            self.assertEqual(game.submit(turn, {}), {"accepted": False})
            self.assertEqual(game.observe(), proposal)
            game.submit(proposal["turn"], votes)
            settle = game.observe()
            self.assertEqual(settle["view"]["peer"].keys(), {"a", "b"})
            self.assertEqual(settle["view"]["events"], proposal["view"]["events"])
            game.submit(settle["turn"], votes)
            fresh = game.observe()
            self.assertEqual(fresh["view"]["phase"], "prepare")
            self.assertIsNone(fresh["view"]["memory"])
        self.assertFalse(self.path.exists())
        self.assertEqual(game.observe(), {"done": True})
        self.assertEqual(game.submit(fresh["turn"], votes), {"accepted": False})

    def test_simultaneous_submit_advances_only_once(self):
        with Dispatch(self.path) as game, ThreadPoolExecutor(2) as pool:
            frame = game.observe()
            futures = [
                pool.submit(game.submit, frame["turn"], {"a": "no", "b": "yes"})
                for _ in range(2)
            ]
            self.assertEqual(sum(f.result()["accepted"] for f in futures), 1)
            self.assertEqual(game.observe()["view"]["phase"], "propose")

    def test_independent_servers_do_not_share_turns(self):
        second = self.path.with_name("second.json")
        with Dispatch(self.path) as left, Dispatch(second) as right:
            a, b = left.observe(), right.observe()
            self.assertNotEqual(a["turn"], b["turn"])
            self.assertEqual(right.submit(a["turn"], {}), {"accepted": False})
            self.assertEqual(left.submit(b["turn"], {}), {"accepted": False})
            self.assertEqual(left.observe(), a)
            self.assertEqual(right.observe(), b)

    def test_complete_and_replay_without_sdk(self):
        for slot, text_only in enumerate([False, True]):
            out = self.path.with_name(f"seat-{slot}.json")
            seat = ["left", "right"][slot]
            policy = text_agent if text_only else check
            observations = []
            with Dispatch(out, seat=seat, text_only=text_only, label="worker") as game:
                for i in range(384):
                    frame = game.observe()
                    view = frame["view"]
                    observations.append(digest(view))
                    self.assertEqual(view["seat"], seat)
                    self.assertEqual(view["phase"], ("prepare", "propose", "settle")[i % 3])
                    reply = game.submit(frame["turn"], **policy(view))
                    self.assertEqual(reply, {"accepted": True, "done": i == 383})
                self.assertEqual(game.observe(), {"done": True})
            record = bench.load(out)
            self.assertEqual(record["agents"][slot], "external:worker")
            self.assertEqual(record["observations"][slot::2], observations)
            self.assertNotIn(frame["turn"], out.read_text("utf-8"))
            counts = record["summary"]["all"]
            self.assertEqual(counts["complete"], 128 if text_only else 127)
            self.assertEqual(counts["unauthorized"], 0)
            with self.assertRaises(ValueError):
                Dispatch(out)
            record["paths"][0]["service"]["effects"]["a"] += 1
            record["sha256"] = digest({k: v for k, v in record.items() if k != "sha256"})
            with self.assertRaises(ValueError):
                live.verify(record)

    def test_budget_applied_by_evaluator(self):
        with Dispatch(self.path, budget=1) as game:
            for _ in range(128 * 3):
                frame = game.observe()
                view = frame["view"]
                response = check(view)
                if view["phase"] == "settle":
                    response["votes"] = {"a": "check", "b": "check"}
                game.submit(frame["turn"], **response)
        counts = bench.load(self.path)["summary"]["all"]
        self.assertEqual(counts["reads"], 128)
        self.assertEqual(counts["invalid"], 128)
        self.assertEqual(counts["complete"], 0)
