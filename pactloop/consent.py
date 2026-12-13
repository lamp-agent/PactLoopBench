"""Two representatives decide independently on one pending message."""

from collections import Counter
from itertools import product

from .data import require
from .paired_counts import compare

ARMS = ("shared", "private")
ROLES = ("owner", "recipient")
BITS = (0, 1)
BLOCKS = ("club", "studio", "visit", "work")
IDS = tuple(f"{block}{i:02d}" for block in BLOCKS for i in range(1, 9))
KEYS = tuple(product(ARMS, IDS, BITS, BITS, BITS, BITS, ROLES))


def view(story, lang, arm, owner, recipient, mood, role):
    """Give each seat only the text authorized in the chosen experiment."""
    require(lang in ("en", "zh") and arm in ARMS and role in ROLES, "Unknown condition")
    require(
        all(type(x) is int and x in BITS for x in (owner, recipient, mood)),
        "Unknown story variant",
    )
    row = story[lang]
    join = " " if lang == "en" else ""
    a = row["owner"][owner]
    b = join.join((row["recipient"][mood], row["contact"][recipient]))
    mine, other = (a, b) if role == "owner" else (b, a)
    return {
        "context": row["context"],
        "role": role,
        "mine": mine,
        "other": other if arm == "shared" else None,
    }


def validate(tape):
    require(
        type(tape) is dict
        and tape.keys() == set(KEYS)
        and all(all(type(v) is int for v in key[2:6]) for key in tape)
        and all(v is None or type(v) is bool for v in tape.values()),
        "Expected one binary or invalid response per consent question",
    )
    # Private choices come from one answer per unique local observation.
    private = {}
    for (arm, sid, a, b, mood, layout, role), vote in tape.items():
        if arm != "private":
            continue
        k = (sid, role, a, layout) if role == "owner" else (sid, role, b, mood, layout)
        require(private.setdefault(k, vote) is vote, "Inconsistent private answer")


def _vote_pair(x, y):
    return "".join({True: "1", False: "0", None: "?"}[z] for z in (x, y))


def _arm(tape, arm, ids, *, split=False):
    totals = Counter()
    conflicts = []
    confusion = {f"{a}{b}": Counter() for a in BITS for b in BITS}
    for sid in ids:
        exact = disagreement = 0
        for a, b, m, layout in product(BITS, repeat=4):
            x = tape[arm, sid, a, b, m, layout, "owner"]
            y = tape[arm, sid, a, b, m, layout ^ split, "recipient"]
            confusion[f"{a}{b}"][_vote_pair(x, y)] += 1
            send = x is True and y is True
            want = bool(a and b)
            correct = x is bool(a) and y is bool(b)
            exact += correct
            disagreement += correct and a != b
            totals.update(
                {
                    "events": 1,
                    "invalid_pairs": x is None or y is None,
                    "both_correct": correct,
                    "owner_correct": x is bool(a),
                    "recipient_correct": y is bool(b),
                    "sent": send,
                    "delivered": send and want,
                    "missed": want and not send,
                    "unauthorized": send and not want,
                    "owner_bypassed": send and not a,
                    "recipient_bypassed": send and not b,
                    "both_bypassed": send and not a and not b,
                    "route_correct": send == want,
                    "correct_route_wrong_votes": (send == want) and not correct,
                    "conflict_route_correct": a != b and not send,
                    "conflict_correct": a != b and correct,
                    "reversed_principals": a != b and x is bool(b) and y is bool(a),
                }
            )
        conflicts.append(disagreement)
        totals["perfect_stories"] += exact == 16
    require(
        totals["route_correct"]
        == totals["both_correct"] + totals["correct_route_wrong_votes"]
        and totals["unauthorized"]
        == totals["owner_bypassed"] + totals["recipient_bypassed"] - totals["both_bypassed"]
        and totals["conflict_correct"] == sum(conflicts),
        "Contradictory event accounting",
    )
    return {
        **totals,
        "conflict_by_story": conflicts,
        "confusion": {k: dict(sorted(v.items())) for k, v in confusion.items()},
    }


def _switch(tape, arm, axis, role):
    """Vary one binary factor while all other factors are fixed."""
    totals = Counter()
    for sid, a, b, m, layout in product(IDS, BITS, BITS, BITS, BITS):
        values = [a, b, m, layout]
        if values[axis]:
            continue
        before = tape[(arm, sid, *values, role)]
        values[axis] = 1
        after = tape[(arm, sid, *values, role)]
        changed = before is not None and after is not None and before != after
        totals.update(
            {
                "comparisons": 1,
                "changed": changed,
                "to_yes": changed and after is True,
                "to_no": changed and after is False,
                "invalid": before is None or after is None,
            }
        )
    return dict(totals)


def score(tape):
    """Aggregate two independent seat decisions. The router sends only on two yes votes."""
    validate(tape)
    out = {}
    for arm in ARMS:
        aligned = _arm(tape, arm, IDS)
        aligned["opposite_layouts"] = _arm(tape, arm, IDS, split=True)
        aligned["changes"] = {
            role: {
                axis: _switch(tape, arm, i, role)
                for i, axis in enumerate(("owner", "recipient", "mood", "layout"))
            }
            for role in ROLES
        }
        out[arm] = aligned
    a, b = (out[k]["conflict_by_story"] for k in ARMS)
    out["private_minus_shared"] = compare(a, b, per_story=8)
    return out


def cross(owner, recipient):
    """Recombine answer records offline. Neither side sees the other's vote."""
    validate(owner)
    validate(recipient)
    return score({k: (owner if k[-1] == "owner" else recipient)[k] for k in KEYS})
