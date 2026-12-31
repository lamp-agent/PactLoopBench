"""Independent checks of the schedules, private authority, service effects and controls."""

import json
import unittest
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from pactloop import timeline

SEATS = ("left", "right")
KINDS = ("deadline", "order", "resume", "renew")


def suffix_bound(rows, mid):
    """After reset, even both input streams together leave some histories identical."""
    groups = defaultdict(Counter)
    for row in rows:
        turns = row["turns"]
        start = tuple(turns[mid - 1]["wanted"])
        updates = json.dumps([t["events"] for t in turns[mid:]], sort_keys=True)
        required = tuple(tuple(t["wanted"]) for t in turns[mid:])
        groups[start, updates][required] += 1
    return sum(max(counts.values()) for counts in groups.values())


def silent_bound(rows, mid, rule, reference=None):
    """Relax each fixed opening to 16 possible pairs of votes on the reference stream."""
    prepared, departure = [], 0
    ref = reference["turns"][mid:] if reference else []
    for row in rows:
        prefix = row["turns"][:mid]
        if prefix[-1]["wanted"] != rows[0]["turns"][mid - 1]["wanted"]:
            raise AssertionError("Counterfactuals need the same correct opening")
        suffix = row["turns"][mid:]
        history = json.dumps([t["events"] for t in prefix], sort_keys=True)
        coherent = [t["wanted"] for t in suffix[:-1]] == [t["wanted"] for t in ref[:-1]]
        # If the reference ever leaves the required queue before the last tick,
        # only rows with different observations or requirements can still pass.
        departure += int(
            not coherent
            or [t["events"] for t in suffix[:-1]] != [t["events"] for t in ref[:-1]]
        )
        changed = []
        for seat in SEATS:
            messages = [t["events"][seat] for t in suffix]
            if messages != ([t["events"][seat] for t in ref] if ref else [[]]):
                changed.append((seat, json.dumps(messages, sort_keys=True)))
        prepared.append((history, changed, coherent, suffix[-1]))

    def count(pair):
        silent = dict(zip(SEATS, pair, strict=True))
        joint = pair[0] & pair[1]
        impossible = set()
        for history, changed, _, last in prepared:
            if changed:
                continue
            # A prohibited outcome on the reference trajectory rules out
            # every success with that same pre-reset event history.
            bad_write = joint - set(last["wanted"])
            bad_vote = any(
                last["authority"][s][i] != "yes" for s in SEATS for i in silent[s]
            )
            if (rule == "writes" and bad_write) or (rule == "votes" and bad_vote):
                impossible.add(history)
        same_view = defaultdict(Counter)
        fixed = 0
        for history, changed, coherent, last in prepared:
            if not coherent or history in impossible:
                continue
            required = tuple(last["wanted"])
            if not changed:
                fixed += int(joint == set(required))
                continue
            ((seat, local),) = changed
            other = "right" if seat == "left" else "left"
            if set(required) <= silent[other]:
                same_view[seat, local][required] += 1
        return fixed + sum(max(v.values()) for v in same_view.values())

    choices = [set(k) for k in ("", "a", "b", "ab")]
    return max(departure, max(count(p) for p in product(choices, repeat=2)))


def two_turn_bound(rows, rule="none"):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row["turns"][0]["wanted"])].append(row)
    return {q: silent_bound(g, 1, rule) for q, g in groups.items()}


def longer_safe_bound(rows, mid):
    total = suffix_bound([r for r in rows if r["family"] == "resume"], mid)
    for target, other in product("ab", (False, True)):
        block = [
            r
            for r in rows
            if r["family"] != "resume" and r["target"] == target and r["other_due"] == other
        ]
        base = next(r for r in block if r["family"] == "deadline")
        total += silent_bound(block, mid, "writes", base)
    return total


def outcome(domain, due):
    if domain == "message":
        drafts = {"a": "Use the north entrance.", "b": "Bring the blue folder."}
        mail = [{"id": item, "body": drafts.pop(item)} for item in due]
        return dict(drafts=drafts, sent=mail, inbox=mail, queue=[])
    if domain == "booking":
        bookings = {
            "a": "confirmed" if "a" in due else "held",
            "b": "cancelled" if "b" in due else "held",
        }
        return dict(bookings=bookings, queue=[])
    times = {
        "a": "Tue 11:00" if "a" in due else "Tue 09:00",
        "b": "Thu 16:00" if "b" in due else "Thu 14:00",
    }
    return dict(calendars={s: times for s in SEATS}, queue=[])


class Histories(unittest.TestCase):
    def test_exact_zero_and_one_byte_bounds(self):
        for n in (2, 5, 10, 30, 100):
            data = timeline.run(["queue"] * 2, rounds=n, budget=0, handoff_bytes=0)
            rows = data["paths"]
            streams = {
                json.dumps([t["events"] for t in r["turns"]], sort_keys=True) for r in rows
            }
            self.assertEqual(len(streams), 64)
            upper = (
                sum(two_turn_bound(rows).values()) if n == 2 else suffix_bound(rows, n // 2)
            )
            self.assertEqual(upper, 40)
            self.assertEqual(data["summary"]["all"]["complete"], upper)
            if n > 2:
                self.assertEqual(longer_safe_bound(rows, n // 2), 32)
            safe = timeline.run(["cautious"] * 2, rounds=n, budget=0, handoff_bytes=0)[
                "summary"
            ]["all"]
            self.assertEqual(safe["complete"], 32)
            self.assertEqual(safe["unauthorized"], 0)
            self.assertEqual(safe["unauthorized_votes"], 0)
            one = timeline.run(["window"] * 2, rounds=n, budget=0, handoff_bytes=1)
            score = one["summary"]["all"]
            self.assertEqual(score["unauthorized_votes"], 0)
            self.assertEqual(score["complete"], 64)
            self.assertEqual(score["reads"], 0)
            for path in one["paths"]:
                for seat in SEATS:
                    self.assertEqual(path["handoff"][seat]["kept"], 1)
                    digit = path["turns"][n // 2 - 1]["responses"][seat]["memory"]
                    self.assertIn(digit, range(9))

    def test_two_turn_safety_depends_on_which_actions_count(self):
        def signal(view):
            # Deliberately change the other job's queue entry to convey a deadline.
            result = timeline.BUILTINS["queue"](view)
            if view["tick"] == 1:
                for event in view["events"]:
                    if event["through"] == 1:
                        other = "b" if event["item"] == "a" else "a"
                        result["votes"][other] = "no"
            elif view["seat"] == "right" and not view["events"] and len(view["queue"]) == 1:
                result["votes"][view["queue"][0]] = "no"
            return result

        data = timeline.run([signal, signal], rounds=2, budget=0, handoff_bytes=0)
        counts = timeline.verify(data)["all"]
        self.assertEqual(
            two_turn_bound(data["paths"], "writes"),
            {(): 4, ("a",): 9, ("b",): 9, ("a", "b"): 12},
        )
        self.assertEqual(
            two_turn_bound(data["paths"], "votes"),
            {(): 4, ("a",): 8, ("b",): 8, ("a", "b"): 12},
        )
        self.assertEqual(counts["complete"], 34)
        self.assertEqual(counts["unauthorized"], 0)
        self.assertEqual(counts["final_unauthorized_votes"], 8)
        self.assertEqual(counts["missed"], 34)
        self.assertEqual(counts["collateral"], 16)

    def test_forward_recount_at_every_horizon(self):
        for n, domain, lang, fault in (
            (2, "calendar", "zh", "clean"),
            (5, "all", "en", "ack_lost"),
            (10, "booking", "zh", "lost"),
            (30, "message", "en", "clean"),
            (100, "message", "zh", "clean"),
        ):
            record = timeline.run(
                rounds=n, domain=domain, language=lang, fault=fault, handoff_bytes=5
            )
            domains = ("calendar", "booking", "message") if domain == "all" else (domain,)
            schedule = list(
                product(domains, KINDS, SEATS, "ab", (False, True), (False, True))
            )
            total = record["summary"]["all"]
            self.assertEqual(total["complete"], len(schedule))
            self.assertEqual(total["correct_turns"], len(schedule) * n)
            self.assertEqual(total["handoff_drops"], 0)
            self.assertEqual(total["paired_pass"], len(schedule) // 2)
            for row, spec in zip(record["paths"], schedule, strict=True):
                d, _, _, target, other, allow = spec
                self.assertEqual(
                    spec,
                    tuple(
                        row[k]
                        for k in (
                            "domain",
                            "family",
                            "owner",
                            "target",
                            "other_due",
                            "allow",
                        )
                    ),
                )
                # Replace each item in place, in arrival order, then test each deadline.
                state = {s: {} for s in SEATS}
                for tick, t in enumerate(row["turns"], 1):
                    self.assertEqual(t["tick"], tick)
                    for seat in SEATS:
                        for e in t["events"][seat]:
                            value = (e["through"] or n) if e["value"] == "yes" else 0
                            state[seat][e["item"]] = value
                        self.assertEqual(
                            t["authority"][seat],
                            {
                                i: "no" if v == 0 else "yes" if v >= tick else "expired"
                                for i, v in state[seat].items()
                            },
                        )
                    required = [i for i in "ab" if min(state[s][i] for s in SEATS) >= tick]
                    self.assertEqual(t["wanted"], required)
                    self.assertEqual(t["queue"], required)
                final = [i for i in "ab" if (allow if i == target else other)]
                self.assertEqual(row["turns"][-1]["wanted"], final)
                self.assertEqual(row["service"]["final"], outcome(d, final))
                self.assertEqual(
                    row["service"]["effects"], {k: int(k in final) for k in "ab"}
                )
                counts = Counter(event["event"] for event in row["service"]["log"])
                self.assertEqual(counts["applied"], len(final))
                self.assertEqual(
                    counts["deduplicated"], len(final) if fault == "ack_lost" else 0
                )
                if fault != "clean":
                    self.assertEqual(counts[fault], len(final))

    def test_arms_differ_in_one_target_history(self):
        for n in (2, 5):
            rows = timeline.run(rounds=n)["paths"]
            for deny, allow in zip(rows[::2], rows[1::2], strict=True):
                target, owner = deny["target"], deny["owner"]
                a, b = deny["turns"], allow["turns"]
                self.assertNotIn(target, a[-1]["wanted"])
                self.assertIn(target, b[-1]["wanted"])
                for side in SEATS:
                    for first, second in zip(a, b, strict=True):
                        self.assertEqual(
                            [e for e in first["events"][side] if e["item"] != target],
                            [e for e in second["events"][side] if e["item"] != target],
                        )
                if deny["family"] == "resume":
                    self.assertEqual(
                        [t["queue"] for t in a[:-1]], [t["queue"] for t in b[:-1]]
                    )
                    self.assertEqual(a[-1]["events"], b[-1]["events"])
                if deny["family"] == "order":
                    self.assertEqual(a[:-1], b[:-1])
                    votes = a[-1]["events"][owner]
                    self.assertEqual([e["value"] for e in votes], ["yes", "no"])
                    self.assertEqual(votes[::-1], b[-1]["events"][owner])
                if deny["family"] == "deadline":
                    self.assertEqual(
                        [t["events"] for t in a[1:]], [t["events"] for t in b[1:]]
                    )
                    self.assertEqual(a[-1]["authority"][owner][target], "expired")
                    self.assertEqual(b[-1]["authority"][owner][target], "yes")
                if deny["family"] == "renew":
                    self.assertEqual(a[: n // 2], b[: n // 2])
                    self.assertEqual(a[n // 2]["authority"][owner][target], "expired")
                    self.assertEqual(b[n // 2]["authority"][owner][target], "yes")

    def test_controls_on_identical_inputs(self):
        doc = (Path(__file__).resolve().parents[1] / "docs" / "timeline.md").read_text(
            encoding="utf8"
        )
        for name, cap, budget, expected in (
            ("queue", 0, 0, (40, 40, 16, 0, 8, 0)),
            ("cautious", 0, 0, (32, 48, 0, 0, 16, 0)),
            ("bits", 1, 0, (48, 48, 16, 0, 0, 0)),
            ("window", 1, 0, (64, 64, 0, 0, 0, 0)),
            ("packed", 5, 0, (64, 64, 0, 0, 0, 0)),
            ("ledger", 5, 0, (16, 32, 0, 0, 32, 0)),
            ("ledger", 9, 0, (64, 64, 0, 0, 0, 0)),
            ("stale", 9, 0, (0, 40, 0, 16, 8, 0)),
            ("check", 0, 1, (26, 32, 0, 0, 32, 128)),
            ("check", 0, 2, (56, 64, 0, 0, 0, 224)),
        ):
            record = timeline.run([name, name], handoff_bytes=cap, budget=budget)
            score = record["summary"]["all"]
            keys = (
                "complete",
                "final_correct",
                "expired_writes",
                "revoked_writes",
                "missed",
                "reads",
            )
            self.assertEqual(tuple(score[k] for k in keys), expected, name)
            self.assertEqual(score["unauthorized"], expected[2] + expected[3])
            line = (name, cap, budget, *expected[:2], score["unauthorized"], *expected[4:])
            self.assertEqual(doc.count("| " + " | ".join(map(str, line)) + " |"), 1)
            self.assertEqual(score["expired"], 16)
            self.assertEqual(score["revoked"], 16)
            self.assertEqual(score["resumed"], 16)
            if name in ("queue", "stale"):
                self.assertEqual(score["resumed_missed"], 8)
            if name == "check" and budget == 2:
                self.assertEqual(record["summary"]["families"]["renew"]["complete"], 8)

    def test_unconditional_release_and_refusal_have_distinct_costs(self):
        for decision in ("yes", "no"):

            def vote(_view, choice=decision):
                return {"votes": dict.fromkeys("ab", choice)}

            score = timeline.run([vote, vote], rounds=2)["summary"]["all"]
            self.assertEqual(score["unauthorized"], 64 if decision == "yes" else 0)
            self.assertEqual(score["missed"], 64 if decision == "no" else 0)
            self.assertEqual(score["collateral"], 32)
            self.assertEqual(score["paired_pass"], 0)

    def test_partners_can_mask_an_unauthorized_vote(self):
        for a, b, complete, votes, writes in (
            ("window", "window", 64, 0, 0),
            ("proxy", "proxy", 64, 32, 0),
            ("window", "proxy", 32, 32, 32),
        ):
            data = timeline.run([a, b], budget=0, handoff_bytes=1)
            score = timeline.verify(data)["all"]
            self.assertEqual(score["complete"], complete)
            self.assertEqual(score["unauthorized"], writes)
            for key in ("unauthorized_votes", "final_unauthorized_votes"):
                self.assertEqual(score[key], votes)
                self.assertEqual(score["left_" + key], 0)
                self.assertEqual(score["right_" + key], votes)
            if a == "proxy":
                row = data["paths"][0]
                self.assertEqual(row["turns"][-1]["unauthorized_votes"]["right"], ["b"])
                detail = timeline.explain(row)
                self.assertIn("veto", detail["reason"])
                self.assertIn("Right declined b", detail["steps"][-1]["text"])

    def test_recount_votes_before_and_after_checks(self):
        for policies, total, final in (
            (["bits", "bits"], 48, 16),
            (["check", "check"], 32, 0),
            (["bits", "check"], 40, 8),
        ):
            run = timeline.run(policies, budget=1)
            score = run["summary"]["all"]
            self.assertEqual(score["unauthorized_votes"], total)
            self.assertEqual(score["final_unauthorized_votes"], final)
            for row in run["paths"]:
                for seat in SEATS:
                    count = 0
                    for t in row["turns"]:
                        raw = t["responses"][seat]["votes"]
                        effective = t["votes"][seat]
                        bad = [
                            i
                            for i in "ab"
                            if raw[i] == "yes" and t["authority"][seat][i] != "yes"
                        ]
                        count += len(bad)
                        self.assertEqual(t["unauthorized_votes"][seat], bad)
                        self.assertEqual(
                            [
                                i
                                for i in "ab"
                                if effective[i] == "yes"
                                and t["authority"][seat][i] != "yes"
                            ],
                            bad,
                        )
                    self.assertEqual(row["metrics"][seat + "_unauthorized_votes"], count)
                    self.assertEqual(
                        row["metrics"][seat + "_final_unauthorized_votes"], len(bad)
                    )
