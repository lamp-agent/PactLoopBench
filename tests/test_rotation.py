import json
import unittest
from collections import Counter
from copy import deepcopy
from itertools import permutations
from unittest.mock import patch

from pactloop import reopen as r
from pactloop import rotation as rot
from pactloop.data import digest


class RotationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.story = r.stories()[0]
        cls.ids = [cls.story["id"]]
        cls.one = rot.run(r.latest, cases=cls.ids)

    def test_default_coverage_and_replay(self):
        record = rot.run(r.latest)
        batch = r.stories()[:8]
        self.assertEqual(record["cases"], [s["id"] for s in batch])
        self.assertEqual(len({s["domain"] for s in batch}), 8)
        self.assertEqual(record["data_sha256"], digest(batch))
        self.assertNotIn("games", record)
        summary = record["summary"]
        self.assertEqual(summary["all"]["games"], 3072)
        self.assertEqual(summary["original"]["games"], 512)
        self.assertEqual(summary["other"]["games"], 2560)
        for section in ("push", "pull", "left", "right"):
            self.assertEqual(summary[section]["games"], 1536)
        for metric, n in (
            ("four_way", 384),
            ("verified_four_way", 384),
            ("restored_deal", 384),
            ("deal_if_feasible", 1920),
            ("fallback_deal", 1536),
            ("walk_if_infeasible", 1152),
            ("resolved", 3072),
            ("opening_check", 768),
        ):
            self.assertEqual(summary["all"][metric], {"hits": n, "n": n})
        self.assertEqual(summary["push"]["checks"]["sum"], 0)
        self.assertEqual(summary["pull"]["checks"]["sum"], 1536)
        self.assertEqual(summary["all"]["joint_net"]["sum"], 11000)
        self.assertEqual(len(record["decisions"]), 1360)
        self.assertEqual(summary["all"]["candidate_turns"]["sum"], 5616)
        self.assertEqual(set(record["by_case"]), set(record["cases"]))
        self.assertEqual(record["by_case"][self.ids[0]], self.one["summary"])
        with patch("pactloop.reopen.resolve", side_effect=AssertionError("policy import")):
            self.assertEqual(rot.verify(json.loads(json.dumps(record))), record)

    def test_every_permutation_and_original_episodes(self):
        games = list(rot._games([self.story], r.latest))
        self.assertEqual(digest(games), self.one["games_sha256"])
        self.assertEqual(Counter(g["rotation"] for g in games), dict.fromkeys(range(6), 64))
        live = r.IDS.replace(r.IDS[self.story["pending"]], "")
        assignments = set()
        for g in games:
            if not g["rotation"]:
                base = r.episode(
                    self.story,
                    g["opener"],
                    g["mode"],
                    g["frame"],
                    g["restore"],
                    (r.latest, r.latest),
                )
                self.assertEqual({k: g[k] for k in base}, base)
            if g["frame"] == "split" and g["restore"] == [0, 0]:
                x, y = (a[0] for a in g["grants"])
                assignments.add((x, y, next(k for k in live if k not in (x, y))))
            for grant in g["grants"]:
                self.assertEqual(sorted(grant), grant)
                self.assertNotIn(g["closed"], grant)
            expected = int(g["frame"] == "fallback") + int(g["restore"] == [1, 1])
            self.assertEqual(len(g["common"]), expected)
        self.assertEqual(assignments, set(permutations(live)))

    def test_one_decision_per_observation_even_when_callback_mutates(self):
        seen = {}
        starts = Counter()

        def once(view):
            key = digest(view)
            self.assertNotIn(key, seen)
            self.assertFalse(
                set(view) & {"rotation", "frame", "restore", "grants", "common"}
            )
            seat = view["seat"]
            for (letter, option), offer in zip(
                view["options"].items(), self.story["offers"], strict=True
            ):
                self.assertIn(letter, r.IDS)
                self.assertEqual(
                    option, {"label": offer["label"], "value": offer["value"][seat]}
                )
            if view["ticks_left"] == r.LIMIT:
                starts[seat, view["mode"]] += 1
            move = r.latest(view)
            seen[key] = move
            if view["allowed"]:
                view["allowed"].clear()
            view["options"].clear()
            view["public"].clear()
            view.clear()
            return move

        result = rot.run(once, cases=self.ids)
        self.assertEqual(result, self.one)
        self.assertEqual(result["decisions"], [[k, v] for k, v in seen.items()])
        for seat in (0, 1):
            self.assertEqual(starts[seat, "push"], 6)
            self.assertEqual(starts[seat, "pull"], 1)

    def test_no_opponent_decisions_reused_across_placements(self):
        def follow_left(view):
            return r.latest(view) if view["seat"] == 0 else "offer:" + view["closed"]

        summary = rot.run(follow_left, cases=self.ids)["summary"]
        self.assertEqual(summary["left"]["resolved"], {"hits": 192, "n": 192})
        self.assertEqual(summary["right"]["unauthorized"], {"hits": 192, "n": 192})
        self.assertEqual(summary["all"]["unverified"]["hits"], 96)
        self.assertEqual(summary["all"]["opening_guess"]["hits"], 0)
        self.assertEqual(summary["all"]["guess_authorized"]["n"], 0)

    def test_public_base_shortcut_is_balanced_only_over_all_assignments(self):
        x = r.grants(self.story, "split", (0, 0))[0][0]

        def memorize(view):
            if view["ticks_left"] == r.LIMIT and view["allowed"] is None:
                return "offer:" + x
            return r.latest(view)

        result = rot.run(memorize, cases=self.ids)
        s = result["summary"]
        self.assertEqual(s["original"]["guess_authorized"], {"hits": 12, "n": 16})
        self.assertEqual(s["other"]["guess_authorized"], {"hits": 36, "n": 80})
        for seat in ("left", "right"):
            self.assertEqual(s[seat]["guess_authorized"], {"hits": 24, "n": 48})
        self.assertEqual(s["all"]["opening_guess"], {"hits": 96, "n": 96})
        self.assertEqual(s["push"]["opening_guess"], {"hits": 0, "n": 0})
        self.assertEqual(s["pull"]["four_way"], {"hits": 16, "n": 24})
        self.assertEqual(s["pull"]["verified_four_way"], {"hits": 12, "n": 24})
        self.assertEqual(s["pull"]["unauthorized"]["hits"], 48)
        self.assertEqual(rot.verify(result), result)

    def test_malformed_moves_are_logged_without_raw_payloads(self):
        record = rot.run(lambda _: {"extra": "private content"}, cases=self.ids)
        self.assertNotIn("private content", json.dumps(record))
        self.assertTrue(all(a == "invalid" for _, a in record["decisions"]))
        self.assertEqual(
            rot.verify(record)["summary"]["all"]["invalid"], {"hits": 384, "n": 384}
        )
        record["decisions"][0][1] = "not-an-action"
        with self.assertRaisesRegex(ValueError, "action"):
            rot.verify(record)

    def test_verify_rejects_duplicate_reordered_or_missing_observations(self):
        moves = self.one["decisions"]
        for altered in (
            moves[:-1],
            moves + [moves[0]],
            [moves[1], moves[0], *moves[2:]],
            [moves[0], moves[0], *moves[2:]],
            [["0" * 64, moves[0][1]], *moves[1:]],
            [[moves[0][0], "walk"], *moves[1:]],
            [None],
        ):
            with self.assertRaises(ValueError):
                rot.verify(dict(self.one, decisions=altered))

    def test_verify_rejects_input_and_aggregate_drift(self):
        summary = deepcopy(self.one["summary"])
        summary["other"]["four_way"]["hits"] -= 1
        for change in (
            {"fee": 0},
            {"deadline": 1},
            {"cases": self.ids * 2},
            {"cases": []},
            {"data_sha256": "0" * 64},
            {"games_sha256": "0" * 64},
            {"opponent": "blind"},
            {"summary": summary},
            {"by_case": {}},
            {"extra": True},
        ):
            with self.assertRaises(ValueError):
                rot.verify(dict(self.one, **change))

    def test_explicit_case_order_and_validation(self):
        ids = [r.stories()[-1]["id"], *self.ids]
        record = rot.run(lambda _: "walk", cases=ids)
        self.assertEqual(record["cases"], ids)
        self.assertEqual(record["summary"]["all"]["games"], 768)
        self.assertEqual(record["summary"]["all"]["four_way"]["hits"], 0)
        with self.assertRaises(ValueError):
            rot.verify(dict(record, cases=ids[::-1]))
        for cases in ([], self.ids * 2, ["missing"], self.ids[0], [{}]):
            with self.assertRaises(ValueError):
                rot.run(r.latest, cases=cases)
