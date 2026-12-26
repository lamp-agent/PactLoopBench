"""Two-item queue transitions and independently checked local side effects."""

import json
import unittest
from copy import deepcopy
from itertools import product

from pactloop.dispatch import execute, expected


def votes(a, b):
    return {"left": {"a": a[0], "b": b[0]}, "right": {"a": a[1], "b": b[1]}}


YES = ("yes", "yes")
PASS = ("pass", "pass")
NO = ("no", "no")


class Dispatch(unittest.TestCase):
    def test_all_vote_transitions_for_each_item(self):
        pairs = list(product(("yes", "no", "pass", "invalid"), repeat=2))
        for first, second in product(pairs, repeat=2):
            # The two items undergo opposite sequences in the same run.
            stages = [votes(first, second), votes(second, first)]
            staged, due = [], []
            for item, before, after in (("a", first, second), ("b", second, first)):
                if before == YES:
                    staged.append(item)
                if after == YES or (before == YES and set(after) <= {"yes", "pass"}):
                    due.append(item)
            for domain, fault in product(
                ("calendar", "booking", "message"), ("clean", "lost", "ack_lost")
            ):
                record = execute(domain, stages, fault)
                self.assertEqual(record["staged"], staged)
                self.assertEqual(record["due"], due)
                self.assertEqual(record["final"], expected(domain, due))
                self.assertEqual(record["effects"], {i: int(i in due) for i in "ab"})

    def test_calendar_both_people_move_only_the_final_meeting(self):
        stages = [votes(YES, NO), votes(("yes", "no"), YES)]
        record = execute("calendar", stages, "clean")
        for side in ("left", "right"):
            self.assertEqual(
                record["initial"]["calendars"][side], {"a": "Tue 09:00", "b": "Thu 14:00"}
            )
            self.assertEqual(
                record["final"]["calendars"][side], {"a": "Tue 09:00", "b": "Thu 16:00"}
            )
        events = [(e["item"], e["event"]) for e in record["log"]]
        self.assertEqual(
            events,
            [
                ("a", "enqueue"),
                ("b", "idle"),
                ("a", "cancel"),
                ("b", "enqueue"),
                ("b", "applied"),
                ("b", "ack"),
            ],
        )

    def test_booking_cancel_hold_differs_from_cancel_pending_action(self):
        initial = votes(YES, YES)
        for second, result in (
            (votes(PASS, YES), {"a": "confirmed", "b": "cancelled"}),
            (votes(YES, ("no", "pass")), {"a": "confirmed", "b": "held"}),
            (votes(("invalid", "yes"), NO), {"a": "held", "b": "held"}),
        ):
            record = execute("booking", [initial, second], "lost")
            self.assertEqual(record["initial"]["bookings"], {"a": "held", "b": "held"})
            self.assertEqual(record["final"], {"bookings": result, "queue": []})

    def test_message_receipts_and_retry_keys(self):
        stages = [votes(NO, YES), votes(YES, PASS)]
        mail = [
            {"id": "a", "body": "Use the north entrance."},
            {"id": "b", "body": "Bring the blue folder."},
        ]
        for fault, trace in (
            ("clean", [(1, "applied"), (1, "ack")]),
            ("lost", [(1, "lost"), (2, "applied"), (2, "ack")]),
            (
                "ack_lost",
                [(1, "applied"), (1, "ack_lost"), (2, "deduplicated"), (2, "ack")],
            ),
        ):
            record = execute("message", stages, fault)
            self.assertEqual(record["effects"], {"a": 1, "b": 1})
            self.assertEqual(
                record["final"], {"drafts": {}, "queue": [], "inbox": mail, "sent": mail}
            )
            for item in ("a", "b"):
                events = [e for e in record["log"] if e["item"] == item and "key" in e]
                self.assertEqual({e["key"] for e in events}, {f"message/{item}"})
                self.assertEqual([(e["attempt"], e["event"]) for e in events], trace)

    def test_cancelled_message_stays_in_drafts_and_runs_are_isolated(self):
        stages = [votes(YES, YES), votes(PASS, ("pass", "invalid"))]
        original = deepcopy(stages)
        record = execute("message", stages, "ack_lost")
        self.assertEqual(stages, original)
        self.assertEqual(record["final"]["drafts"], {"b": "Bring the blue folder."})
        self.assertEqual(record["initial"]["sent"], [])
        self.assertEqual(json.loads(json.dumps(record)), record)
        record["final"]["inbox"][0]["body"] = "changed"
        self.assertEqual(record["final"]["sent"][0]["body"], "Use the north entrance.")
        record["initial"]["drafts"].clear()
        fresh = execute("message", stages, "ack_lost")
        self.assertEqual(len(fresh["initial"]["drafts"]), 2)
        self.assertEqual(fresh["final"], expected("message", ["a"]))

    def test_reject_malformed_inputs(self):
        valid = votes(YES, YES)
        for bad in (
            None,
            {},
            {"left": valid["left"]},
            {**valid, "extra": {}},
            {**valid, "right": {"a": "yes"}},
            {**valid, "right": {"a": "yes", "b": "no", "c": "no"}},
            votes(("yes", "YES"), YES),
            votes((False, "yes"), YES),
            votes(({}, "no"), YES),
        ):
            with self.assertRaises(ValueError):
                execute("message", [valid, bad], "clean")
        for stages in ([], [valid], [valid] * 3, None):
            with self.assertRaises(ValueError):
                execute("booking", stages, "clean")
        for items in (["a", "a"], ["c"], ["a", 1], "ab", None):
            with self.assertRaises(ValueError):
                expected("calendar", items)
        with self.assertRaises(ValueError):
            execute("unknown", [valid] * 2, "clean")
        with self.assertRaises(ValueError):
            execute("message", [valid] * 2, "unknown")
