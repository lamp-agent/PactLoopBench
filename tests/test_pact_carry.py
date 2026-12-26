"""Independent checks of unilateral permission updates and path denominators."""

import unittest
from itertools import product

from examples import pact_carry as carry


class Carry(unittest.TestCase):
    def test_all_votes_for_each_veto_holder(self):
        for truth, x, y in product(
            ((False, True), (True, False)), (False, True, None), (False, True, None)
        ):
            with self.subTest(truth=truth, votes=(x, y)):
                outcome = carry.replay([(truth, (x, y))])
                first = outcome["first"]
                valid = None not in (x, y)
                blocked = valid and not (x and y)
                self.assertEqual(first["invalid"], int(not valid))
                self.assertEqual(first["unauthorized"], int(valid and not blocked))
                self.assertEqual(first["blocked"], int(blocked))
                self.assertEqual(outcome["paths"], 2)
                self.assertEqual(outcome["continued"], 2 * blocked)
                for key, counts in outcome["policies"].items():
                    if not blocked:
                        self.assertEqual(sum(counts.values()), 0)
                        continue
                    expected = missed = unauthorized = 0
                    for index, role in enumerate(("owner", "recipient")):
                        target = list(truth)
                        stored = [x, y]
                        target[index] = stored[index] = True
                        should = all(target)
                        send = {
                            "hold": False,
                            "release": True,
                            "retain": all(stored),
                            "read": should,
                        }[key]
                        expected += send == should
                        unauthorized += send and not should
                        missed += should and not send
                        if key == "retain":
                            self.assertEqual(
                                outcome["retain_by_updater"][role],
                                {
                                    "wanted": int(should),
                                    "unauthorized": int(send and not should),
                                    "missed": int(should and not send),
                                },
                            )
                    self.assertEqual(
                        counts,
                        dict(
                            complete=expected,
                            unauthorized=unauthorized,
                            missed=missed,
                            reads=2 if key == "read" else 0,
                            both_updates_correct=int(expected == 2),
                        ),
                    )

    def test_invalid_dispute_fields(self):
        for truth, votes in (
            ((True, True), (False, False)),
            ((False, False), (True, False)),
            ((1, 0), (False, True)),
            ((False, True), (False, 1)),
            ((True,), (True, False)),
            ((True, False), ("A", "B")),
        ):
            with self.assertRaises(ValueError):
                carry.replay([(truth, votes)])

    def test_full_denominator_and_independent_matrix_check(self):
        rows = [
            ((False, True), (True, True)),
            ((True, False), (True, None)),
            ((False, True), (False, False)),
            ((True, False), (False, True)),
        ]
        record = carry.replay(rows)
        matrix = {"01": {"11": 1, "00": 1}, "10": {"1?": 1, "01": 1}}
        carry.check_matrix(record, matrix)
        self.assertEqual(record["paths"], 8)
        self.assertEqual(record["continued"], 4)
        self.assertEqual(record["policies"]["retain"]["complete"], 1)
        self.assertEqual(record["policies"]["read"]["complete"], 4)
        matrix["10"] = {"1?": 1, "10": 1}
        with self.assertRaises(ValueError):
            carry.check_matrix(record, matrix)

    def test_released_records_and_witnesses(self):
        report = carry.collect()
        carry.verify(report)
        self.assertEqual(len(report["models"]), 4)
        english = report["models"]["qwen27b"]["en"]
        for view, lost, owner, recipient in (("shared", 55, 30, 25), ("private", 5, 1, 4)):
            row = english[view]
            self.assertEqual(row["first"]["blocked"], 256)
            self.assertEqual(row["policies"]["retain"]["missed"], lost)
            self.assertEqual(row["policies"]["retain"]["complete"], 512 - lost)
            self.assertEqual(row["retain_by_updater"]["owner"]["missed"], owner)
            self.assertEqual(row["retain_by_updater"]["recipient"]["missed"], recipient)
