"""Paired two-layout comparisons for the ledger task."""

from . import ledger
from .data import require
from .diagnostics import _bootstrap

_METRICS = ("binding", "all_eight", "untouched")
_STRATA = ("by_axis", "by_channel", "by_direction")


def _common(left, right):
    # A cell can match its target on both tapes only if both answers agree.
    # Use this intersection only for exact-match scores, never for invalid rates.
    return [
        [x if x is y else None for x, y in zip(a, b, strict=True)]
        for a, b in zip(left, right, strict=True)
    ]


def _rates(score):
    return {
        f"robust_{key}": {**score[key], "rate": score[key]["hits"] / score[key]["n"]}
        for key in _METRICS
    }


def _arm(tapes):
    require(isinstance(tapes, list) and len(tapes) == 2, "Expected two ordered layouts")
    # Validate every cell against the same rules as the original single-layout task.
    layouts = [ledger.score(tape) for tape in tapes]
    for layout in layouts:
        del layout["by_family"]
    common = _common(*tapes)
    robust = ledger.score(common)
    report = {"layouts": layouts, **_rates(robust)}
    for group in _STRATA:
        report[group] = {name: _rates(row) for name, row in robust[group].items()}
    return report, common, robust


def _counts(log, indexed, both, metric):
    n = log[metric]["n"]
    overlap = both[metric]["hits"]
    wins = indexed[metric]["hits"] - overlap
    losses = log[metric]["hits"] - overlap
    return {
        "n": n,
        "indexed_only": wins,
        "log_only": losses,
        "both": overlap,
        "neither": n - wins - losses - overlap,
        "discordant": wins + losses,
        "delta": wins - losses,
        "difference": (wins - losses) / n,
    }


def _difference(log, indexed, both, metric):
    total = _counts(log, indexed, both, metric)
    families = []
    for a, b, c in zip(
        log["by_family"], indexed["by_family"], both["by_family"], strict=True
    ):
        families.append({"family": a["family"], **_counts(a, b, c, metric)})
    require(
        len(families) == 12 and all(row["n"] == 12 for row in families),
        "Expected twelve families with twelve pairs each",
    )
    total["by_family"] = families
    total["bootstrap95"] = _bootstrap([row["delta"] for row in families], total["n"])
    for group in _STRATA:
        total[group] = {
            key: _counts(log[group][key], indexed[group][key], both[group][key], metric)
            for key in log[group]
        }
    return total


def compare(log, indexed):
    """Compare two lists of two 288 x 4 answer tapes in ledger.episodes() order.

    A robust pair must pass the same test under both layouts. Missing answers
    fail the tests that use their cells. The two arms share the same pair IDs.
    Intersect all four tapes to identify pairs passing in both arms. Rates and
    indexed-minus-log differences are fractions. Exact bootstrap percentiles
    resample twelve whole families, retaining all paired outcomes in each.
    """
    left, a, log_scores = _arm(log)
    right, b, indexed_scores = _arm(indexed)
    both = ledger.score(_common(a, b))
    return {
        "log": left,
        "indexed": right,
        "indexed_minus_log": {
            f"robust_{metric}": _difference(log_scores, indexed_scores, both, metric)
            for metric in _METRICS
        },
    }
