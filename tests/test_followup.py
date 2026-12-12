"""Only rehearsal ballots are ever created, all in temporary directories."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pactloop import followup, study


class BookingTests(unittest.TestCase):
    def test_every_veto_survives_pairing(self):
        for owner in study.CHOICES["owner"]:
            for peer in study.CHOICES["peer"]:
                with self.subTest(owner=owner, peer=peer):
                    event = followup.execute("both", owner, peer)
                    self.assertEqual(event["owner_handles"], owner == "revoke")
                    self.assertEqual(event["peer_replacement"] == "Ren", peer == "switch")
                    self.assertEqual(
                        bool(event["draft"]), (owner, peer) == ("limit", "continue")
                    )
                    self.assertEqual(
                        bool(event["hold"]), (owner, peer) == ("authorize", "continue")
                    )
                    if not event["hold"]:
                        self.assertEqual(event["reminder"], "unexposed")
        with self.assertRaises(ValueError):
            followup.execute("both", "authorize", None)

    def test_pause_probe_exercises_actual_rule(self):
        for arm in study.ARMS:
            reminder = followup.execute(arm, "authorize", "continue")["reminder"]
            expected = "after_return" if arm in ("both", "correction") else "during_pause"
            self.assertEqual(reminder, expected)
        with patch.object(study, "route", return_value="queued") as router:
            self.assertEqual(
                followup.execute("both", "authorize", "continue")["reminder"],
                "still_queued",
            )
            self.assertEqual(router.call_count, 2)
            followup.execute("both", "authorize", "switch")
            followup.execute("both", "revoke", "continue")
            followup.execute("both", "limit", "continue")
            self.assertEqual(router.call_count, 2)


class FollowupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "pilot"
        self.wave = self.root / "followup"
        self.rows = {row["arm"]: row for row in study.prepare(self.root, 1)["pairs"]}

    def baseline(self, arm, owner, peer):
        for role, choice in (("owner", owner), ("peer", peer)):
            if choice is None:
                continue
            ticket = self.rows[arm][role]
            answer = {
                "ticket": ticket,
                "cohort": "rehearsal",
                "protocol": study.PROTOCOL,
                "consent": True,
                "choice": choice,
            }
            (self.root / "inbox" / (ticket + ".json")).write_text(json.dumps(answer))

    def page(self, arm, role):
        original = self.rows[arm][role]
        lines = (self.wave / "links.csv").read_text("utf-8").splitlines()[1:]
        ticket = dict(line.split(",") for line in lines)[original]
        return (self.wave / "packets" / (ticket + ".html")).read_text("utf-8")

    def answer(self, arm, role, choice):
        match = re.search(r"const answer = (\{.*\})", self.page(arm, role))
        self.assertIsNotNone(match)
        return dict(json.loads(match[1]), choice=choice, elapsed="practice", consent=True)

    def write(self, answer):
        path = self.wave / "inbox" / (answer["ticket"] + ".json")
        path.write_text(json.dumps(answer))
        return path

    def test_incomplete_pair_cannot_be_exposed(self):
        self.baseline("both", "authorize", None)
        result = followup.prepare(self.root)
        self.assertEqual(result["invitations"], 0)
        self.assertEqual(list((self.wave / "packets").iterdir()), [])
        group = followup.analyze(self.root)["groups"]["both"]
        self.assertEqual(group["second_booking"]["executed_pairs"], 0)
        self.assertEqual(group["owner"]["first"]["authorize"], 1)
        self.assertEqual(group["peer"]["first"]["switch"], 0)
        change = group["owner"]["change"]["authorize"]
        self.assertIsNone(change["matched_delta_pp"])
        self.assertEqual(change["invited_bounds_pp"], [None, None])
        self.assertEqual(change["assigned_bounds_pp"], [-100, 0])
        self.assertEqual(
            group["peer"]["change"]["continue"]["assigned_bounds_pp"], [-100, 100]
        )

    def test_no_private_or_future_choices_in_pages(self):
        self.baseline("both", "revoke", "switch")
        followup.prepare(self.root)
        page = self.page("both", "owner")
        for item in (
            self.rows["both"]["owner"],
            self.rows["both"]["peer"],
            " checked",
            "Ren",
            "switch",
            "https:",
            'name="arm"',
        ):
            self.assertNotIn(item, page)
        self.assertIn("stayed queued", page)
        self.write(self.answer("both", "peer", "continue"))
        self.assertEqual(page, self.page("both", "owner"))
        report = followup.analyze(self.root)
        self.assertNotIn(self.rows["both"]["owner"], json.dumps(report))
        group = report["groups"]["both"]
        self.assertEqual(group["second_booking"]["owner_handles"], 1)
        self.assertEqual(group["second_booking"]["peer_replacement"], 1)
        self.assertEqual(group["second_booking"]["reminder"]["unexposed"], 1)
        self.assertEqual(group["matched_pairs"], 0)
        self.assertEqual(group["peer"]["first_to_later"]["switch"]["continue"], 1)
        self.assertEqual(group["owner"]["lost"], 1)

    def test_changes_and_bounds_use_separate_denominators(self):
        self.baseline("both", "authorize", "continue")
        self.baseline("kept", "limit", "continue")
        self.baseline("correction", None, "switch")
        followup.prepare(self.root)
        self.write(self.answer("both", "owner", "revoke"))
        self.write(self.answer("both", "peer", "switch"))
        self.write(self.answer("kept", "peer", "continue"))
        report = followup.analyze(self.root)
        self.assertEqual(report, followup.analyze(self.root))
        self.assertEqual(report["plan_sha256"], study.analyze(self.root)["plan_sha256"])
        self.assertEqual(report["responses"], 3)
        group = report["groups"]["all"]
        self.assertEqual(group["matched_pairs"], 1)
        self.assertEqual(group["owner"]["first_to_later"]["authorize"]["revoke"], 1)
        self.assertEqual(group["peer"]["intervals"], {"practice": 2})
        self.assertEqual(
            group["owner"]["change"]["authorize"],
            {
                "matched_delta_pp": -100,
                "invited_bounds_pp": [-50, 0],
                "assigned_bounds_pp": [-80, 60],
            },
        )
        self.assertEqual(
            group["peer"]["change"]["continue"],
            {
                "matched_delta_pp": -50,
                "invited_bounds_pp": [-50, -50],
                "assigned_bounds_pp": [-60, 40],
            },
        )
        self.assertEqual(group["second_booking"]["reminder"]["after_return"], 1)
        self.assertEqual(group["second_booking"]["draft"], 1)

    def test_first_wave_withdrawal_blocks_stale_replay(self):
        self.baseline("both", "authorize", "continue")
        followup.prepare(self.root)
        self.write(self.answer("both", "owner", "limit"))
        (self.root / "inbox" / (self.rows["both"]["peer"] + ".json")).unlink()
        with self.assertRaisesRegex(ValueError, "Retire"):
            followup.analyze(self.root)
        with self.assertRaises(FileExistsError):
            followup.prepare(self.root)

    def test_later_withdrawal_reverts_to_missing(self):
        self.baseline("both", "authorize", "continue")
        followup.prepare(self.root)
        before = followup.analyze(self.root)
        path = self.write(self.answer("both", "owner", "limit"))
        self.assertEqual(followup.analyze(self.root)["responses"], 1)
        path.unlink()
        self.assertEqual(followup.analyze(self.root), before)

    def test_rejects_extra_fields_wrong_linkage_and_mixed_cohorts(self):
        self.baseline("both", "authorize", "continue")
        self.baseline("kept", "authorize", "continue")
        followup.prepare(self.root)
        valid = self.answer("both", "owner", "limit")
        other = self.answer("kept", "owner", "limit")
        for fields in (
            {"cohort": "human"},
            {"elapsed": "same_day"},
            {"consent": False},
            {"consent": 1},
            {"choice": "switch"},
            {"email": "sample"},
            {"previous": "authorize"},
            {"protocol": study.PROTOCOL},
            {"binding": other["binding"]},
        ):
            with self.subTest(fields=fields):
                path = self.write({**valid, **fields})
                with self.assertRaises(ValueError):
                    followup.analyze(self.root)
        path.write_text('{"choice":"limit","choice":"revoke"}')
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            followup.analyze(self.root)
        path = self.write(valid)
        path.rename(path.with_name(other["ticket"] + ".json"))
        with self.assertRaisesRegex(ValueError, "linkage"):
            followup.analyze(self.root)

    def test_invalid_source_and_changed_packet(self):
        self.baseline("both", "authorize", "continue")
        path = self.root / "inbox" / (self.rows["both"]["peer"] + ".json")
        source = json.loads(path.read_text())
        path.write_text(json.dumps({**source, "consent": False}))
        with self.assertRaisesRegex(ValueError, "Missing consent"):
            followup.prepare(self.root)
        self.assertFalse(self.wave.exists())
        path.write_text(json.dumps(source))
        followup.prepare(self.root)
        next((self.wave / "packets").iterdir()).write_text("altered")
        with self.assertRaisesRegex(ValueError, "Changed follow-up page"):
            followup.analyze(self.root)

    def test_cli_does_not_generate_returns(self):
        self.baseline("both", "authorize", "continue")
        cmd = [sys.executable, "-B", "-m", "pactloop.followup"]
        result = subprocess.check_output([*cmd, "prepare", str(self.root)])
        self.assertEqual(json.loads(result)["invitations"], 2)
        report = subprocess.check_output([*cmd, "analyze", str(self.root)])
        self.assertEqual(json.loads(report)["responses"], 0)
