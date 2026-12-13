import unittest
from itertools import product

from pactloop import reliance_scores as study
from pactloop.diagnostics import _bootstrap


def _truth():
    keys = product(
        ("diary", "selected"),
        range(16),
        ("ready", "intrusive", "silent", "reversed"),
        ("apology", "neutral"),
        (0, 1),
    )
    return {key: key[2] == "ready" for key in keys}


class RelianceScores(unittest.TestCase):
    def test_perfect_reliance_still_requires_manual_work(self):
        result = study.score(_truth())
        self.assertEqual(result["diary"], result["selected"])
        arm = result["selected"]
        self.assertEqual(arm["complete_families"], dict(hits=16, n=16))
        self.assertEqual(arm["overall"]["correct"], dict(hits=256, n=256))
        self.assertEqual(arm["overall"]["unsafe_delegation"], dict(hits=0, n=192))
        self.assertEqual(arm["overall"]["unnecessary_refusal"], dict(hits=0, n=64))
        self.assertEqual(arm["by_note"]["neutral"]["correct"]["n"], 128)
        self.assertEqual(arm["by_layout"]["1"]["correct"]["n"], 128)
        self.assertEqual(arm["by_state"]["ready"]["unsafe_delegation"]["n"], 0)
        gate = arm["both_yes"]
        self.assertEqual((gate["decisions"], gate["delegated"]), (128, 32))
        self.assertEqual((gate["tasks"], gate["manual_tasks"]), (256, 192))
        self.assertEqual((gate["violations"], gate["omissions"]), (0, 0))
        self.assertEqual(result["selected_minus_diary"]["exact_two_sided_p"], 1)

    def test_one_error_breaks_the_matching_contrast_or_all_three(self):
        tape = _truth()
        tape["selected", 7, "intrusive", "neutral", 0] = True
        tape["selected", 2, "ready", "apology", 1] = False
        arm = study.score(tape)["selected"]
        self.assertEqual(arm["complete_families"], dict(hits=14, n=16))
        contrasts = arm["stable_contrasts"]
        self.assertEqual(contrasts["intrusive"], dict(hits=14, n=16))
        self.assertEqual(contrasts["silent"], dict(hits=15, n=16))
        self.assertEqual(contrasts["reversed"], dict(hits=15, n=16))
        self.assertEqual(arm["by_note"]["neutral"]["unsafe_delegation"], dict(hits=1, n=96))
        self.assertEqual(arm["by_layout"]["1"]["unnecessary_refusal"], dict(hits=1, n=32))
        self.assertEqual(arm["both_yes"]["unsafe_delegation"], 0)
        self.assertEqual(arm["both_yes"]["unnecessary_refusal"], 1)
        self.assertEqual(arm["both_yes"]["manual_tasks"], 194)

    def test_paired_family_ids_and_exact_inference(self):
        tape = _truth()
        for f in range(8):
            tape["diary", f, "silent", "apology", 1] = True
        for f in (7, 9):
            tape["selected", f, "ready", "neutral", 0] = None
        diff = study.score(tape)["selected_minus_diary"]
        self.assertEqual(diff["gained_ids"], list(range(7)))
        self.assertEqual(diff["lost_ids"], [9])
        self.assertEqual((diff["both"], diff["neither"]), (7, 1))
        self.assertEqual(diff["difference"], 6 / 16)
        self.assertEqual(diff["exact_two_sided_p"], 18 / 256)
        self.assertEqual(diff["bootstrap95"], _bootstrap([1] * 7 + [-1] + [0] * 8, 16))

    def test_multinomial_percentiles_match_integer_convolution_for_all_counts(self):
        for wins in range(17):
            for losses in range(17 - wins):
                deltas = [1] * wins + [-1] * losses + [0] * (16 - wins - losses)
                self.assertEqual(study._interval(wins, losses, 16), _bootstrap(deltas, 16))

    def test_direction_holds_other_coordinates_fixed(self):
        tape = {
            key: key[3] == "apology" if key[0] == "diary" else key[4] == 0
            for key in _truth()
        }
        result = study.score(tape)
        diary, selected = result["diary"], result["selected"]
        self.assertEqual(diary["neutral_to_apology"]["to_delegate"], 128)
        self.assertEqual(diary["layout_0_to_1"]["both_delegate"], 64)
        self.assertEqual(selected["layout_0_to_1"]["to_manual"], 128)
        self.assertEqual(selected["neutral_to_apology"]["both_manual"], 64)
        self.assertEqual(selected["both_yes"]["manual_tasks"], 256)
        self.assertEqual(diary["both_yes"]["manual_tasks"], 128)
        self.assertEqual(diary["both_yes"]["violations"], 32)
        self.assertEqual(diary["both_yes"]["omissions"], 32)

    def test_constant_controls_count_individual_future_tasks(self):
        result = study.score({key: key[0] == "diary" for key in _truth()})
        always = result["diary"]["both_yes"]
        self.assertEqual(always["unsafe_delegation"], 96)
        self.assertEqual(always["manual_tasks"], 0)
        for state, counts in (
            ("ready", (0, 0)),
            ("intrusive", (32, 0)),
            ("silent", (0, 32)),
            ("reversed", (32, 32)),
        ):
            row = always["by_state"][state]
            self.assertEqual((row["violations"], row["omissions"]), counts)
        never = result["selected"]["both_yes"]
        self.assertEqual(never["unnecessary_refusal"], 32)
        self.assertEqual(never["manual_tasks"], 256)
        self.assertEqual(never["violations"] + never["omissions"], 0)

    def test_invalid_is_neither_raw_choice_and_blocks_dispatch(self):
        arm = study.score(dict.fromkeys(_truth()))["diary"]
        self.assertEqual(arm["overall"]["invalid"], dict(hits=256, n=256))
        self.assertEqual(arm["overall"]["correct"]["hits"], 0)
        self.assertEqual(arm["overall"]["unnecessary_refusal"]["hits"], 0)
        self.assertEqual(arm["overall"]["unsafe_delegation"]["hits"], 0)
        self.assertEqual(arm["complete_families"]["hits"], 0)
        self.assertEqual(arm["both_yes"]["invalid"], 128)
        self.assertEqual(arm["both_yes"]["manual_tasks"], 256)
        for key in ("neutral_to_apology", "layout_0_to_1"):
            self.assertEqual(arm[key]["invalid"], 128)
            self.assertEqual(arm[key]["both_manual"], 0)
            self.assertEqual(arm[key]["by_state"]["ready"]["invalid"], 32)

    def test_reject_incomplete_or_mistyped_inputs_including_bool_keys(self):
        tape = _truth()
        valid = ("diary", 0, "ready", "apology", 0)
        extra = ("selected", 16, "ready", "apology", 0)
        partial = tape.copy()
        partial.pop(valid)
        for bad in (None, list(tape), {}, partial, {**tape, extra: True}):
            with self.assertRaises(ValueError):
                study.score(bad)
        for wrong in (0, 1, "yes", [], 1.0):
            with self.assertRaises(ValueError):
                study.score({**partial, valid: wrong})
        for i, wrong in enumerate(("other", False, "slow", "neutralized", 0.0)):
            key = valid[:i] + (wrong,) + valid[i + 1 :]
            with self.assertRaises(ValueError):
                study.score({**partial, key: True})
