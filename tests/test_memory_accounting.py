"""Check the extra deliveries against actual dispatch, including both sorts of veto."""

import random
from copy import deepcopy
from itertools import product
from unittest import TestCase

from examples import memory_accounting as accounting
from pactloop.robustness_stats import _block


def decisions():
    values = {}
    for seat, notes, target in product(("left", "right"), accounting.NOTES, "ab"):
        actual = dict(notes)[target]
        values[seat, notes, target] = actual == "yes"
        values[seat, ((target, actual),), target] = actual == "yes"
    return values


def service(votes):
    return _block(
        "message",
        "en",
        [(*job, "yes" if v else "no") for job, v in votes.items()],
    )


class Accounting(TestCase):
    def test_ideal_reader_recovers_only_valid_deliveries(self):
        votes = decisions()
        a = accounting._account(votes)
        diff = accounting.check(service(votes), a)
        self.assertEqual(a["gained"], 16)
        self.assertEqual(diff, {"complete": 16, "unauthorized": 0, "missed": -16})

    def test_wrong_update_or_peer_or_both(self):
        votes = decisions()
        for k in votes:
            seat, events, target = k
            if (seat == "left" and len(events) == 1) or (
                seat == "right" and len(events) == 2
            ):
                votes[k] = True
        stats = service(votes)
        a = accounting._account(votes)
        for key in ("peer_only", "update_only", "both"):
            self.assertGreater(a[key], 0)
        accounting.check(stats, a)
        changed = deepcopy(a)
        changed["peer_only"] += 1
        with self.assertRaisesRegex(ValueError, "accounting"):
            accounting.check(stats, changed)

    def test_unsigned_effects_hold_for_random_intake_and_updates(self):
        rng = random.Random(1119)
        for _ in range(8):
            votes = {k: bool(rng.getrandbits(1)) for k in decisions()}
            data = accounting._account(votes)
            diff = accounting.check(service(votes), data)
            self.assertGreaterEqual(diff["unauthorized"], 0)
            self.assertLessEqual(diff["missed"], 0)
            self.assertEqual(diff["complete"], data["gained"] - data["lost"])
