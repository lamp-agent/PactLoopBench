import json
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pactloop import transfer as t
from pactloop.engine import payoffs
from pactloop.policies import bargain


class Transfer(unittest.TestCase):
    def test_balance_disjointness_and_revised_floor(self):
        ids = set()
        texts = set()
        best = Counter()
        transitions = set()
        for split in ("dev", "transfer"):
            stories, _ = t.dataset(split, "en")
            self.assertEqual(sum(not payoffs(c, "revised") for c in stories), 2)
            for story in stories:
                self.assertNotIn(story["id"], ids)
                ids.add(story["id"])
                pair = []
                for phase in ("initial", "revised"):
                    utilities = payoffs(story, phase)
                    scores = {o: min(v) for o, v in utilities.items()}
                    opt = [o for o in scores if scores[o] == max(scores.values())]
                    self.assertLessEqual(len(opt), 1)
                    winner = opt[0] if opt else "none"
                    pair.append(winner)
                    best[phase, winner] += 1
                transitions.add(tuple(pair))
            for language in ("en", "zh"):
                self.assertEqual(stories, t.dataset(split, language)[0])
                for f in t.dataset(split, language)[1]:
                    self.assertFalse(texts.intersection(f.values()))
                    texts.update(f.values())
        self.assertEqual(len(texts), 192)
        self.assertEqual(len(transitions), 20)
        for option in "abcd":
            self.assertEqual(best["initial", option], 6)
            self.assertEqual(best["revised", option], 5)
        self.assertEqual(best["revised", "none"], 4)

    def test_controls_and_failure_modes(self):
        for lang in ("en", "zh"):
            s = t.run("lookup", "lookup", language=lang)["summary"]
            self.assertEqual(s["complete"], dict(hits=192, n=192))
            self.assertEqual(s["reply"]["intrusions"], dict(hits=0, n=96))
            self.assertEqual(s["pairs"]["tone"]["both_exact"], dict(hits=96, n=96))
        s = t.run("keywords", "keywords")["summary"]
        self.assertEqual(s["complete"], dict(hits=28, n=192))
        self.assertEqual(s["pairs"]["timing"]["both_axis_correct"]["hits"], 0)
        s = t.run("fixed", "lookup")["summary"]["reply_by_seat"]
        self.assertEqual(s["left"]["complete_as_responder"], dict(hits=12, n=96))
        self.assertEqual(s["right"]["complete_as_responder"], dict(hits=96, n=96))

    def test_only_presentation_changes(self):
        def player(v, task, choices):
            self.assertFalse(
                set(v) & {"target", "matches", "owners", "seed", "branch", "case"}
            )
            if v["phase"] == "reply":
                key = tuple(choices.items())
                groups.setdefault((v["context"], v["seat"]), []).append(key)
                desired = next(
                    o
                    for o in choices.values()
                    if o["timing"] == "now"
                    and o["tone"] == "calm"
                    and o["style"] == "acknowledge"
                )
            else:
                desired = bargain(v)
            return next(k for k, action in choices.items() if action == desired)

        groups = {}
        with patch("pactloop.transfer.resolve", return_value=player):
            a = t.run("menu:this:fn", "menu:this:fn", seed=7)
            self.assertEqual(len(groups), 24)
            self.assertTrue(
                all(len(g) == 8 and all(row == g[0] for row in g) for g in groups.values())
            )
            groups.clear()
            b = t.run("menu:this:fn", "menu:this:fn", seed=31)
        self.assertNotEqual(a["actions"], b["actions"])
        self.assertEqual(a["summary"], b["summary"])
        self.assertEqual(a["summary"], t.run("fixed", "fixed", seed=31)["summary"])

    def test_replay_never_loads_policy(self):
        a = t.run("menu-third", "menu-c", seed=19)
        with patch("pactloop.transfer._policy", side_effect=AssertionError):
            self.assertEqual(t.verify(a), a)
            games = t.reconstruct(a)
            self.assertEqual(len(games), 24)
            self.assertEqual(t.digest(games), a["trajectory_sha256"])
            self.assertEqual(t.score(games), a["summary"])
            with self.assertRaises(ValueError):
                t.reconstruct({**a, "trajectory_sha256": "00"})
            for change in (
                {"seed": 0},
                {"actions": None},
                {"actions": a["actions"][:-1]},
                {"actions": a["actions"] + ["C"]},
                {"summary": {}},
                {"blocks": []},
                {"language": "zh"},
            ):
                with self.assertRaises(ValueError):
                    t.verify({**a, **change})

    def test_external_pack_without_changing_sources(self):
        cases, words = t.dataset("dev", "en")
        with TemporaryDirectory() as folder:
            path = Path(folder)

            def save(name, data):
                (path / name).write_text(json.dumps(data), encoding="utf-8")

            save("cases.json", cases[:2])
            save("en.json", words[:1])
            r = t.run("fixed", "lookup", "external", pack=path)
            self.assertEqual(t.verify(r, pack=path), r)
            self.assertEqual(r["summary"]["complete"], {"hits": 18, "n": 32})
            with self.assertRaises(ValueError):
                t.verify(r)
            save("en.json", words[1:2])
            with self.assertRaises(ValueError):
                t.verify(r, pack=path)
            repeated = deepcopy(words[0])
            save("en.json", [repeated, repeated])
            with self.assertRaises(ValueError):
                t.dataset("external", "en", path)

    def test_private_metadata_cannot_enter_options(self):
        cases, _ = t.dataset("dev", "en")
        cases[0]["options"][0]["peer_score"] = 5
        with self.assertRaisesRegex(ValueError, "only contain"):
            t.validate_cases(cases)

    def test_report_incompatible_pilot_policies(self):
        for policy in ("listener", "stereotype", "abstain"):
            with self.assertRaisesRegex(ValueError, "pilot control"):
                t.run(policy, "fixed")

    def test_request_lengths_are_counterbalanced(self):
        from pactloop.reproduce import length_checks

        for lang in ("en", "zh"):
            for split in ("dev", "transfer"):
                lengths = length_checks(t.dataset(split, lang)[1])
                for axis in ("timing", "style"):
                    self.assertEqual(lengths[axis]["first_longer"], 12)
                    self.assertEqual(lengths[axis]["second_longer"], 12)

    def test_bad_outputs_count_as_invalid(self):
        with patch("pactloop.transfer.resolve", return_value=lambda *args: None):
            a = t.run("menu:bad:fn", "bad:fn")
        s = t.verify(a)["summary"]
        self.assertEqual(s["reply"]["invalid"], dict(hits=192, n=192))
        self.assertEqual(s["complete"]["hits"], 0)
        self.assertEqual(s["pairs"]["timing"]["both_axis_correct"]["hits"], 0)
