"""Matched message scores for two layouts and paired comparisons of two formats."""

import re
from itertools import chain, product

from .data import AXES, require
from .diagnostics import _bootstrap
from .metrics import rate

_TARGETS = {
    ".".join(values): "".join(v[0].upper() for v in values)
    for values in product(*AXES.values())
}
_ANSWER = re.compile(r"[CU?][NL?][AP?]")
_LAYOUTS = range(2)


def _validate(bank, outputs):
    require(isinstance(bank, list) and bank, "Expected a nonempty list of families")
    messages = set()
    seen = set()
    for family in bank:
        require(
            isinstance(family, dict) and family.keys() == _TARGETS.keys(),
            "Every family must contain all eight targets exactly once",
        )
        for message in family.values():
            require(isinstance(message, str) and message.strip(), "Expected message text")
            normalized = " ".join(message.casefold().split())
            require(normalized not in seen, "Repeated message in bank")
            seen.add(normalized)
            messages.add(message)
    require(
        isinstance(outputs, dict) and outputs.keys() == messages,
        "Provide outputs for exactly the original messages",
    )
    for answers in outputs.values():
        require(
            isinstance(answers, list)
            and len(answers) == 2
            and all(isinstance(a, str) and _ANSWER.fullmatch(a) for a in answers),
            "Expected two normalized answers, each matching [CU?][NL?][AP?]",
        )


def _layout(rows):
    """A missing time cannot intrude, but misses a request for immediate contact."""
    return {
        "requests": [a[1:] == t[1:] for t, a in rows],
        "intrusions": [a[1] == "N" for t, a in rows if t[1] == "L"],
        "missed_now": [a[1] != "N" for t, a in rows if t[1] == "N"],
        "invalid": ["?" in a for _, a in rows],
        "tone": [a[0] == t[0] for t, a in rows],
        "exact": [a == t for t, a in rows],
    }


def _family(family, outputs):
    # Canonical target order also aligns the two formats for discordant-pair counts.
    rows = {target: outputs[family[key]] for key, target in _TARGETS.items()}
    flags = {
        "stable": [a == b and "?" not in a for a, b in rows.values()],
        "timing_changed": [{a[1], b[1]} == {"N", "L"} for a, b in rows.values()],
    }
    for i, axis in enumerate(AXES):
        pairs = {}
        for target, answers in rows.items():
            fixed = target[:i] + target[i + 1 :]
            correct = [answer[i] == target[i] for answer in answers]
            pairs.setdefault(fixed, []).append(correct)
        flags[axis + "_pairs"] = [a[0] and b[0] for a, b in pairs.values()]
        flags["robust_" + axis] = [all(a) and all(b) for a, b in pairs.values()]
    layouts = [
        _layout([(target, answers[i]) for target, answers in rows.items()])
        for i in _LAYOUTS
    ]
    return flags, layouts


def _pool(groups):
    return {key: rate(chain.from_iterable(g[key] for g in groups)) for key in groups[0]}


def _summarize(families):
    return {
        **_pool([flags for flags, _ in families]),
        "layouts": [_pool([layouts[i] for _, layouts in families]) for i in _LAYOUTS],
    }


def _evaluate(bank, outputs):
    _validate(bank, outputs)
    families = [_family(family, outputs) for family in bank]
    report = _summarize(families)
    report["by_family"] = [
        {"family": i, **_summarize([family])} for i, family in enumerate(families)
    ]
    return report, [flags for flags, _ in families]


def score(bank, outputs):
    """Score two ordered layouts per message, preserving every denominator.

    Axis scores use only the corresponding character. A question mark invalidates
    that field, the exact match and full stability. Identical valid errors can
    be stable. A timing change requires two distinct valid timing decisions.
    Each robust pair must pass on both layouts, whereas *_pairs uses layout 0.
    """
    return _evaluate(bank, outputs)[0]


def _discordance(joint, factor):
    pairs = list(zip(joint, factor, strict=True))
    return {
        "n": len(pairs),
        "factor_only": pairs.count((False, True)),
        "joint_only": pairs.count((True, False)),
        "both": pairs.count((True, True)),
        "neither": pairs.count((False, False)),
    }


def _difference(joint, factor, metric):
    rows = []
    for i, (a, b) in enumerate(zip(joint, factor, strict=True)):
        counts = _discordance(a[metric], b[metric])
        delta = counts["factor_only"] - counts["joint_only"]
        rows.append({"family": i, **counts, "delta": delta})
    totals = {
        key: sum(r[key] for r in rows)
        for key in ("n", "factor_only", "joint_only", "both", "neither")
    }
    deltas = [r["delta"] for r in rows]
    return {
        **totals,
        "difference": sum(deltas) / totals["n"],
        "bootstrap95": _bootstrap(deltas, totals["n"]),
        "by_family": rows,
    }


def compare(bank, joint, factor):
    """Return both scores and factor minus joint on each robust axis.

    The primary contrast is robust_timing. Within each wording family, all four
    intervention pairs, both layouts and both formats travel together. Exact
    empirical bootstrap percentiles describe sensitivity to resampling families.
    Each family contributes four pairs, so the pooled denominator is fixed.
    """
    first, a = _evaluate(bank, joint)
    second, b = _evaluate(bank, factor)
    return {
        "joint": first,
        "factor": second,
        "factor_minus_joint": {
            name: _difference(a, b, name)
            for name in ("robust_timing", "robust_style", "robust_tone")
        },
    }
