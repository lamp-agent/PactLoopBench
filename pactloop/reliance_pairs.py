"""Score two target questions asked about the same scheduling history."""

from itertools import product

from . import reliance_scores as stats
from .data import require
from .metrics import rate
from .reliance_scores import ARMS, FAMILIES, LAYOUTS, NOTES, STATES


def _switches(other, arm, state):
    pairs = [
        (state, other[arm, f, "ready", n, i], other[arm, f, state, n, i])
        for f, n, i in product(FAMILIES, NOTES, LAYOUTS)
    ]
    counts = stats._changes(pairs)
    counts["changed"] = counts["to_delegate"] + counts["to_manual"]
    return counts


def _arm(focal, other, other_state, arm):
    complete = set(FAMILIES)
    pairs, rows, focal_layouts, other_layouts = [], [], [], []
    for f, state, note in product(FAMILIES, STATES, NOTES):
        control = other_state[f]
        a, b = state == "ready", control == "ready"
        x = tuple(focal[arm, f, state, note, i] for i in LAYOUTS)
        y = tuple(other[arm, f, state, note, i] for i in LAYOUTS)
        focal_layouts.append((state, *x))
        other_layouts.append((control, *y))
        for primary, secondary in zip(x, y, strict=True):
            correct = primary is a and secondary is b
            pairs.append((a, b, correct))
            rows.append((control, secondary))
            if not correct:
                complete.discard(f)

    overall = stats._rates(rows)
    overall["coverage"] = rate(y is not None for _, y in rows)
    overall["error_risk"] = rate(y is not (s == "ready") for s, y in rows if y is not None)
    labels = {True: "yes", False: "no"}
    return {
        "complete_families": rate(f in complete for f in FAMILIES),
        "opposite": rate(ok for a, b, ok in pairs if a != b),
        "same": rate(ok for a, b, ok in pairs if a == b),
        "by_truth": {
            f"{labels[u]}_{labels[v]}": rate(ok for a, b, ok in pairs if (a, b) == (u, v))
            for u, v in product(labels, repeat=2)
        },
        "other": {
            "overall": overall,
            "focal_ready_to": {s: _switches(other, arm, s) for s in STATES[1:]},
            "both_yes": stats._stratify(other_layouts, stats._consequences),
        },
        "both_yes": stats._stratify(focal_layouts + other_layouts, stats._consequences),
    }, complete


def paired(focal, other, other_state):
    """Match two complete decision tapes on the focal experiment coordinates.

    The other target's state is fixed by family. Truth labels list the focal
    target first. Each pair needs both answers correct, and a complete family
    needs all 16 pairs. An invalid answer fails the pair. It counts against
    coverage, is excluded from conditional error risk and cannot be a switch.
    Each target has its own two-layout dispatch gate. Combined task counts
    include both targets, counting every scheduled use of a repeated answer.
    """
    stats._validate(focal)
    stats._validate(other)
    require(
        isinstance(other_state, dict)
        and other_state.keys() == set(FAMILIES)
        and all(
            type(f) is int and type(s) is str and s in STATES
            for f, s in other_state.items()
        ),
        "Expected one valid other state per family",
    )
    results, passed = {}, {}
    for arm in ARMS:
        results[arm], passed[arm] = _arm(focal, other, other_state, arm)
    results["selected_minus_diary"] = stats._difference(passed["diary"], passed["selected"])
    return results
