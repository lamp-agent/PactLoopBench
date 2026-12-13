"""Repeated observation of one fixed synthetic ordinal type.

Rows are possible observer inputs and columns are hidden peer types. A cell
contains the public result or transcript for one deterministic session.
"""

from collections import Counter
from functools import lru_cache
from itertools import combinations_with_replacement, permutations
from math import log2

from . import ordinal
from .data import IDS, require

PROTOCOL = "pactloop/repeated-privacy-1"


def _partition(row):
    groups = {}
    for i, signal in enumerate(row):
        groups[signal] = groups.get(signal, 0) | (1 << i)
    return groups


def _curve(partitions, n, sessions):
    """Separate adaptive optima, plus an independent uniform input reference.

    Candidate sets are bit masks. Each state returns the minimum product of
    leaf sizes raised to their sizes, the maximum singleton count, and two
    totals over all uniform query sequences. Fixed-point logs are used for
    the uniform reference. Rounding never affects the adaptive search.
    """
    m = len(partitions)
    mass = [k**k for k in range(n + 1)]
    scale = 1 << 44
    logs = [0] + [k * round(log2(k) * scale) for k in range(1, n + 1)]

    @lru_cache(maxsize=160000)
    def solve(possible, remaining):
        size = possible.bit_count()
        if size == 1:
            # Every suffix of random inputs preserves this singleton.
            return 1, 1, m**remaining, 0
        least, most = mass[size], 0
        hits = uncertainty = 0
        for partition in partitions:
            product, singles = 1, 0
            for bucket in partition:
                child = bucket & possible
                if not child:
                    continue
                if remaining == 1:
                    k = child.bit_count()
                    product *= mass[k]
                    if k == 1:
                        singles += 1
                        hits += 1
                    uncertainty += logs[k]
                else:
                    score, count, random_hits, random_log = solve(child, remaining - 1)
                    product *= score
                    singles += count
                    hits += random_hits
                    uncertainty += random_log
            if product < least:
                least = product
            if singles > most:
                most = singles
        return least, most, hits, uncertainty

    curve = []
    for h in range(1, sessions + 1):
        score, identified, hits, uncertainty = solve((1 << n) - 1, h)
        total = n * m**h
        curve.append(
            {
                "sessions": h,
                "adaptive_max_identified": identified,
                "adaptive_min_remaining_bits": round(log2(score) / n, 10),
                "uniform_identified": {"hits": hits, "n": total},
                "uniform_remaining_bits": round(uncertainty / (total * scale), 10),
            }
        )
    solve.cache_clear()
    return curve


def _fixed_two(rows):
    """Best pair of observer inputs selected before seeing either response."""
    best = -1
    for i, j in combinations_with_replacement(range(len(rows)), 2):
        counts = Counter(zip(rows[i], rows[j], strict=True))
        hits = sum(count == 1 for count in counts.values())
        if hits > best:
            best, inputs = hits, [i, j]
    return {"max_identified": best, "inputs": inputs}


def _depth(parts, n):
    """Find a shallowest decision tree with singleton leaves for all types."""
    width = max(map(len, parts))

    @lru_cache(maxsize=160000)
    def choose(state, remaining):
        size = state.bit_count()
        if size > width**remaining or remaining < 1:
            return None
        # A branch with k sessions left has at most width**k leaves.
        # A query that never splits this state can be skipped entirely.
        capacity = width ** (remaining - 1)
        candidates = []
        for q, partition in enumerate(parts):
            children = []
            for bucket in partition.values():
                child = bucket & state
                if child == state or child.bit_count() > capacity:
                    break
                if child.bit_count() > 1:
                    children.append(child)
            else:
                if not children:
                    return q
                children.sort(key=int.bit_count, reverse=True)
                candidates.append((children[0].bit_count(), q, children))
        for _, q, children in sorted(candidates):
            if all(choose(child, remaining - 1) is not None for child in children):
                return q
        return None

    def tree(state, h):
        q = choose(state, h)
        branches = {}
        for signal, bucket in parts[q].items():
            child = state & bucket
            if child.bit_count() > 1:
                branches[signal] = tree(child, h - 1)
        return {"input": q, "continue": branches}

    # All columns are distinct, so every non-singleton admits a strict split.
    root = (1 << n) - 1
    depth = next(h for h in range(1, n) if choose(root, h) is not None)
    witness = tree(root, depth)
    choose.cache_clear()
    return {"sessions": depth, "tree": witness}


def verify_tree(rows, witness):
    """Replay the stored policy using ordinary sets, independently of the solver."""
    require(
        isinstance(witness, dict) and set(witness) == {"sessions", "tree"}, "Bad witness"
    )
    depth = witness["sessions"]
    require(type(depth) is int and 0 < depth < len(rows[0]), "Bad session count")

    def walk(node, possible, remaining):
        require(remaining > 0, "Identification exceeded the session budget")
        require(isinstance(node, dict) and set(node) == {"input", "continue"}, "Bad node")
        q = node["input"]
        branches = node["continue"]
        require(type(q) is int and 0 <= q < len(rows), "Invalid observer input")
        groups = {}
        for i in possible:
            groups.setdefault(rows[q][i], []).append(i)
        active = {s for s, candidates in groups.items() if len(candidates) > 1}
        require(isinstance(branches, dict) and set(branches) == active, "Wrong branches")
        return 1 + max(
            (walk(branches[s], groups[s], remaining - 1) for s in active), default=0
        )

    actual = walk(witness["tree"], range(len(rows[0])), depth)
    require(actual == depth, "Witness does not attain the stated depth")
    return actual


def audit(rows, sessions=4):
    """Compute exact identification counts for a finite observation matrix."""
    require(rows and len(rows[0]) > 1, "Need at least two hidden types")
    n = len(rows[0])
    require(
        all(len(row) == n and all(isinstance(s, str) and s for s in row) for row in rows),
        "Expected a rectangular matrix of nonempty signals",
    )
    require(type(sessions) is int and 1 <= sessions <= 4, "Expected one to four sessions")
    parts = [_partition(row) for row in rows]
    signatures = Counter(zip(*rows, strict=True))
    curve = _curve([tuple(group.values()) for group in parts], n, sessions)
    witness = None
    if len(signatures) == n:
        witness = _depth(parts, n)
        depth = verify_tree(rows, witness)
        for point in curve:
            require(
                (point["adaptive_max_identified"] == n) == (point["sessions"] >= depth),
                "Identification and depth calculations disagree",
            )
    return {
        "curve": curve,
        "fixed_two": _fixed_two(rows),
        "eventual_identified": sum(v == 1 for v in signatures.values()),
        "identify_all": witness,
    }


def permission_control(rows):
    """Only change the permitted subset under each fixed strict preference order."""
    types = ordinal.profiles()
    require(
        len(rows) == len(types) and all(len(row) == len(types) for row in rows),
        "Expected a square table over the ordinal domain",
    )
    by_order = []
    for order in permutations(range(1, len(IDS) + 1)):
        inputs = [
            i
            for i, profile in enumerate(types)
            if ordinal.dense(
                tuple(v if x else 0 for x, v in zip(profile, order, strict=True))
            )
            == profile
        ]
        require(len(inputs) == 2 ** len(IDS) - 1, "Missing a permission subset")
        restricted = [rows[i] for i in inputs]
        counts = Counter(zip(*restricted, strict=True))
        parts = [tuple(_partition(row).values()) for row in restricted]
        last = _curve(parts, len(types), 4)[-1]
        by_order.append(
            {
                "ranks": list(order),
                "adaptive_four": last["adaptive_max_identified"],
                "all_masks": sum(count == 1 for count in counts.values()),
            }
        )
    return by_order
