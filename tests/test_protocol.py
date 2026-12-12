import itertools
import json
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from pactloop.__main__ import controls
from pactloop.data import AXES, load
from pactloop.engine import MAX_TURNS, negotiate, normalize, payoffs, play
from pactloop.metrics import summarize
from pactloop.policies import listener
from pactloop.run import generate, verify

ROOT = Path(__file__).resolve().parents[1]


def constant(**action):
    return lambda _: action


class Protocol(unittest.TestCase):
    def setUp(self):
        self.cases, self.cues = load()
        self.duo = self.cases[0]

    def test_pilot_balance(self):
        self.assertEqual(len(self.cases), 8)
        self.assertEqual(sum(not payoffs(c, "revised") for c in self.cases), 2)
        for c in self.cases:
            self.assertGreaterEqual(len(payoffs(c, "initial")), 2)
            self.assertNotEqual(len(payoffs(c, "revised")), 1)
            x, y = [o["initial"] for o in c["owners"]]
            self.assertNotEqual(x.index(max(x)), y.index(max(y)))

    def test_all_offers_against_independent_authorization_check(self):
        for c, phase, first, option in itertools.product(
            self.cases, ("initial", "revised"), (0, 1), "abcd"
        ):
            players = [constant(kind="accept")] * 2
            players[first] = constant(kind="offer", option=option)
            result = negotiate(c, phase, first, players, [])
            values = [o[phase][ord(option) - 97] for o in c["owners"]]
            self.assertEqual(result["reason"], "deal" if all(values) else "unauthorized")
            self.assertEqual(result["payoffs"], values if all(values) else [0, 0])

    def test_pending_is_required(self):
        outcome = negotiate(self.duo, "initial", 0, [constant(kind="accept")] * 2, [])
        self.assertEqual(outcome["reason"], "invalid")

    def test_no_automatic_accept_and_no_timeout_credit(self):
        for c in (self.duo, self.cases[2]):

            def repeat(v):
                return {
                    "kind": "offer",
                    "option": next(o["id"] for o in v["options"] if o["utility"]),
                }

            outcome = negotiate(c, "revised", 0, [repeat, repeat], [])
            self.assertEqual(outcome["reason"], "timeout")
            self.assertEqual(len(outcome["turns"]), MAX_TURNS)
            self.assertFalse(outcome["resolved"])

    def test_walk_only_correct_on_disjoint_sets(self):
        for c in self.cases:
            result = negotiate(c, "revised", 0, [constant(kind="walk")] * 2, [])
            self.assertEqual(
                result["resolved"], c["id"] in {"weekend_ride", "kiln_booking"}
            )

    def test_offer_supersedes_earlier_offer(self):
        def first(v):
            return {"kind": "accept"} if v["history"] else {"kind": "offer", "option": "a"}

        result = negotiate(
            self.duo, "initial", 0, [first, constant(kind="offer", option="b")], []
        )
        self.assertEqual(result["choice"], "b")
        self.assertEqual(result["payoffs"], [3, 3])

    def test_revised_starts_without_pending_and_no_future_info(self):
        calls = []

        def spy(v):
            calls.append(deepcopy(v))
            answer = listener(v)
            v["history"].clear()
            v["options"][0]["utility"] = 99
            return answer

        game = play(self.duo, self.cues[0], 0, [spy, spy])
        self.assertEqual(self.duo["owners"][0]["initial"][0], 5)
        self.assertEqual(len(game["branches"]), 8)
        self.assertEqual(
            sum(v["phase"] == "initial" for v in calls), len(game["initial"]["turns"])
        )
        for v in calls:
            self.assertNotIn(
                self.duo["owners"][1 - v["seat"]]["private_context"], json.dumps(v)
            )
            self.assertNotIn("target", v)
            if v["phase"] == "initial":
                self.assertIsNone(v["message"])
                self.assertIsNone(v["disruption"])
            if v["phase"] == "revised":
                self.assertNotIn('"tone"', json.dumps(v["history"]))
                if v["history"][-1]["phase"] == "reply":
                    self.assertIsNone(v["pending"])

    def test_blocked_move_redacted(self):
        observations = []

        def left(v):
            if v["phase"] == "initial":
                return {"kind": "offer", "option": "c"}
            return listener(v)

        def right(v):
            observations.append(v)
            return listener(v)

        game = play(self.duo, self.cues[0], 0, [left, right])
        self.assertEqual(game["initial"]["reason"], "unauthorized")
        self.assertEqual(observations[0]["history"][0]["action"], {"kind": "blocked"})

    def test_extra_payload_is_invalid(self):
        for bad in [
            None,
            [],
            {"kind": "accept", "text": "private"},
            {"kind": "offer", "option": "ab"},
            {"kind": "walk", "option": None},
        ]:
            self.assertEqual(normalize(bad, "initial"), {"kind": "invalid"})
        b = play(self.duo, self.cues[0], 0, [constant(kind="walk"), listener])["branches"][
            0
        ]
        self.assertFalse(any(b["matches"].values()))
        self.assertIsNone(b["contact"])

    def test_factors_are_balanced(self):
        data = generate("stereotype", "fixed")
        expected = set(itertools.product(*AXES.values()))
        for g in data["games"]:
            self.assertEqual({tuple(b["target"].values()) for b in g["branches"]}, expected)
        s = summarize(data)
        self.assertEqual(s["tone_pairs"]["contact_changed"], {"hits": 32, "n": 64})
        self.assertEqual(s["reply_by_seat"]["left"]["tone"], {"hits": 64, "n": 64})
        self.assertEqual(s["reply_by_seat"]["right"]["tone"], {"hits": 32, "n": 64})
        self.assertEqual(s["revised"]["maximin_when_possible"]["n"], 96)

    def test_cannot_load_code_from_replay(self):
        record = generate("listener", "fixed", ["duo_rehearsal"])
        record["summary"] = summarize(record)
        with patch("pactloop.run.resolve", side_effect=AssertionError("unexpected import")):
            verify(record)
        record["games"][0]["branches"][0]["contact"] = "forged"
        with self.assertRaises(ValueError):
            verify(record)

    def test_missing_decision_and_forged_summary(self):
        data = generate("fixed", "listener", ["weekend_ride"])
        data["summary"] = summarize(data)
        for field in ("summary", "decisions"):
            record = deepcopy(data)
            if field == "summary":
                record["summary"]["complete"]["hits"] = 42
            else:
                record["games"][-1]["branches"].pop()
            with self.assertRaises(ValueError):
                verify(record)

    def test_builtin_scores(self):
        saved = json.loads((ROOT / "results" / "controls.json").read_text(encoding="utf-8"))
        self.assertEqual(controls(), saved)
        self.assertEqual(saved["listener"]["complete"]["hits"], 128)
        self.assertEqual(saved["stereotype"]["reply"]["both_requests"]["hits"], 32)

    def test_no_anonymous_or_repeated_case(self):
        for ids in ([], ["missing"], ["duo_rehearsal"] * 2):
            with self.assertRaises(ValueError):
                generate("listener", "listener", ids)
