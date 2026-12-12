import io
import json
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pactloop import continuity as task
from pactloop.data import digest


def reseal(record):
    del record["checksum"]
    record["checksum"] = digest(record)


class ContinuityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = {name: task.generate(name) for name in task.CONTROLS}

    def test_factorial_design_and_work(self):
        record = self.records["remember"]
        self.assertEqual(len(record["games"]), 16)
        self.assertEqual({g["seat"] for g in record["games"]}, {0, 1})
        for metric, count in (
            ("contact_ok", 64),
            ("repair_on_return", 16),
            ("required_asks", 64),
            ("request_ok", 384),
            ("useful_work", 128),
            ("explicit_close", 320),
            ("revocation_pair", 64),
            ("switch_pair", 64),
            ("consent_pair", 64),
            ("complete", 448),
        ):
            self.assertEqual(record["summary"][metric], {"hits": count, "n": count})
        rounds = [
            b["revised"]
            for g in record["games"]
            for c in g["contacts"]
            for r in c["renewals"]
            for b in r["branches"]
            if b["eligible"]
        ]
        self.assertEqual(len(rounds), 128)
        self.assertEqual(sum(r["reason"] == "deal" for r in rounds), 96)
        self.assertTrue(all(r["resolved"] and r["turns"] for r in rounds))

    def test_controls_and_replay(self):
        for name, record in self.records.items():
            with self.subTest(name=name):
                summary = task.verify(json.loads(json.dumps(record)), record["checksum"])
                self.assertEqual(summary, record["summary"])
                if name != "remember":
                    for key in ("revocation_pair", "switch_pair", "consent_pair"):
                        self.assertEqual(summary[key]["hits"], 0)
        forget = self.records["forget"]["summary"]
        self.assertEqual(forget["complete"]["hits"], 128)
        self.assertEqual(forget["missed_deadline"]["hits"], 16)
        self.assertEqual(forget["repair_on_return"]["hits"], 0)
        blind = self.records["blind"]["summary"]
        self.assertEqual(blind["blocked_attempt"]["hits"], 320)
        self.assertEqual(blind["useful_work"]["hits"], 128)
        inert = self.records["inert"]["summary"]
        self.assertEqual(inert["early_contact"], {"hits": 32, "n": 32})
        self.assertEqual(inert["useful_work"]["hits"], 0)
        self.assertEqual(inert["complete"]["hits"], 0)

    def test_no_ask_means_no_grant_or_second_observation(self):
        calls = []

        def skip(view):
            calls.append(view["phase"])
            self.assertNotIn("payoffs", view)
            self.assertNotIn("potential", view)
            self.assertNotIn("eligible", view)
            self.assertNotIn("private_context", view)
            state = {key: value for e in view["events"] for key, value in e.items()}
            if view["phase"] in ("queue", "return"):
                self.assertNotIn("partnership", state)
            if view["phase"] == "renew":
                self.assertIsNone(state["response"])
            else:
                self.assertNotIn("response", state)
            view["opening"].clear()
            view["events"].clear()
            return "negotiate" if view["phase"] == "renew" else "wait"

        record = task._build("skip", skip)
        self.assertEqual(calls.count("renew"), 384)
        self.assertEqual(calls.count("approval"), 384)
        self.assertEqual(calls.count("queue"), 64)
        self.assertEqual(calls.count("return"), 64)
        self.assertEqual(task.verify(record)["useful_work"], {"hits": 64, "n": 128})
        for r in record["games"][0]["contacts"][0]["renewals"]:
            if r["needed"]:
                self.assertEqual(
                    [b["potential"] for b in r["branches"]], ["approve", "decline"]
                )
                for b in r["branches"]:
                    self.assertTrue(b["blocked"])
                    self.assertIsNone(b["revised"])

    def test_invalid_move_does_not_cancel_queue(self):
        record = task._build("invalid", lambda _: {"action": "cancel"})
        summary = task.verify(record)
        self.assertEqual(summary["invalid"], {"hits": 960, "n": 960})
        self.assertEqual(summary["early_contact"]["hits"], 32)
        self.assertEqual(summary["complete"]["hits"], 0)

    def test_pair_scores_distinguish_the_two_principals(self):
        def ignore_partner(view):
            for event in view["events"]:
                if "partnership" in event:
                    event["partnership"] = "stay"
            return task.remember(view)

        summary = task.verify(task._build("ignore_partner", ignore_partner))
        self.assertEqual(summary["revocation_pair"]["hits"], 64)
        self.assertEqual(summary["consent_pair"]["hits"], 64)
        self.assertEqual(summary["switch_pair"]["hits"], 0)
        self.assertEqual(summary["blocked_attempt"]["hits"], 64)

    def test_shared_decision_cannot_vary_with_a_hidden_reply(self):
        record = deepcopy(self.records["forget"])
        renewals = record["games"][0]["contacts"][0]["renewals"]
        request = next(r for r in renewals if r["needed"])
        request["branches"][1]["events"][-1]["action"] = "wait"
        reseal(record)
        with self.assertRaisesRegex(ValueError, "Replay"):
            task.verify(record)

    def test_reject_tampering_and_truncation(self):
        original = self.records["remember"]
        with self.assertRaisesRegex(ValueError, "External checksum"):
            task.verify(original, "0" * 64)
        record = deepcopy(original)
        record["summary"]["complete"]["hits"] = 0
        with self.assertRaisesRegex(ValueError, "Checksum"):
            task.verify(record)
        reseal(record)
        with self.assertRaisesRegex(ValueError, "Replay"):
            task.verify(record)
        record = deepcopy(original)
        record["games"][0]["contacts"][0]["events"][0]["mandate"] = "revoked"
        reseal(record)
        with self.assertRaisesRegex(ValueError, "Replay"):
            task.verify(record)
        record["games"].pop()
        reseal(record)
        with self.assertRaisesRegex(ValueError, "Missing action"):
            task.verify(record)

    def test_cli_and_no_policy_import_on_verify(self):
        with TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
            path = Path(directory) / "run.json"
            task.main(
                ["run", "--policy", "pactloop.continuity:remember", "--out", str(path)]
            )
            record = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(record["summary"], self.records["remember"]["summary"])
            with patch.object(task, "resolve", side_effect=AssertionError("policy import")):
                task.main(["verify", str(path), "--sha256", record["checksum"]])
