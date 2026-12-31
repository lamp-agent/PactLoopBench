"""Attribute each change of outcome to the three personal decisions involved."""

from collections import Counter, defaultdict
from itertools import product

from pactloop.data import require

ITEMS = ("a", "b")
NOTES = [
    tuple(zip(ITEMS, values, strict=True)) for values in product(("no", "yes"), repeat=2)
]
DIRECTIONS = (("left", "right"), ("right", "left"))
KEYS = ("complete", "unauthorized", "missed")


def _account(decisions):
    """Use only the A/B interpretations. Do not call the service or its scorer."""
    c = Counter(
        paths=0,
        recovered=0,
        peer_only=0,
        update_only=0,
        both=0,
        gained=0,
        lost=0,
        unchanged=0,
    )
    for (actor, peer), intake, other, target, value in product(
        DIRECTIONS, NOTES, NOTES, ITEMS, ("no", "yes")
    ):
        c["paths"] += 1
        a = decisions[actor, intake, target]
        b = decisions[peer, other, target]
        u = decisions[actor, ((target, value),), target]
        # Outcome releases A & B & U. Carry releases B & U.
        if a or not (b and u):
            c["unchanged"] += 1
            continue
        grants = dict(other)[target] == "yes"
        update = value == "yes"
        if grants and update:
            c["recovered"] += 1
        elif grants:
            c["update_only"] += 1
        elif update:
            c["peer_only"] += 1
        else:
            c["both"] += 1
        # A correct initial queue also settles the unaffected item correctly.
        initially_correct = all(
            (decisions[actor, intake, k] and decisions[peer, other, k])
            == (dict(intake)[k] == dict(other)[k] == "yes")
            for k in ITEMS
        )
        if initially_correct:
            c["gained" if grants and update else "lost"] += 1
    return c


def _contrast(counts):
    before, after = counts["outcome"], counts["carry"]
    diff = {key: after[key] - before[key] for key in KEYS}
    require(
        before["initial_correct"] == after["initial_correct"]
        and before["collateral"] == after["collateral"]
        and before["paired_pass"] == 0
        and diff["unauthorized"] >= 0 >= diff["missed"]
        and -diff["unauthorized"] <= diff["complete"] <= -diff["missed"],
        "Contradiction in reuse of the joint queue",
    )
    return diff


def check(counts, attribution):
    changes = _contrast(counts)
    extra = sum(attribution[k] for k in ("peer_only", "update_only", "both"))
    require(
        attribution["paths"] == counts["carry"]["paths"]
        and extra == changes["unauthorized"]
        and attribution["recovered"] == -changes["missed"]
        and attribution["gained"] - attribution["lost"] == changes["complete"]
        and attribution["unchanged"] + attribution["recovered"] + extra
        == attribution["paths"],
        "Direct accounting disagrees with the simulated service",
    )
    return changes


def details(jobs, letters, report):
    """Break down a public packet by writer, language and semantic A/B reversal."""
    readings = defaultdict(dict)
    for qid, ((writer, lang, domain), seed, layout, seat, events, target) in jobs.items():
        require(seed == 42 and letters[qid] in ("A", "B"), "Need the fixed valid A/B tape")
        group = readings[f"{writer}/{lang}", domain, layout]
        group[seat, events, target] = letters[qid] == "AB"[layout]
    totals = defaultdict(Counter)
    flips = Counter()
    for (key, domain, layout), votes in readings.items():
        require(len(votes) == 24, "Missing local decision")
        totals[key, str(layout)].update(_account(votes))
        if layout == 0:
            other = readings[key, domain, 1]
            require(votes.keys() == other.keys(), "Incomplete layout")
            flips[key] += sum(votes[k] != other[k] for k in votes)
    result = {}
    for key, counts in report["public_sets"].items():
        aggregate = Counter()
        layouts = {}
        for layout in ("0", "1"):
            numbers = totals[key, layout]
            require(numbers["paths"] == 384, "Incomplete layout service grid")
            aggregate.update(numbers)
            layouts[layout] = dict(numbers)
        check(counts, aggregate)
        result[key] = {"opposite_valid": flips[key], "layouts": layouts}
    for layout, block in report["by_layout"].items():
        combined = Counter()
        for key in result:
            combined.update(totals[key, layout])
        check(block, combined)
    require(
        report["layout_sensitivity"]
        == {
            "pairs": 72 * len(result),
            "opposite_valid": sum(flips.values()),
            "with_invalid": 0,
        },
        "Layout counts differ",
    )
    return result
