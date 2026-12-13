"""Read exact user permissions in a chosen order. Model votes only suggest who goes first."""

from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
from typing import NamedTuple

from . import consent
from .data import require

ORDER = ("owner", "recipient")


class Event(NamedTuple):
    story: str
    signature: str
    owner: int
    recipient: int


def events(tape):
    """One independent decision using both layouts, private views only."""
    consent.validate(tape)
    rows = []
    for story, a, b, mood in product(consent.IDS, (0, 1), (0, 1), (0, 1)):
        votes = "".join(
            {True: "1", False: "0", None: "?"}[
                tape["private", story, a, b, mood, layout, role]
            ]
            for role in ORDER
            for layout in (0, 1)
        )
        rows.append(Event(story, votes, a, b))
    return rows


def decide(first, read):
    """Query a trusted local decision. On refusal the other record stays sealed."""
    require(first in ORDER, "Unknown role")
    for seat in (first, ORDER[1 - ORDER.index(first)]):
        value = read(seat)
        require(type(value) is bool, "Expected an exact current permission")
        if not value:
            return False
    return True


def _validate(row):
    require(
        isinstance(row, Event)
        and type(row.story) is str
        and type(row.signature) is str
        and len(row.signature) == 4
        and set(row.signature) <= set("01?")
        and type(row.owner) is int
        and type(row.recipient) is int
        and row.owner in (0, 1)
        and row.recipient in (0, 1),
        "Invalid decision",
    )


def replay(rows, choose):
    counts = Counter(owner=0, recipient=0, sent=0, total=0)
    for row in rows:
        _validate(row)

        def lookup(seat, event=row):
            counts[seat] += 1
            return bool(event.owner if seat == "owner" else event.recipient)

        first = choose(row.signature)
        send = decide(first, lookup)
        require(send == bool(row.owner and row.recipient), "Wrong routing decision")
        counts["sent"] += send
    counts["total"] = counts["owner"] + counts["recipient"]
    return dict(counts)


def groups(rows):
    result = defaultdict(Counter)
    for row in rows:
        _validate(row)
        result[row.signature][f"{row.owner}{row.recipient}"] += 1
    return {k: [v[x] for x in ("00", "01", "10", "11")] for k, v in sorted(result.items())}


def frontier(rows):
    """All nondominated pairs of read counts using one order per signature.

    Each extra signature contributes either (n, n10+n11) or (n01+n11, n).
    For a fixed sender count keep the lowest recipient count and its policy.
    """
    rows = list(rows)
    buckets = groups(rows)
    states = {0: (0, "")}
    for sizes in buckets.values():
        _, n01, n10, n11 = sizes
        n = sum(sizes)
        next_states = {}
        for ca, (cb, policy) in states.items():
            for a, b, p in ((n, n10 + n11, "O"), (n01 + n11, n, "R")):
                option = cb + b, policy + p
                if ca + a not in next_states or option < next_states[ca + a]:
                    next_states[ca + a] = option
        states = next_states
    points = []
    lowest = len(rows) + 1
    for a, (b, policy) in sorted(states.items()):
        if b < lowest:
            points.append([a, b, policy])
            lowest = b
    cheapest = min(points, key=lambda pair: (sum(pair[:2]), max(pair[:2]), pair))
    fairest = min(points, key=lambda pair: (max(pair[:2]), sum(pair[:2]), pair))
    for a, b, policy in (cheapest, fairest):
        route = dict(zip(buckets, policy, strict=True))
        observed = replay(rows, lambda key, picks=route: ORDER[int(picks[key] == "R")])
        require((a, b) == (observed["owner"], observed["recipient"]), "Policy mismatch")
    lower = len(rows) + sum(c[3] + min(c[1], c[2]) for c in buckets.values())
    require(sum(cheapest[:2]) == lower, "Disagreement counts disagree with frontier")
    return {
        "signature_counts": buckets,
        "points": points,
        "min_total": cheapest,
        "min_max": fairest,
    }


def fewer_yes(key):
    """Ask the side with fewer positive votes first. Ties go to the sender."""
    return ORDER[int(key[2:].count("1") < key[:2].count("1"))]


def balanced_mix(points):
    """Minimize the larger expected seat burden over randomized policy mixtures."""
    require(bool(points), "No feasible policies")
    # The lower convex envelope drops unsupported and collinear inner points.
    hull = []
    for i, (x, y, _) in enumerate(points):
        while len(hull) >= 2:
            a, b, _ = points[hull[-2]]
            c, d, _ = points[hull[-1]]
            if (c - a) * (y - d) > (d - b) * (x - c):
                break
            hull.pop()
        hull.append(i)
    candidates = []
    for i in hull:
        a, b, _ = points[i]
        candidates.append((max(a, b), a + b, i, i, Fraction(1), Fraction(a), Fraction(b)))
    for i, j in zip(hull, hull[1:], strict=False):
        a, b, _ = points[i]
        c, d, _ = points[j]
        if a < b and c > d:
            weight = Fraction(c - d, (b - a) + (c - d))
            x = weight * a + (1 - weight) * c
            y = weight * b + (1 - weight) * d
            require(x == y, "Unbalanced intersection")
            candidates.append((x, x + y, i, j, weight, x, y))
    _, _, i, j, weight, x, y = min(candidates)
    return {
        "policies": [i, j],
        "first_probability": [weight.numerator, weight.denominator],
        "expected_owner": [x.numerator, x.denominator],
        "expected_recipient": [y.numerator, y.denominator],
    }


def fit(rows):
    """Choose a first reader using labels only in the training blocks."""
    policy = {}
    for key, (_, n01, n10, _) in groups(rows).items():
        if n01 != n10:
            policy[key] = ORDER[int(n10 > n01)]
    return lambda key: policy.get(key, fewer_yes(key))


def study(tape):
    rows = events(tape)
    blocks = {}
    total = Counter()
    for block in consent.BLOCKS:
        held = [r for r in rows if r.story.startswith(block)]
        training = [r for r in rows if not r.story.startswith(block)]
        require(len(held) == 64 and len(training) == 192, "Bad training fold")
        perf = replay(held, fit(training))
        blocks[block] = perf
        total.update(perf)
    exact = frontier(rows)
    return {
        "always_owner": replay(rows, lambda k: "owner"),
        "always_recipient": replay(rows, lambda k: "recipient"),
        "fewer_yes": replay(rows, fewer_yes),
        "held_block": dict(total),
        "by_block": blocks,
        "retrospective": exact,
        "balanced_mix": balanced_mix(exact["points"]),
    }
