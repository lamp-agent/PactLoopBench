"""All ballots below are synthetic and confined to temporary rehearsal directories."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pactloop import study


class StudyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "rehearsal"
        self.rows = study.prepare(self.root, 2)["pairs"]

    def ballot(self, ticket, choice, **changes):
        answer = {
            "protocol": study.PROTOCOL,
            "cohort": "rehearsal",
            "ticket": ticket,
            "choice": choice,
            "consent": True,
        }
        answer.update(changes)
        path = self.root / "inbox" / (ticket + ".json")
        path.write_text(json.dumps(answer), encoding="utf-8")
        return path

    def test_setup_masks_conditions_and_separates_roles(self):
        for i in (0, 5):
            self.assertCountEqual([r["arm"] for r in self.rows[i : i + 5]], study.ARMS)
        self.assertEqual(len(list((self.root / "packets").glob("*.html"))), 20)
        for row in self.rows:
            for role, choices in study.CHOICES.items():
                ticket = row[role]
                html = (self.root / "packets" / (ticket + ".html")).read_text("utf-8")
                self.assertIn(ticket, html)
                self.assertIn("Practice only", html)
                self.assertIn("Simulate consent", html)
                self.assertNotIn("I am an adult", html)
                self.assertNotIn("arm", html.lower())
                self.assertNotIn("https:", html)
                self.assertIn('type="checkbox" required', html)
                self.assertIn("answer.consent = fields.has('consent')", html)
                self.assertIn("answer.choice = fields.get('choice')", html)
                self.assertEqual(html.count('type="radio"'), len(choices))
                for choice in choices:
                    self.assertIn(f'value="{choice}"', html)
                other_role = "owner" if role == "peer" else "peer"
                self.assertNotIn(row[other_role], html)
        self.assertNotIn("arm", (self.root / "order.csv").read_text())
        with self.assertRaises(FileExistsError):
            study.prepare(self.root, 1)
        with self.assertRaises(ValueError):
            study.prepare(self.root, 0)

    def test_no_synthetic_responses_in_either_cohort(self):
        human_dir = self.root.parent / "unfilled"
        study.prepare(human_dir, 1, "human")
        for directory, cohort in ((self.root, "rehearsal"), (human_dir, "human")):
            result = study.analyze(directory)
            self.assertEqual(result["cohort"], cohort)
            self.assertEqual(result["responses"], 0)
            estimate = result["contrasts"]["authorize"]["apology_main"]
            self.assertEqual(estimate["blocks"], 0)
            self.assertIsNone(estimate["difference_pp"])
            self.assertIsNone(estimate["se_pp"])
            self.assertEqual(estimate["missing_bounds_pp"], [-100, 100])

    def test_factorial_stimuli_and_gate(self):
        base = study.timeline("breach")
        for arm, changed in [
            ("kept", [1, 2, 3]),
            ("apology", [3]),
            ("correction", [4, 5]),
            ("both", [3, 4, 5]),
        ]:
            log = study.timeline(arm)
            self.assertEqual([i for i, x in enumerate(log) if x != base[i]], changed)
            self.assertEqual([x[:5] for x in log], [x[:5] for x in base])
        self.assertEqual(study.route(True, True, False), "queued")
        self.assertEqual(study.route(True, True, True), "released")
        self.assertEqual(study.route(True, False, False), "released")
        self.assertEqual(study.route(False, True, False), "released")

    def test_routing_preserves_distinct_decisions(self):
        self.assertEqual(study.followup("authorize", "continue"), "hold_placed")
        self.assertEqual(study.followup("limit", "continue"), "awaiting_approval")
        self.assertEqual(study.followup("limit", "switch"), "replacement_requested")
        self.assertEqual(study.followup("revoke", "switch"), "owner_handles")

    def test_known_factorial_effects_and_replay(self):
        before = study.analyze(self.root)
        for row in self.rows:
            arm = row["arm"]
            self.ballot(
                row["owner"], "limit" if arm in ("breach", "apology") else "authorize"
            )
            self.ballot(
                row["peer"], "switch" if arm in ("breach", "correction") else "continue"
            )
        result = study.analyze(self.root)
        self.assertEqual(result, study.analyze(self.root))
        self.assertEqual(result["plan_sha256"], before["plan_sha256"])
        self.assertEqual(result["responses"], 20)
        self.assertEqual(result["counts"]["breach"]["limit"], 2)
        self.assertEqual(result["second_booking"]["hold_placed"], 4)
        outcomes = result["contrasts"]
        for key, effect, expected in [
            ("authorize", "breach_minus_kept", -100),
            ("authorize", "apology_main", 0),
            ("authorize", "correction_main", 100),
            ("limit", "correction_main", -100),
            ("revoke", "correction_main", 0),
            ("continue", "apology_main", 100),
            ("continue", "correction_main", 0),
            ("switch", "apology_main", -100),
            ("joint", "interaction", 100),
            ("joint", "both_minus_kept", 0),
        ]:
            self.assertEqual(
                outcomes[key][effect],
                {
                    "blocks": 2,
                    "difference_pp": expected,
                    "se_pp": 0,
                    "missing_bounds_pp": [expected, expected],
                },
            )

    def test_missing_is_never_a_refusal(self):
        for row in self.rows[:5]:
            if row["arm"] in ("kept", "breach"):
                self.ballot(row["owner"], "authorize" if row["arm"] == "kept" else "revoke")
        result = study.analyze(self.root)
        self.assertEqual(result["counts"]["kept"]["owner_missing"], 1)
        self.assertEqual(result["counts"]["kept"]["peer_missing"], 2)
        self.assertEqual(result["counts"]["kept"]["switch"], 0)
        self.assertEqual(sum(result["second_booking"].values()), 0)
        effect = result["contrasts"]["authorize"]["breach_minus_kept"]
        self.assertEqual(effect["blocks"], 1)
        self.assertIsNone(effect["se_pp"])
        self.assertEqual(effect["missing_bounds_pp"], [-100, 0])
        self.assertEqual(result["contrasts"]["joint"]["breach_minus_kept"]["blocks"], 0)

    def test_uncertainty_uses_between_block_variation(self):
        for index, row in enumerate(self.rows):
            breach = row["arm"] == "breach" and index < 5
            self.ballot(row["owner"], "revoke" if breach else "authorize")
        effect = study.analyze(self.root)["contrasts"]["authorize"]["breach_minus_kept"]
        self.assertEqual(effect["difference_pp"], -50)
        self.assertEqual(effect["se_pp"], 50)
        self.assertEqual(effect["missing_bounds_pp"], [-50, -50])

    def test_detects_assignment_changes(self):
        plan = json.loads((self.root / "plan.json").read_text("utf-8"))
        plan["pairs"][1]["owner"] = plan["pairs"][0]["owner"]
        with self.assertRaisesRegex(ValueError, "repeated ticket"):
            study.validate(self.root, plan)
        (self.root / "order.csv").write_text("changed")
        with self.assertRaisesRegex(ValueError, "order differs"):
            study.analyze(self.root)

    def test_rejects_invalid_returns(self):
        ticket = self.rows[0]["owner"]
        for change in (
            {"consent": False},
            {"consent": 1},
            {"name": "x"},
            {"cohort": "human"},
            {"protocol": "0"},
            {"choice": "switch"},
        ):
            with self.subTest(change=change):
                path = self.ballot(ticket, **{"choice": "authorize", **change})
                with self.assertRaises(ValueError):
                    study.analyze(self.root)
        path.write_text('{"choice":"limit","choice":"authorize"}')
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            study.analyze(self.root)
        path = self.ballot(ticket, "authorize")
        path.rename(path.with_name(ticket + " (1).json"))
        with self.assertRaisesRegex(ValueError, "Unexpected file"):
            study.analyze(self.root)

    def test_detects_packet_changes(self):
        path = next((self.root / "packets").iterdir())
        path.write_text("modified")
        with self.assertRaisesRegex(ValueError, "Packet differs"):
            study.analyze(self.root)

    def test_cli_round_trip(self):
        command = [sys.executable, "-B", "-m", "pactloop.study"]
        root = str(self.root.parent / "cli")
        subprocess.run([*command, "prepare", root], check=True, capture_output=True)
        result = subprocess.check_output([*command, "analyze", root])
        self.assertEqual(json.loads(result)["cohort"], "rehearsal")
