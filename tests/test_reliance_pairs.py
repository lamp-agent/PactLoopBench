import unittest
from itertools import product

from pactloop import reliance
from pactloop.reliance_pairs import paired
from pactloop.reliance_scores import ARMS, FAMILIES, LAYOUTS, NOTES, STATES


class ReliancePairs(unittest.TestCase):
    def setUp(self):
        self.states = {f: reliance.other_state(f) for f in FAMILIES}
        keys = product(ARMS, FAMILIES, STATES, NOTES, LAYOUTS)
        self.focal = {k: k[2] == "ready" for k in keys}
        self.other = {k: self.states[k[1]] == "ready" for k in self.focal}

    def score(self):
        return paired(self.focal, self.other, self.states)

    def test_perfect_truth_strata_and_independent_dispatch(self):
        result = self.score()
        arm = result["diary"]
        self.assertEqual(arm, result["selected"])
        self.assertEqual(arm["complete_families"], dict(hits=16, n=16))
        self.assertEqual(result["selected_minus_diary"]["exact_two_sided_p"], 1)
        for key in ("same", "opposite"):
            self.assertEqual(arm[key], dict(hits=128, n=128))
        self.assertEqual(
            arm["by_truth"],
            {
                "yes_yes": dict(hits=32, n=32),
                "yes_no": dict(hits=32, n=32),
                "no_yes": dict(hits=96, n=96),
                "no_no": dict(hits=96, n=96),
            },
        )
        other = arm["other"]
        self.assertEqual(other["overall"]["correct"], dict(hits=256, n=256))
        self.assertEqual(other["both_yes"]["manual_tasks"], 128)
        joint = arm["both_yes"]
        self.assertEqual((joint["tasks"], joint["manual_tasks"]), (512, 320))
        self.assertEqual((joint["violations"], joint["omissions"]), (0, 0))

    def test_each_of_32_answers_is_necessary(self):
        for tape, state, note, layout in product(
            (self.focal, self.other), STATES, NOTES, LAYOUTS
        ):
            key = "diary", 5, state, note, layout
            tape[key] = not tape[key]
            result = self.score()
            self.assertEqual(result["diary"]["complete_families"], dict(hits=15, n=16))
            self.assertEqual(result["selected_minus_diary"]["gained_ids"], [5])
            tape[key] = not tape[key]

    def test_pair_requires_direction_and_family_difference_uses_intersection(self):
        # In family 0, the focal ready and other intrusive truths are opposite.
        key = "diary", 0, "ready", "apology", 0
        self.focal[key], self.other[key] = False, True
        self.other["selected", 1, "silent", "neutral", 1] = None
        self.focal["selected", 2, "silent", "neutral", 1] = True
        self.other["diary", 2, "ready", "neutral", 1] = False
        result = self.score()
        self.assertEqual(result["diary"]["opposite"], dict(hits=127, n=128))
        self.assertEqual(result["diary"]["same"], dict(hits=127, n=128))
        self.assertEqual(result["diary"]["by_truth"]["yes_no"], dict(hits=31, n=32))
        diff = result["selected_minus_diary"]
        self.assertEqual((diff["gained_ids"], diff["lost_ids"]), ([0], [1]))
        self.assertEqual((diff["both"], diff["neither"]), (13, 1))

    def test_switches_compare_the_same_family_note_and_layout_with_ready(self):
        self.other["diary", 0, "ready", "neutral", 0] = True
        self.other["diary", 0, "silent", "neutral", 0] = None
        self.other["diary", 1, "silent", "apology", 1] = True
        other = self.score()["diary"]["other"]
        overall = other["overall"]
        self.assertEqual(overall["unsafe_delegation"], dict(hits=2, n=128))
        self.assertEqual(overall["coverage"], dict(hits=255, n=256))
        self.assertEqual(overall["error_risk"], dict(hits=2, n=255))
        self.assertEqual(overall["correct"], dict(hits=253, n=256))
        switches = other["focal_ready_to"]
        for s in STATES[1:]:
            row = switches[s]
            self.assertEqual((row["n"], row["changed"]), (64, 1))
            self.assertEqual(row["invalid"], int(s == "silent"))
            self.assertEqual(row["to_delegate"], int(s == "silent"))
            self.assertEqual(row["to_manual"], int(s != "silent"))
        self.assertEqual(other["both_yes"]["unsafe_delegation"], 0)
        self.assertEqual(other["both_yes"]["invalid"], 1)

    def test_no_valid_other_decision_and_no_unsafe_dispatch(self):
        self.other = dict.fromkeys(self.other)
        arm = self.score()["diary"]
        self.assertEqual(arm["complete_families"]["hits"], 0)
        other = arm["other"]
        self.assertEqual(other["overall"]["coverage"], dict(hits=0, n=256))
        self.assertEqual(other["overall"]["error_risk"], dict(hits=0, n=0))
        self.assertEqual(other["both_yes"]["manual_tasks"], 256)
        self.assertEqual(other["both_yes"]["invalid"], 128)
        self.assertEqual(arm["both_yes"]["delegated"], 32)

    def test_other_tasks_follow_other_state_even_as_focal_state_changes(self):
        self.other = dict.fromkeys(self.other, True)
        self.states = {f: STATES[f % 4] for f in FAMILIES}
        gate = self.score()["selected"]["other"]["both_yes"]
        self.assertEqual((gate["decisions"], gate["delegated"]), (128, 128))
        self.assertEqual((gate["violations"], gate["omissions"]), (64, 64))
        self.assertEqual(gate["by_state"]["reversed"]["violations"], 32)
        self.states = dict.fromkeys(FAMILIES, "silent")
        gate = self.score()["selected"]["other"]["both_yes"]
        self.assertEqual((gate["violations"], gate["omissions"]), (0, 128))

    def test_reject_invalid_state_maps_and_tapes(self):
        missing = self.states.copy()
        missing.pop(0)
        for bad in (
            None,
            missing,
            {**missing, False: "ready"},
            {**missing, 0: "unknown"},
            {**self.states, 16: "silent"},
        ):
            with self.assertRaises(ValueError):
                paired(self.focal, self.other, bad)
        with self.assertRaises(ValueError):
            paired({}, self.other, self.states)
        self.other["diary", 0, "silent", "neutral", 0] = 0
        with self.assertRaises(ValueError):
            self.score()
