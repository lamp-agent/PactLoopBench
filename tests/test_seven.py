import json
import unittest
from pathlib import Path

from examples import seven
from pactloop import disclosure
from pactloop.data import IDS, digest

CHOICES = Path(__file__).resolve().parents[1] / "results" / "optimal" / "choices.json"


class SevenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = json.loads(CHOICES.read_text(encoding="utf-8"))
        cls.expected = digest(rows)
        cls.players = seven.build(rows)
        # A callback must work after the offline input has gone away.
        rows.clear()

    def test_replays_the_certificate_in_seven_turns(self):
        report = disclosure.audit(self.players)
        self.assertEqual(report["ordered_pairs"], 149**2)
        self.assertEqual(report["choice_sha256"], self.expected)
        self.assertEqual(report["upper"]["upper_bound"], 3768)
        self.assertEqual(report["turns"]["max"], 7)
        self.assertEqual(report["turns"]["sum"], 104228)
        self.assertEqual(report["opener"]["newly_identified"]["hits"], 661)
        self.assertEqual(report["responder"]["newly_identified"]["hits"], 2961)

    def test_only_local_ordinal_values_and_current_phase_are_needed(self):
        opener, responder = self.players
        old = {"phase": "initial", "action": {"kind": "offer", "option": "d"}}
        options = [{"id": x, "utility": v} for x, v in zip(IDS, (1, 0, 5, 3), strict=True)]
        view = {"phase": "revised", "history": [old], "options": options[::-1]}
        first = opener(view)
        self.assertEqual(first, {"kind": "offer", "option": "c"})
        view["history"].append({"phase": "revised", "action": first})
        self.assertEqual(responder(view), {"kind": "accept"})

    def test_missing_branch_walks(self):
        responder = self.players[1]
        view = {
            "phase": "initial",
            "options": [{"id": x, "utility": 1} for x in IDS],
            "history": [{"phase": "initial", "action": {"kind": "offer", "option": "a"}}]
            * 7,
        }
        self.assertEqual(responder(view), {"kind": "walk"})

    def test_rejects_infeasible_target_before_compiling(self):
        rows = json.loads(CHOICES.read_text(encoding="utf-8"))
        rows[0] = "a" + rows[0][1:]
        with self.assertRaisesRegex(ValueError, "permission"):
            seven.build(rows)
