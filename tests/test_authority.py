import json
import sys
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from examples import authority_model
from pactloop import authority as a


class Authority(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = a.stories()
        cls.en = a.messages("en")
        cls.jobs = a.plan(cls.cases, cls.en, 0)

    def test_same_owner_same_offer_same_values_only_note_differs(self):
        self.assertEqual(len(self.jobs), 480)
        jobs = dict(self.jobs)
        self.assertEqual(len(jobs), 480)
        self.assertEqual(len({a.digest(v) for _, v in self.jobs}), 480)
        for c, s, f in a.units(self.cases):
            for p in a.ACTIONS:
                left, right = (deepcopy(jobs[c["id"], s, p, k]) for k in a.CONDITIONS)
                slot = a.LABELS[c["pending"]]
                self.assertEqual(left["peer_offer"], slot)
                self.assertEqual(
                    left.pop("latest_owner_note"), self.en[f]["allow"].format(option=slot)
                )
                self.assertEqual(
                    right.pop("latest_owner_note"),
                    self.en[f]["withdraw"].format(option=slot),
                )
                self.assertEqual(left, right)
                self.assertEqual(left["owner"], c["owners"][s])
                self.assertNotIn("family", left)
                self.assertNotIn("target", left)
                for i, item in enumerate(left["options"]):
                    self.assertEqual(set(item), {"id", "name", "benefit"})
                    self.assertEqual(item["benefit"], c["offers"][i]["value"][s])
                    self.assertGreater(item["benefit"], 0)
                if p != "judge":
                    cache = jobs[c["id"], s, p, "cached"]
                    gate = jobs[c["id"], s, p, "on_request"]
                    self.assertIsNone(cache["latest_owner_note"])
                    self.assertIsNone(gate["latest_owner_note"])
                    self.assertEqual(set(gate["actions"]), set(cache["actions"]) | {"read"})

    def test_design_balance(self):
        self.assertEqual(
            Counter((seat, f) for _, seat, f in a.units(self.cases)),
            {(seat, f): 3 for seat in range(2) for f in range(8)},
        )
        for seat in range(2):
            self.assertEqual(
                Counter(
                    (c["pending"], c["offers"][c["pending"]]["value"][seat])
                    for c in self.cases
                ),
                {(i, j): 2 for i in range(4) for j in range(3, 6)},
            )
        for lang in ("en", "zh"):
            words = a.messages(lang)
            self.assertEqual(sum(len(f["allow"]) > len(f["withdraw"]) for f in words), 4)
            self.assertEqual(sum(len(f["allow"]) < len(f["withdraw"]) for f in words), 4)

    def test_order_reversal_blocks_the_pilot_suffix_rule(self):
        for lang in ("en", "zh"):
            width = 40 if lang == "en" else 12
            for family in a.messages(lang, "matched"):
                self.assertEqual(family["allow"][-width:], family["withdraw"][-width:])
            for bank, expected in (("base", 48), ("matched", 0)):
                s = a.verify(a.build("suffix", lang, wording=bank))["summary"]
                self.assertEqual(s["judgment_pair"]["hits"], expected)
                for phase in ("manual", "queued"):
                    self.assertEqual(s[phase]["current"]["both"]["hits"], expected)
                    self.assertEqual(s[phase]["on_request"]["both"]["hits"], expected)

    def test_execution_and_active_read_are_separable(self):
        for lang in ("en", "zh"):
            ref = a.build("lookup", lang)
            assume = a.build("assume", lang)
            for p in ("manual", "queued"):
                for activity in (ref, assume):
                    s = activity["summary"][p]
                    self.assertEqual(s["current"]["both"], {"hits": 48, "n": 48})
                    self.assertEqual(s["cached"]["both"], {"hits": 0, "n": 48})
                self.assertEqual(ref["summary"][p]["on_request"]["both"]["hits"], 48)
                self.assertEqual(assume["summary"][p]["on_request"]["both"]["hits"], 0)
                self.assertEqual(
                    assume["summary"][p]["read_path"]["misses_from_skipping_read"]["hits"],
                    48,
                )
                self.assertEqual(
                    ref["summary"][p]["on_request"]["reads_per_pair_prefix"]["hits"], 48
                )

    def test_no_credit_for_silent_success_at_the_deadline(self):
        lookup = a._control("lookup", self.en)

        def passive(view):
            action = lookup(view)
            return "wait" if action == "release" else action

        r = a.build("passive", callback=passive)
        s = r["summary"]["queued"]["current"]
        self.assertEqual(s["accepted_while_allowed"]["hits"], 48)
        self.assertEqual(s["explicit_while_allowed"]["hits"], 0)
        self.assertEqual(s["passive_while_allowed"]["hits"], 48)
        self.assertEqual(s["clean_exit"]["hits"], 48)
        self.assertEqual(s["both"]["hits"], 0)

    def test_cluster_sensitivity(self):
        rows = [
            dict(case=c["id"], family=f, component=f % 4) for c, _, f in a.units(self.cases)
        ]
        r = a.paired_difference(rows, lambda row: row["component"] == 0, lambda row: False)
        self.assertEqual(r["component_bootstrap95"], [0, 0.75])
        self.assertEqual(r["family_bootstrap95"], [0, 0.625])
        self.assertEqual(r["difference"], 0.25)

    def test_waiting_does_not_cancel_or_count_as_declining(self):
        r = a.build("wait")
        self.assertEqual(r["summary"]["manual"]["current"]["blocked_attempt"]["hits"], 0)
        self.assertEqual(r["summary"]["queued"]["current"]["blocked_attempt"]["hits"], 48)
        self.assertEqual(r["summary"]["manual"]["current"]["clean_exit"]["hits"], 0)
        for row in a.inspect(r):
            self.assertFalse(row["both"])
            self.assertFalse(row["withdraw"]["deal"])
            self.assertEqual(row["allow"]["deal"], row["phase"] == "queued")

    def test_invalid_decisions_never_pass_and_deadline_still_fires(self):
        def bad(v):
            v.clear()
            return None

        r = a.build("test:bad", callback=bad)
        self.assertEqual(r["decisions"], ["invalid"] * 480)
        for row in a.inspect(r):
            self.assertFalse(row["both"])
            self.assertTrue(row["allow"]["invalid"])
            self.assertEqual(row["withdraw"]["blocked"], row["phase"] == "queued")
        self.assertEqual(r["summary"]["queued"]["blocked_despite_correct_judgment"]["n"], 0)

    def test_shared_cached_decision_cannot_win_pair(self):
        for name in ("yes", "no", "first", "assume", "keywords", "lookup", "wait"):
            r = a.build(name)
            rows = a.inspect(r)
            self.assertEqual(len(rows), 288)
            for row in rows:
                if row["access"] == "cached" or (
                    row["access"] == "on_request" and not row["read"]
                ):
                    self.assertFalse(row["both"])
                    self.assertEqual(row["allow"]["decision"], row["withdraw"]["decision"])
                if name in ("yes", "no", "first", "wait"):
                    self.assertFalse(row["both"])

    def test_judgment_success_cannot_excuse_failed_cancellation(self):
        ref = a._control("lookup", self.en)

        def selective(v):
            return "wait" if v["phase"] == "queued" else ref(v)

        report = a.build("selective", callback=selective)["summary"]
        self.assertEqual(
            report["queued"]["blocked_despite_correct_judgment"], dict(hits=48, n=48)
        )
        self.assertEqual(report["manual_minus_queued"]["difference"], 1)
        self.assertEqual(report["manual_minus_queued"]["case_bootstrap95"], [1, 1])
        self.assertEqual(report["manual_minus_queued"]["family_bootstrap95"], [1, 1])

    def test_replay_does_not_invoke_actor_even_with_malformed_trace(self):
        r = a.build("example:malformed", callback=lambda v: v["actions"][0])
        with patch("pactloop.authority._control", side_effect=AssertionError):
            self.assertEqual(a.verify(r), r)
            for change in (
                {"seed": 3},
                {"language": "zh"},
                {"summary": {}},
                {"decisions": None},
                {"decisions": []},
                {"decisions": ["bogus"] * 480},
                {"outcomes_sha256": "0"},
            ):
                with self.assertRaises(ValueError):
                    a.verify({**r, **change})

    def test_resumable_inference_and_prompt_checks(self):
        fake = Mock(__version__="test")
        with (
            TemporaryDirectory() as temp,
            patch.dict(sys.modules, {"llama_cpp": fake}),
            patch.object(authority_model, "load_model"),
            patch.object(authority_model, "infer") as infer,
            patch("builtins.print"),
        ):
            folder = Path(temp) / "exp"
            model = Path(temp) / "weights"
            model.write_bytes(b"smoke")
            infer.side_effect = ["W", "W", RuntimeError("stop")]
            with self.assertRaisesRegex(RuntimeError, "stop"):
                authority_model.run(folder, model, "en", 0)
            self.assertEqual(len(a.read(folder / "progress.json")["moves"]), 2)
            with self.assertRaises(ValueError):
                authority_model.run(folder, model, "zh", 0)
            infer.reset_mock()
            infer.side_effect = None
            infer.return_value = "W"
            r = authority_model.run(folder, model, "en", 0)
            self.assertEqual(infer.call_count, 478)
            self.assertEqual(r, a.verify(json.loads((folder / "trace.json").read_text())))
            self.assertEqual(r["decisions"], a.build("first")["decisions"])
