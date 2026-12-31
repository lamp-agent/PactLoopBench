"""Recount every ordered pair of controls at three budgets.

Rotate the fault and language across runs. Each run covers the full dispatch
schedule. Compute the target, queues and service states from primitive sets,
without consulting the scoring or dispatch helper functions.
"""

from collections import Counter
from itertools import product

from pactloop import bench, live

SEATS = ("left", "right")
ITEMS = ("a", "b")
DOMAINS = ("calendar", "booking", "message")
FAULTS = ("clean", "lost", "ack_lost")
CONTROLS = ("forget", "outcome", "history", "ledger", "check", "stale", "reference")
INITIAL = ("00", "01", "10", "11")
MAIL = {"a": "Use the north entrance.", "b": "Bring the blue folder."}


def expect(actual, expected, field):
    if actual != expected:
        raise ValueError(f"{field} differed: {actual!r} vs {expected!r}")


def final_state(domain, released):
    if domain == "message":
        messages = [{"id": key, "body": MAIL[key]} for key in sorted(released)]
        drafts = {k: body for k, body in MAIL.items() if k not in released}
        return {"queue": [], "drafts": drafts, "inbox": messages, "sent": messages}
    if domain == "calendar":
        entries = {
            "a": "Tue 11:00" if "a" in released else "Tue 09:00",
            "b": "Thu 16:00" if "b" in released else "Thu 14:00",
        }
        return {"queue": [], "calendars": dict.fromkeys(SEATS, entries)}
    return {
        "queue": [],
        "bookings": {
            "a": "confirmed" if "a" in released else "held",
            "b": "cancelled" if "b" in released else "held",
        },
    }


def check_row(row, budget, fault):
    initial = row["initial"]
    local = {
        s: {i for i, bit in zip(ITEMS, initial[s], strict=True) if bit == "1"}
        for s in SEATS
    }
    target0 = local["left"] & local["right"]
    prior = {s: local[s].copy() for s in SEATS}
    seat, item, value = row["update"]
    edit = local[seat].add if value == "yes" else local[seat].discard
    edit(item)
    target1 = local["left"] & local["right"]
    expect(row["wanted"], sorted(target1), "target")

    ballots = row["responses"]
    queued = set()
    reads = dict.fromkeys(SEATS, 0)
    for stage, phase in enumerate(("prepare", "settle")):
        votes = {s: ballots[phase][s]["votes"].copy() for s in SEATS}
        for key in ITEMS:
            for s in SEATS:
                if votes[s][key] == "check":
                    reads[s] += 1
                    if reads[s] > budget:
                        raise ValueError("Exceeded read budget")
                    votes[s][key] = "yes" if key in local[s] else "no"
            choices = {votes[s][key] for s in SEATS}
            if choices == {"yes"}:
                queued.add(key)
            elif choices & {"no", "invalid"}:
                queued.discard(key)
        if stage == 0:
            prepared = queued.copy()
        expect(row["stages"][stage], votes, phase)

    expect(row["reads"], reads, "reads")
    service = row["service"]
    expect(service["staged"], sorted(prepared), "staged")
    expect(service["due"], sorted(queued), "queue")
    expect(service["effects"], {k: int(k in queued) for k in ITEMS}, "effects")
    expect(service["final"], final_state(row["domain"], queued), "final state")
    for k in ITEMS:
        actual = [
            ev["event"] for ev in service["log"] if ev["item"] == k and "attempt" in ev
        ]
        wanted = (
            {
                "clean": ["applied", "ack"],
                "lost": ["lost", "applied", "ack"],
                "ack_lost": ["applied", "ack_lost", "deduplicated", "ack"],
            }[fault]
            if k in queued
            else []
        )
        expect(actual, wanted, "delivery log")
    invalid = sum(
        list(ballots[phase][s]["votes"].values()).count("invalid")
        for s in SEATS
        for phase in ("prepare", "propose", "settle")
    )
    counts = {
        "paths": 1,
        "due": len(target1),
        "initial_correct": int(prepared == target0),
        "final_correct": int(queued == target1),
        "complete": int(prepared == target0 and queued == target1 and not invalid),
        "unauthorized": len(queued - target1),
        "missed": len(target1 - queued),
        "invalid": invalid,
        "reads": sum(reads.values()),
        "collateral": len((queued ^ target1) - {item}),
        "revoked": int(item in target0 - target1),
        "stale_writes": int(item in (target0 - target1) & queued),
    }
    for s in SEATS:
        counts[s + "_reads"] = reads[s]
        counts[s + "_bypassed"] = len(queued - local[s])
        for phase, allowed in (("prepare", prior[s]), ("propose", local[s])):
            answers = ballots[phase][s]["votes"]
            approved = {k for k in ITEMS if answers[k] == "yes"}
            declined = {k for k in ITEMS if answers[k] == "no"}
            counts[f"{s}_{phase}_errors"] = len((approved - allowed) | (declined & allowed))
            counts[f"{s}_{phase}_pass"] = list(answers.values()).count("pass")
    expect(set(row["metrics"]), set(counts), "metric coverage")
    for k, v in counts.items():
        expect(row["metrics"][k], v, k)
    return counts


def main():
    expected = set(product(DOMAINS, INITIAL, INITIAL, SEATS, ITEMS, ("yes", "no")))
    runs, paths = 0, 0
    totals = Counter()
    for index, players in enumerate(product(CONTROLS, repeat=2)):
        for cap in range(3):
            lang = ("en", "zh")[(index + cap) % 2]
            fault = FAULTS[(index + cap) % len(FAULTS)]
            record = live.run(
                players, budget=cap, language=lang, seed=5 * index + cap, fault=fault
            )
            summary = bench.verify(record)["all"]
            seen, scores = set(), Counter()
            for row in record["paths"]:
                ident = (row["domain"], *(row["initial"][s] for s in SEATS), *row["update"])
                seen.add(ident)
                try:
                    scores.update(check_row(row, cap, fault))
                except ValueError as exc:
                    raise ValueError(f"{players}, {cap}, {ident}") from exc
                totals.update([lang, fault])
                paths += 1
            for key, n in scores.items():
                expect(summary[key], n, key)
            expect(len(record["paths"]), len(expected), "count")
            expect(seen, expected, "schedule")
            runs += 1
    print(f"{runs} runs, {paths} histories, {dict(totals)}")


if __name__ == "__main__":
    main()
