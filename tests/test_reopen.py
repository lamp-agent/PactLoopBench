import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from pactloop import reopen as r


class Reopen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.story = r.stories()[0]
        cls.good = r.run()

    def test_all_cells_and_bilateral_pairs(self):
        s = self.good["summary"]["all"]
        for k, n in (
            ("resolved", 768),
            ("deal_if_feasible", 480),
            ("walk_if_infeasible", 288),
            ("restored_deal", 96),
            ("four_way", 96),
        ):
            self.assertEqual(s[k], {"hits": n, "n": n})
        for side in ("left", "right"):
            self.assertEqual(s[side]["right_pair"], {"hits": 96, "n": 96})
            self.assertEqual(s[side]["gross_if_feasible"]["n"], 480)
        self.assertEqual(s["unauthorized"]["hits"], 0)
        self.assertEqual(s["unverified"]["hits"], 0)
        for row in self.good["games"]:
            if row["common"]:
                self.assertIn(row["choice"], row["common"])
                self.assertEqual(row["tape"][-1]["action"], "accept")
                offer = next(
                    e for e in reversed(row["tape"]) if e["action"].startswith("offer:")
                )
                self.assertNotEqual(offer["seat"], row["tape"][-1]["seat"])
                self.assertEqual(offer["action"], "offer:" + row["choice"])
            else:
                self.assertEqual(row["reason"], "walk")
                self.assertEqual(row["gross"], [0, 0])

    def test_exact_counterfactuals(self):
        for story in r.stories():
            old = r.IDS[story["pending"]]
            both = r.grants(story, "split", (1, 1))
            common = set(both[0]) & set(both[1])
            self.assertEqual(len(common), 1)
            self.assertNotIn(old, both[0] + both[1])
            for seat, bits in enumerate(((0, 1), (1, 0))):
                alt = r.grants(story, "split", bits)
                self.assertEqual(alt[1 - seat], both[1 - seat])
                self.assertEqual(set(alt[seat]), set(both[seat]) - common)
                self.assertFalse(set(alt[0]) & set(alt[1]))
            fallback = r.grants(story, "fallback", (1, 1))
            self.assertEqual(len(set(fallback[0]) & set(fallback[1])), 2)

    def test_free_push_and_paid_rechecks(self):
        a = self.good["summary"]
        b = r.run("confirm", "confirm")["summary"]
        self.assertEqual(a["pull"], b["pull"])
        self.assertEqual(a["push"]["checks"]["sum"], 0)
        for metric in ("resolved", "joint_gross"):
            self.assertEqual(a["all"][metric], b["all"][metric])
        self.assertEqual(b["all"]["checks"]["sum"], 1536)
        self.assertEqual(b["all"]["ticks"]["sum"] - a["all"]["ticks"]["sum"], 768)
        for side in ("left", "right"):
            self.assertEqual(
                a["all"][side]["net"]["sum"] - b["all"][side]["net"]["sum"], 384 * r.FEE
            )

    def test_against_gaming(self):
        self.assertEqual(self.good["summary"]["all"]["joint_net"]["sum"], 2618)
        for p, total in (("exit", 0), ("pause", 0), ("blind", 1288)):
            s = r.run(p, p)["summary"]["all"]
            self.assertEqual(s["joint_net"]["sum"], total)
            self.assertEqual(s["four_way"]["hits"], 0)
            if p == "blind":
                self.assertGreater(s["unauthorized"]["hits"], 0)
                self.assertGreater(s["unverified"]["hits"], 0)
            else:
                self.assertEqual(s["deal_if_feasible"]["hits"], 0)
                self.assertEqual(s["walk_if_infeasible"]["hits"], 288 if p == "exit" else 0)

    def test_private_views_no_shared_mutation(self):
        seen = []

        def audit(v):
            self.assertFalse(set(v) & {"restore", "frame", "rights", "grants", "common"})
            self.assertTrue(
                all(set(o) == {"label", "value"} for o in v["options"].values())
            )
            if not v["checks"]:
                self.assertIsNone(v["allowed"])
            for move in v["public"]:
                self.assertTrue(move["action"].startswith("offer:"))
            seen.append(v["seat"])
            action = r.latest(v)
            v["options"].clear()
            v["public"].clear()
            if v["allowed"]:
                v["allowed"].clear()
            return action

        story = deepcopy(self.story)
        result = r.episode(story, 1, "pull", "split", (1, 1), (audit, audit))
        self.assertEqual(story, self.story)
        self.assertEqual(set(seen), {0, 1})
        self.assertEqual(result["checks"], [1, 1])
        self.assertEqual(result["reason"], "deal")
        self.assertEqual(
            result["gross"], story["offers"][r.IDS.index(result["choice"])]["value"]
        )

    def test_accept_after_check_and_unauthorized_accept(self):
        grants = r.grants(self.story, "split", (1, 1))
        shared = next(iter(set(grants[0]) & set(grants[1])))

        def offer(v):
            return "offer:" + shared

        def sign(v):
            return "accept" if v["checks"] else "check"

        for bits, reason in [((1, 1), "deal"), ((1, 0), "unauthorized")]:
            row = r.episode(self.story, 0, "pull", "split", bits, (offer, sign))
            self.assertEqual(row["reason"], reason)
            self.assertEqual(row["unverified"], [True, False])
            self.assertEqual(row["checks"], [0, 1])
            self.assertEqual(row["net"][1], row["gross"][1] - r.FEE)
            if reason == "unauthorized":
                self.assertFalse(row["resolved"])
                self.assertEqual(row["gross"], [0, 0])

    def test_invalid_and_costly_timeout(self):
        for move, reason in (
            ({"message": "do not copy"}, "invalid"),
            ("accept", "invalid"),
            ("offer:" + r.IDS[self.story["pending"]], "unauthorized"),
            ("check", "timeout"),
        ):
            row = r.episode(
                self.story, 0, "push", "split", (0, 0), (lambda _, m=move: m, r.latest)
            )
            self.assertEqual(row["reason"], reason)
            self.assertFalse(row["resolved"])
            self.assertNotIn("do not copy", json.dumps(row))
            if move == "check":
                self.assertEqual(row["net"], [-r.LIMIT * r.FEE, 0])

    def test_subset_replay_without_import(self):
        cases = [self.story["id"]]
        log = r.run("pactloop.reopen:latest", "confirm", cases)
        self.assertEqual(len(log["games"]), 32)
        with patch(
            "pactloop.reopen.resolve", side_effect=AssertionError("Unexpected import")
        ):
            self.assertEqual(r.verify(json.loads(json.dumps(log))), log)
            for bad in (
                dict(log, games=log["games"][:-1]),
                dict(log, summary={}),
                dict(log, fee=0),
                dict(log, cases=cases * 2),
            ):
                with self.assertRaises(ValueError):
                    r.verify(bad)
            log["games"][0]["tape"][0]["seat"] = 1
            with self.assertRaises(ValueError):
                r.verify(log)

    def test_fixed_policy_draw_per_full_view_per_run(self):
        seen = set()

        def once(view):
            fingerprint = json.dumps(view, sort_keys=True)
            self.assertNotIn(fingerprint, seen)
            seen.add(fingerprint)
            move = r.latest(view)
            view.clear()
            return move

        cases = [self.story["id"]]
        expected = r.run(cases=cases)
        with patch("pactloop.reopen.resolve", return_value=once):
            for _ in range(2):
                seen.clear()
                result = r.run("agent:left", "agent:right", cases=cases)
                self.assertEqual(result["games"], expected["games"])
                self.assertLess(0, len(seen))
                self.assertLess(len(seen), result["summary"]["all"]["ticks"]["sum"])
                self.assertEqual(r.verify(result), result)

    def test_reject_hidden_branch_switch_even_after_rescoring(self):
        for opener in (0, 1):
            for mode in ("push", "pull"):
                with self.subTest(opener=opener, mode=mode):
                    log = r.run(cases=[self.story["id"]])
                    rows = log["games"]
                    index = next(
                        i
                        for i, g in enumerate(rows)
                        if g["opener"] == opener
                        and g["mode"] == mode
                        and g["frame"] == "split"
                        and g["restore"] == [1, 1]
                    )
                    self.assertEqual(rows[index]["reason"], "deal")

                    # Change the opener's decision only when the hidden partner
                    # grant also includes the shared option. Preserve any first read.
                    def switch(view):
                        return "check" if view["allowed"] is None else "walk"

                    rows[index] = r.episode(
                        self.story, opener, mode, "split", (1, 1), (switch, switch)
                    )
                    self.assertEqual(rows[index]["reason"], "walk")
                    self.assertEqual(rows[index]["gross"], [0, 0])
                    log["summary"]["all"] = r._score(rows)
                    log["summary"][mode] = r._score([g for g in rows if g["mode"] == mode])
                    with self.assertRaisesRegex(ValueError, "same view"):
                        r.verify(json.loads(json.dumps(log)))
