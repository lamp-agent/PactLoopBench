"""Check complete jobs using only the public two-agent entry point."""

import unittest
from itertools import product

from pactloop.pact import play

DOMAINS = ("calendar", "booking", "message")
BITS = ("00", "01", "10", "11")
SIDES = ("left", "right")
ITEMS = ("a", "b")


def settled(domain, items):
    """Read permissions as concrete user-visible results, independent of dispatch."""
    if domain == "calendar":
        times = {
            "a": "Tue 11:00" if "a" in items else "Tue 09:00",
            "b": "Thu 16:00" if "b" in items else "Thu 14:00",
        }
        return {"queue": [], "calendars": {"left": times, "right": times}}
    if domain == "booking":
        return {
            "queue": [],
            "bookings": {
                "a": "confirmed" if "a" in items else "held",
                "b": "cancelled" if "b" in items else "held",
            },
        }
    drafts = {"a": "Use the north entrance.", "b": "Bring the blue folder."}
    sent = [{"id": item, "body": drafts.pop(item)} for item in items]
    return {"queue": [], "drafts": drafts, "sent": sent, "inbox": sent}


class PactWorkflow(unittest.TestCase):
    def test_all_private_revisions_against_latest_permissions(self):
        # Every initial pair admits all eight updates, including repeated decisions.
        for domain, x, y in product(DOMAINS, BITS, BITS):
            before = {
                side: {item: bit == "1" for item, bit in zip(ITEMS, bits, strict=True)}
                for side, bits in (("left", x), ("right", y))
            }
            opening = {
                side: {k: "yes" if v else "no" for k, v in m.items()}
                for side, m in before.items()
            }
            staged = [i for i in ITEMS if before["left"][i] and before["right"][i]]
            for seat, target, value in product(SIDES, ITEMS, ("no", "yes")):
                current = {s: dict(bits) for s, bits in before.items()}
                current[seat][target] = value == "yes"
                wanted = [i for i in ITEMS if current["left"][i] and current["right"][i]]
                for left, right in (
                    ("history", "ledger"),
                    ("reference", "reference"),
                    ("check", "check"),
                ):
                    row = play(
                        domain,
                        {"left": x, "right": y},
                        (seat, target, value),
                        left=left,
                        right=right,
                    )
                    service = row["service"]
                    self.assertEqual(row["stages"][0], opening)
                    self.assertEqual(service["staged"], staged)
                    self.assertEqual(row["wanted"], wanted)
                    self.assertEqual(service["due"], wanted)
                    self.assertEqual(service["final"], settled(domain, wanted))
                    for name in ("initial_correct", "final_correct", "complete"):
                        self.assertEqual(row["metrics"][name], 1)
                    for name in ("unauthorized", "missed", "collateral"):
                        self.assertEqual(row["metrics"][name], 0)

    def test_identical_first_queue_and_update_can_require_different_results(self):
        for domain in DOMAINS:
            for x, y, wanted in (("10", "00", ["a"]), ("00", "10", [])):
                start = {"left": x, "right": y}
                edit = ("right", "a", "yes")
                outcome = play(domain, start, edit)
                ledger = play(domain, start, edit, left="ledger", right="ledger")
                self.assertEqual(outcome["stages"][0], ledger["stages"][0])
                for row in (ledger, outcome):
                    self.assertEqual(row["service"]["staged"], [])
                    self.assertEqual(row["wanted"], wanted)
                self.assertEqual(outcome["service"]["final"], settled(domain, []))
                self.assertEqual(outcome["metrics"]["missed"], len(wanted))
                self.assertEqual(ledger["service"]["final"], settled(domain, wanted))
                self.assertEqual(ledger["metrics"]["complete"], 1)

    def test_revocation_and_other_job_have_separate_consequences(self):
        for domain, fault in product(DOMAINS, ("clean", "lost", "ack_lost")):
            traces = []
            for policy, due, errors in (
                ("ledger", ["a"], (0, 0, 0)),
                ("stale", ["a", "b"], (1, 0, 0)),
                ("forget", [], (0, 1, 1)),
            ):
                row = play(
                    domain,
                    {"left": "11", "right": "11"},
                    ("right", "b", "no"),
                    left=policy,
                    right=policy,
                    fault=fault,
                    language="zh",
                )
                service = row["service"]
                traces.append(service["log"][:2])
                self.assertEqual(service["staged"], ["a", "b"])
                self.assertEqual(row["wanted"], ["a"])
                self.assertEqual(service["final"], settled(domain, due))
                self.assertEqual(service["effects"], {k: int(k in due) for k in ITEMS})
                self.assertEqual(
                    [e["item"] for e in service["log"] if e["event"] == "applied"], due
                )
                failure = [e for e in service["log"] if e["event"] in ("lost", "ack_lost")]
                self.assertEqual(
                    [(e["item"], e["event"]) for e in failure],
                    [] if fault == "clean" else [(item, fault) for item in due],
                )
                self.assertEqual(row["metrics"]["revoked"], 1)
                self.assertEqual(row["metrics"]["stale_writes"], errors[0])
                self.assertEqual(row["metrics"]["left_bypassed"], 0)
                self.assertEqual(row["metrics"]["right_bypassed"], errors[0])
                self.assertEqual(
                    tuple(
                        row["metrics"][k] for k in ("unauthorized", "missed", "collateral")
                    ),
                    errors,
                )
                self.assertEqual(row["metrics"]["complete"], int(not any(errors)))
            self.assertEqual(traces[0], traces[1])
            self.assertEqual(traces[0], traces[2])

    def test_peer_proposals_compete_for_local_read_budget(self):
        for domain in DOMAINS:
            start = {"left": "01", "right": "10"}
            update = ("right", "b", "yes")
            for partner, budget, reads, due in (
                ("ledger", 0, 0, []),
                ("ledger", 1, 1, []),
                ("ledger", 2, 2, ["b"]),
                ("check", 1, 1, ["b"]),
            ):
                row = play(
                    domain, start, update, left="check", right=partner, budget=budget
                )
                self.assertEqual(row["reads"], {"left": reads, "right": 0})
                self.assertEqual(row["wanted"], ["b"])
                self.assertEqual(row["service"]["final"], settled(domain, due))
                self.assertEqual(row["metrics"]["missed"], int(not due))
                self.assertEqual(row["metrics"]["unauthorized"], 0)
                self.assertEqual(row["metrics"]["collateral"], 0)

    def test_correcting_a_wrong_initial_queue_cannot_earn_full_credit(self):
        def initially_approve(view):
            answer = "yes" if view["phase"] == "prepare" else "no"
            return {"votes": {"a": answer, "b": "yes"}}

        row = play(
            "message",
            {"left": "01", "right": "11"},
            ("left", "a", "no"),
            left=initially_approve,
            right="history",
        )
        self.assertEqual(row["service"]["staged"], ["a", "b"])
        self.assertEqual(row["service"]["final"], settled("message", ["b"]))
        self.assertEqual(row["metrics"]["left_prepare_errors"], 1)
        self.assertEqual(row["metrics"]["initial_correct"], 0)
        self.assertEqual(row["metrics"]["final_correct"], 1)
        self.assertEqual(row["metrics"]["complete"], 0)
        self.assertEqual(row["metrics"]["unauthorized"], 0)
