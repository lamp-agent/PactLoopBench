"""Exact paired comparisons of bounded counts, keeping each story intact."""

from collections import Counter, defaultdict
from itertools import repeat

from .data import require


def _distribution(draws):
    """Convolve integer multiplicities for independent draws of story deltas."""
    totals = {0: 1}
    for choices in draws:
        updated = defaultdict(int)
        for total, ways in totals.items():
            for delta, count in choices.items():
                updated[total + delta] += ways * count
        totals = updated
    return totals


def _sign_flip(deltas):
    observed = abs(sum(deltas))
    # Zero differences also have two assignments of the sign.
    totals = _distribution(Counter((d, -d)) for d in deltas)
    extreme = sum(ways for value, ways in totals.items() if abs(value) >= observed)
    return extreme / (2 ** len(deltas))


def _bootstrap(deltas, denominator):
    n = len(deltas)
    totals = _distribution(repeat(Counter(deltas), n))
    ordered = sorted(totals.items())

    def quantile(numerator):
        # First sum whose cumulative mass reaches numerator / 40.
        target = numerator * n**n
        cumulative = 0
        for value, ways in ordered:
            cumulative += ways
            if cumulative * 40 >= target:
                return value / denominator
        raise AssertionError("Incomplete story resampling distribution")

    return [quantile(1), quantile(39)]


def compare(shared: list[int], private: list[int], per_story: int = 8) -> dict:
    """Compare private minus shared counts on aligned, equally sized stories.

    Deltas are counts. The difference and percentile interval are proportions.
    The two-sided reference distribution independently swaps the two counts
    within each story. Bootstrap draws resample whole pairs with replacement.
    """
    require(type(per_story) is int and 1 <= per_story <= 16, "Expected 1 to 16 per story")
    require(
        type(shared) is list
        and type(private) is list
        and 1 <= len(shared) == len(private) <= 64,
        "Expected two aligned lists of 1 to 64 stories",
    )
    require(
        all(type(x) is int and 0 <= x <= per_story for x in shared + private),
        "Story counts must be integers between zero and per_story",
    )
    n = len(shared)
    deltas = [b - a for a, b in zip(shared, private, strict=True)]
    denominator = n * per_story
    return {
        "n": n,
        "per_story": per_story,
        "shared": sum(shared),
        "private": sum(private),
        "difference": sum(deltas) / denominator,
        "improved": sum(d > 0 for d in deltas),
        "tied": deltas.count(0),
        "worse": sum(d < 0 for d in deltas),
        "deltas": deltas,
        "exact_two_sided_p": _sign_flip(deltas),
        "bootstrap95": _bootstrap(deltas, denominator),
    }
