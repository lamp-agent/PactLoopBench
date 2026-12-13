"""Integer upper certificate for safe retention of eight bits in 16 states.

See docs/safe-bound.md for the double counting and projection arguments.
All histograms are indexed by mask cardinality, starting at zero.
"""

from functools import cache
from itertools import combinations_with_replacement, product
from math import comb


def _degrees(n, counts):
    """Incidences of one bit with at least average degree in the smallest masks."""
    first = next(k for k, a in enumerate(counts) if a)
    ranges = []
    for k, a in enumerate(counts):
        low = max(0, a - comb(n - 1, k))
        if k == first:
            low = max(low, (k * a + n - 1) // n)
        high = min(a, comb(n - 1, k - 1)) if k else 0
        ranges.append(range(low, high + 1))
    return product(*ranges)


def _split(counts, incident):
    """Condition the input on a bit. Remove it from every surviving mask."""
    absent = tuple(a - b for a, b in zip(counts, incident, strict=True))
    present = tuple(a + b for a, b in zip(absent[:-1], incident[1:], strict=True))
    return absent, present


@cache
def _cover(n, j, counts):
    """Bound covered j-subsets of n bits, given counts of masks of sizes 0..j."""
    if j > n or not any(counts):
        return 0
    if counts[0]:
        return comb(n, j)
    if j == n:
        return 1
    # Projections may coincide. Give them as many distinct masks as possible.
    counts = tuple(min(a, comb(n, k)) for k, a in enumerate(counts))
    if counts[1]:
        # Every input meeting a singleton is covered. The remaining bits
        # can use at most the original counts of larger masks.
        r = n - counts[1]
        return comb(n, j) - comb(r, j) + _cover(r, j, (0, 0) + counts[2:])
    cap = min(comb(n, j), sum(a * comb(n - k, j - k) for k, a in enumerate(counts)))
    if j <= 2:
        return cap
    best = 0
    for incident in _degrees(n, counts):
        absent, present = _split(counts, incident)
        value = _cover(n - 1, j, absent) + _cover(n - 1, j - 1, present)
        best = max(best, value)
        if best >= cap:
            return cap
    return best


@cache
def _total(n, counts):
    return sum(_cover(n, j, counts[: j + 1]) for j in range(n + 1))


def _layers(counts):
    """At reward threshold t only masks of original size >= t can contribute."""
    for t in range(1, 9):
        yield (0,) * t + counts[t:]


def _single(counts, degree):
    return sum(
        _total(7, branch)
        for masks, hits in zip(_layers(counts), _layers(degree), strict=True)
        for branch in _split(masks, hits)
    )


def _overlaps(counts, left, right):
    """Possible counts of masks containing both distinguished bits."""
    ranges = []
    for k, (a, b, c) in enumerate(zip(counts, left, right, strict=True)):
        one = comb(6, k - 1) if k else 0
        both = comb(6, k - 2) if k >= 2 else 0
        low = max(0, b + c - a, b - one, c - one)
        high = min(b, c, both, comb(6, k) + b + c - a)
        ranges.append(range(low, high + 1))
    return product(*ranges)


def _pair(counts, left, right, overlap):
    value = 0
    for masks, b, c, h in zip(
        _layers(counts), _layers(left), _layers(right), _layers(overlap), strict=True
    ):
        # Split the right-bit incidences as well as the masks on the left bit.
        branches = _split(masks, b)
        degrees = _split(c, h)
        for branch, degree in zip(branches, degrees, strict=True):
            value += sum(_total(6, part) for part in _split(branch, degree))
    return value


def _union_bound(counts):
    value = 0
    for j in range(1, 9):
        hits = 0
        for t in range(j, 0, -1):
            hits += counts[t] * comb(8 - t, j - t)
            value += min(comb(8, j), hits)
    return value


def _update(best, counts):
    # We maximize upper bounds. Skip only cases already bounded by best.
    if _union_bound(counts) <= best:
        return best
    whole = sum(_total(8, masks) for masks in _layers(counts))
    if whole <= best:
        return best
    options = []
    for degree in _degrees(8, counts):
        value = min(whole, _single(counts, degree))
        if value > best:
            options.append((value, degree))
    if counts[1] < 2:
        return max((value for value, _ in options), default=best)
    # Two distinct singleton bits can have identical degree vectors.
    for (u, b), (v, c) in combinations_with_replacement(sorted(options, reverse=True), 2):
        ceiling = min(u, v)
        if ceiling <= best:
            continue
        for overlap in _overlaps(counts, b, c):
            best = max(best, min(ceiling, _pair(counts, b, c, overlap)))
            if best >= ceiling:
                break
    return best


@cache
def safe_bound():
    """Certify an upper bound on total safe grants over the 256 input masks."""
    best = 0
    for sizes in combinations_with_replacement(range(1, 9), 15):
        counts = tuple(sizes.count(k) for k in range(9))
        if all(v <= comb(8, k) for k, v in enumerate(counts)):
            best = _update(best, counts)
    _cover.cache_clear()
    _total.cache_clear()
    return best


if __name__ == "__main__":
    print(safe_bound())
