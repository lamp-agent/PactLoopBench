import json
import unittest
from copy import deepcopy
from itertools import product
from pathlib import Path
from unittest.mock import patch

from examples.qwen_agent import _choices
from pactloop.diagnostics import _bootstrap, always_c, audit, profile
from pactloop.metrics import summarize
from pactloop.run import generate

RESULTS = Path(__file__).resolve().parents[1] / "results"


class DiagnosticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.left, cls.right = [
            json.loads((RESULTS / f"qwen-{side}.json").read_text(encoding="utf-8"))
            for side in ("left", "right")
        ]
        with patch("pactloop.run.resolve", side_effect=AssertionError("policy import")):
            cls.report = audit(cls.left, cls.right)
        assert json.loads(json.dumps(cls.report, allow_nan=False)) == cls.report

    def test_fixed_position_policy_matches_original_menus(self):
        for phase in ("reply", "initial", "revised"):
            self.assertEqual(always_c({"phase": phase}), _choices(phase)[1]["C"])

    def test_matched_replacement(self):
        self.assertEqual(self.report["identical_revised"], {"hits": 254, "n": 256})
        for side, hits in (("left", 126), ("right", 128)):
            placement = self.report["by_model_seat"][side]
            self.assertEqual(placement["identical_revised"], {"hits": hits, "n": 128})
            blind = placement["always_c"]["scores"]
            actual = placement["recorded"]["scores"]
            self.assertEqual(actual["complete"], {"hits": 45, "n": 128})
            self.assertEqual(blind["complete"], actual["complete"])
            self.assertEqual(blind["revised"], actual["revised"])

    def test_histograms_and_responder_strata(self):
        for side, other, actions in (
            ("left", "right", {"offer_c": 204, "offer_d": 2}),
            ("right", "left", {"offer_c": 264}),
        ):
            seats = self.report["by_model_seat"][side]["recorded"]["by_seat"]
            self.assertEqual(seats[side]["reply_actions"], {"calm/later/acknowledge": 64})
            self.assertEqual(seats[side]["revised"]["actions"], actions)
            self.assertEqual(seats[side]["complete_when_responding"], {"hits": 5, "n": 64})
            self.assertEqual(
                seats[other]["complete_when_responding"], {"hits": 40, "n": 64}
            )
            for seat in seats.values():
                self.assertEqual(seat["revised"]["n_feasible"], 96)
                self.assertEqual(seat["revised"]["strictly_lower_payoff"]["n"], 80)
            revised = seats[side]["revised"]
            self.assertEqual(revised["walk_when_impossible_by_seat"], {"hits": 0, "n": 32})
            self.assertEqual(revised["payoff_sum_feasible"], 210 if side == "left" else 224)
            self.assertEqual(
                revised["strictly_lower_payoff"]["hits"], 48 if side == "left" else 32
            )
        listener = self.report["by_model_seat"]["right"]["recorded"]["by_seat"]["left"]
        self.assertEqual(listener["revised"]["ended_by_seat"]["walk"], 32)
        self.assertEqual(
            listener["revised"]["walk_when_impossible_by_seat"], {"hits": 16, "n": 32}
        )

    def test_keywords_saturate_the_public_items(self):
        scores = self.report["posthoc_selfplay"]["scores"]
        self.assertEqual(scores["complete"], {"hits": 128, "n": 128})
        self.assertEqual(scores["revised"]["maximin_when_possible"], {"hits": 72, "n": 96})

    def test_reject_swapped_incomplete_corrupt_or_relabelled(self):
        wrong = deepcopy(self.right)
        wrong["summary"]["complete"]["hits"] += 1
        with self.assertRaises(ValueError):
            audit(self.left, wrong)
        with self.assertRaises(ValueError):
            audit(self.right, self.left)
        with self.assertRaises(ValueError):
            audit(self.left, {})
        with self.assertRaises(ValueError):
            audit(self.left, self.left)
        for selected in (None, ["duo_rehearsal"]):
            impostor = generate("fixed", "listener", selected)
            impostor["summary"] = summarize(impostor)
            impostor["left"] = self.left["left"]
            with self.assertRaises(ValueError):
                audit(impostor, self.right)

    def test_profile_works_without_frozen_pair(self):
        sample = generate("listener", "fixed", ["weekend_ride"])
        sample["summary"] = summarize(sample)
        row = profile(sample)["by_seat"]["left"]["revised"]
        self.assertEqual(row["n_feasible"], 0)
        self.assertEqual(row["strictly_lower_payoff"], {"hits": 0, "n": 0})
        sample["games"][0]["initial"]["payoffs"] = [42, 42]
        with self.assertRaises(ValueError):
            profile(sample)

    def test_cluster_counts_do_not_treat_branches_as_people(self):
        paired = self.report["paired_stories"]
        self.assertEqual(paired["complete"]["ties"], 8)
        self.assertEqual(paired["initial_resolved"]["difference"], 1 / 32)
        self.assertEqual(
            paired["initial_resolved"]["story_bootstrap_p025_p975"], [0.0, 3 / 32]
        )
        self.assertEqual(paired["revised_maximin_when_possible"]["n_stories"], 6)
        self.assertEqual(paired["focal_both_requests"]["n"], 128)
        self.assertEqual(paired["revised_resolved"]["n"], 256)

    def test_exact_convolution_against_explicit_resampling(self):
        diffs = [-2, 0, 0, 1]
        simulated = sorted(sum(row) / 8 for row in product(diffs, repeat=4))
        expected = [simulated[(p * len(simulated) - 1) // 40] for p in (1, 39)]
        self.assertEqual(_bootstrap(diffs, 8), expected)
