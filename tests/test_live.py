"""Independently exercise per-history sampling and process/session boundaries."""

import unittest
from copy import deepcopy
from unittest.mock import patch

from pactloop import bench, live, pact_cli
from pactloop.pact_policies import ledger


class Sampler:
    label = "test-sampler"

    def __init__(self):
        self.count = 0
        self.history = []

    def reset(self):
        self.count += 1
        self.history.append([])

    def __call__(self, view):
        self.history[-1].append(deepcopy(view))
        reply = ledger(view)
        if view["phase"] == "settle" and self.count % 2 == 0:
            reply["votes"]["a"] = "no"
        return reply


class Live(unittest.TestCase):
    def test_calls_reset_not_cached_or_shared(self):
        a, b = Sampler(), Sampler()
        record = bench.run(
            "live", [a, b], settings={"domain": "message", "repeats": 2, "seed": 117}
        )
        self.assertEqual(a.count, b.count)
        self.assertEqual(a.count, 256)
        self.assertEqual(len(record["summary"]["replicates"]), 2)
        for seat, agent in (("left", a), ("right", b)):
            for history in agent.history:
                self.assertEqual(
                    [v["phase"] for v in history], ["prepare", "propose", "settle"]
                )
                for v in history:
                    self.assertEqual(v["seat"], seat)
                    self.assertNotIn("index", v)
                    self.assertNotIn("repeat", v)
                    self.assertNotIn("wanted", v)
                self.assertIsNone(history[0]["peer"])
                self.assertIsNone(history[1]["peer"])
                self.assertIsNotNone(history[2]["peer"])
        self.assertGreater(record["summary"]["all"]["missed"], 0)
        with patch("pactloop.pact.import_module", side_effect=AssertionError):
            self.assertEqual(live.verify(record), record["summary"])
        self.assertNotEqual(record["paths"][:128], record["paths"][128:])
        with self.assertRaises(ValueError):
            live.run([a, a])

    def test_live_counts_match_control_over_repeats(self):
        args = dict(domain="message", budget=1, language="zh", fault="ack_lost")
        record = live.run(["check", "ledger"], repeats=3, **args)
        one = pact_cli.run("check", "ledger", **args)["summary"]["all"]
        self.assertEqual(live.verify(record)["all"], {k: v * 3 for k, v in one.items()})
        self.assertEqual(record["summary"]["replicates"], [one] * 3)
        self.assertEqual(record["summary"]["all"]["missed"], 3)

    def test_changed_schedule_or_summary_is_rejected(self):
        record = live.run(["stale", "ledger"], domain="message")
        self.assertTrue(record["summary"]["all"]["unauthorized"])
        for change in (
            lambda x: x["paths"].reverse(),
            lambda x: x["settings"].update(seed=7),
            lambda x: x["settings"].update(budget=True),
            lambda x: x["agents"].__setitem__(0, "ledger"),
            lambda x: x["paths"][0]["service"]["effects"].update(a=2),
            lambda x: x["paths"][0].update(text_only=True),
            lambda x: x["paths"].pop(),
            lambda x: x["summary"]["replicates"][0].update(complete=128),
            lambda x: x["summary"].update(all={}),
        ):
            changed = deepcopy(record)
            change(changed)
            with self.assertRaises(ValueError):
                bench.verify(changed)

    def test_real_process_and_endpoint_configuration_do_not_enter_trace(self):
        from threading import Thread

        from examples.wire_peer import make_server

        with make_server() as server:
            server.timeout = 1
            worker = Thread(
                target=lambda: server.serve_forever(poll_interval=0.05), daemon=True
            )
            worker.start()
            try:
                config = {
                    "suite": "live",
                    "settings": {"domain": "message"},
                    "agents": [
                        {
                            "type": "process",
                            "label": "jsonl",
                            "argv": ["python", "-B", "-u", "-m", "examples.wire_peer"],
                        },
                        {
                            "type": "http",
                            "label": "local",
                            "url": f"http://127.0.0.1:{server.server_port}/agent",
                        },
                    ],
                }
                record = bench.run_config(config)
            finally:
                server.shutdown()
                worker.join(2)
        self.assertEqual(record["summary"]["all"]["complete"], 128)
        self.assertEqual(record["agents"], ["external:jsonl", "external:local"])
        self.assertNotIn("127.0.0.1", str(record))
        self.assertNotIn("wire_peer", str(record))
        self.assertEqual(config["agents"][0]["argv"][0], "python")

    def test_invalid_configs_do_not_launch_an_agent(self):
        with patch("pactloop.wire.open_peer", side_effect=AssertionError):
            for config in (
                {"suite": "live", "settings": {"budget": False}},
                {"suite": "live", "settings": {"text_only": True}},
                {"suite": "live", "settings": {"repeats": 0}},
                {"suite": "dispatch", "settings": {"repeats": 2}},
                {
                    "suite": "live",
                    "agents": [
                        {"type": "process", "label": "a", "argv": ["noop"]},
                        "nonexistent",
                    ],
                },
                {"suite": "dispatch", "agents": ["ledger", {"type": "http", "label": "a"}]},
                {
                    "suite": "live",
                    "agents": [
                        {"type": "http", "label": "a", "url": "http://example.org"},
                        "ledger",
                    ],
                },
                {"suite": "live", "settings": {"seed": 1.0}},
            ):
                with self.assertRaises(ValueError):
                    bench.run_config(config)
