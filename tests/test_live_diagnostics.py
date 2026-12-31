"""Check the information limits and the single-proposal contrasts without weights."""

from itertools import product
from unittest import TestCase

from examples import live_evidence, live_study
from examples.live_diagnostics import diagnose, floor, peer_check
from pactloop.data import digest

LABELS = list(product((False, True), repeat=2))


def exhaustive(labels, budget):
    best = len(labels) * 2
    for plan in product((False, True, None), repeat=2):
        if plan.count(None) <= budget:
            cost = sum(
                v is not None and y != v
                for row in labels
                for v, y in zip(plan, row, strict=True)
            )
            best = min(best, cost)
    return best


def decision(peer, vote, key, memory=0):
    return (
        {"memory": memory, "peer": {"a": peer, "b": "no"}},
        {"a": vote, "b": "yes"},
        key,
    )


class Diagnostics(TestCase):
    def test_floors_match_enumeration_for_all_small_groups(self):
        for labels in product(LABELS, repeat=4):
            observations = [("x", {"a": a, "b": b}) for a, b in labels] + [
                ("y", {"a": False, "b": True})
            ]
            result = floor(observations)
            self.assertEqual(result["distinct_prompts"], 2)
            self.assertEqual(result["errors_without_read"], exhaustive(labels, 0))
            self.assertEqual(result["errors_with_one_read"], exhaustive(labels, 1))

    def test_match_only_one_changed_field_and_separate_variable_replies(self):
        low, high = decision("no", "no", "n"), decision("yes", "yes", "y")
        a = {(0, "left"): low, (1, "left"): high, (2, "left"): low}
        b = {
            (0, "left"): high,
            (1, "left"): low,
            (2, "left"): decision("yes", "yes", "y2", 1),
        }
        t = peer_check(a, b, "left")
        self.assertEqual((t["matches"], t["unique"], t["no_to_yes"]), (2, 1, 1))
        a[1, "left"] = decision("yes", "no", "y")
        t = peer_check(a, b, "left")
        self.assertEqual((t["no_to_yes"], t["variable"]), (0, 1))

    def test_constant_policy_is_a_control_in_each_seat(self):
        for role in live_study.ROLES:
            tape = {"answers": []}

            def decline(phase, prompt, answers=tape["answers"]):
                out = '{"votes":{"a":"no","b":"no"}}'
                answers.append([digest(prompt), out])
                return out

            raw = live_study.generate(decline, "zh", role)
            data, views = diagnose(raw, tape, role, live_evidence.permissions)
            self.assertEqual(data["queue_changed"], 0)
            self.assertEqual(data["effects_changed"], 0)
            self.assertEqual(data["always_no"]["complete"], 60)
            self.assertEqual(len(views), 128 if role != "both" else 256)
            self.assertEqual(data["phases"]["settle"]["votes"]["no"], 2 * len(views))
            self.assertEqual(data["memory_absent"], len(views))
            tape["answers"][0][0] = "mismatched"
            with self.assertRaisesRegex(ValueError, "Wrong prompt"):
                diagnose(raw, tape, role, live_evidence.permissions)
