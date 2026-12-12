"""Check a rational rectangle-partition LP dual for the fixed symmetric selector.

This verifier is independent of the numerical search and of the earlier bounds.
See docs/privacy-dual.md for assumptions, proof and price encoding.
"""

import argparse
import base64
import hashlib
import json
import struct
from functools import lru_cache
from itertools import accumulate
from pathlib import Path

PROTOCOL = "pactloop/privacy-dual-1"
TARGET = "fb3f65db4120242c91cc94c2518e3f6327b3993fd47e4f5916fbb5cf037630a3"
LABELS = "abcd-"
PRICE_BITS = 12
LOG_BITS = 40
SCALE = 1 << LOG_BITS


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _digest(value):
    data = json.dumps(value, sort_keys=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


@lru_cache(maxsize=32768)
def _log_interval(n):
    """Enclose SCALE * log2(n) using only nonnegative integer arithmetic."""
    _require(type(n) is int and 1 <= n <= 149**2, "Integer outside the selector domain")
    k = n.bit_length() - 1
    if 1 << k == n:
        return k * SCALE, k * SCALE
    # Maintain outward-rounded bounds on 2^t log2(n) as exponent + log2(mantissa).
    # The mantissas below are 96-bit fixed point. Each step doubles the log.
    precision = 96
    one = 1 << precision
    low = high = n << (precision - k)
    lo = hi = k
    for _ in range(LOG_BITS):
        low = low * low >> precision
        high = (high * high + one - 1) >> precision
        lo *= 2
        hi *= 2
        if low >= 2 * one:
            low //= 2
            lo += 1
        if high >= 2 * one:
            high = (high + 1) // 2
            hi += 1
    return lo, hi + 1


def _threshold(k):
    """Sufficient integer price sum for an area-k rectangle."""
    _, upper = _log_interval(k)
    divisor = 1 << (LOG_BITS - PRICE_BITS)
    return (k * upper + divisor - 1) // divisor


def _indices(bits):
    while bits:
        first = bits & -bits
        yield first.bit_length() - 1
        bits -= first


def _concepts(masks):
    """Close the row neighborhoods under nonempty intersection."""
    seeds = set(masks) - {0}
    found = seeds.copy()
    stack = list(seeds)
    while stack:
        current = stack.pop()
        for mask in seeds:
            child = mask & current
            if child and child not in found:
                found.add(child)
                stack.append(child)
    for cols in sorted(found):
        rows = tuple(i for i, mask in enumerate(masks) if mask & cols == cols)
        yield rows, tuple(_indices(cols))


def _unpack(encoded, n):
    _require(
        isinstance(encoded, str) and len(encoded) == 4 * ((2 * n + 2) // 3),
        "Invalid encoded price count",
    )
    raw = base64.b64decode(encoded, validate=True)
    _require(
        len(raw) == 2 * n and base64.b64encode(raw).decode("ascii") == encoded,
        "Noncanonical price block",
    )
    return struct.unpack(f">{n}H", raw)


def _expand(masks, encoded):
    """Compression affects storage only. Check the full original 149-by-149 cells."""
    groups = {}
    ids = [groups.setdefault(mask, len(groups)) for mask in masks]
    cells = [
        (i, j, (min(ids[i], ids[j]), max(ids[i], ids[j])))
        for i, mask in enumerate(masks)
        for j in _indices(mask)
    ]
    keys = sorted({key for _, _, key in cells})
    prices = dict(zip(keys, _unpack(encoded, len(keys)), strict=True))
    matrix = [[0] * len(masks) for _ in masks]
    for i, j, key in cells:
        matrix[i][j] = prices[key]
    return matrix, len(keys)


def _prefixes(masks, prices, limits):
    """Check every k-cell subset of every maximal rectangle via its cheapest k."""
    rectangles = prefixes = 0
    for rows, cols in _concepts(masks):
        costs = sorted(prices[i][j] for i in rows for j in cols)
        for k, total in enumerate(accumulate(costs), 1):
            if total < limits[k]:
                raise ValueError(f"Dual constraint failed for prefix of size {k}")
        rectangles += 1
        prefixes += len(costs)
    return rectangles, prefixes


def _contribution(masks, prices):
    # The selector is symmetric, so summing row contributions twice counts
    # both observers. Price units upper-bound the log areas of terminal leaves.
    sizes = [mask.bit_count() for mask in masks if mask]
    base = sum(2 * size * _log_interval(size)[0] for size in sizes)
    cost = sum(map(sum, prices))
    return sum(sizes), cost, base - (cost << (LOG_BITS - PRICE_BITS))


def _compute(rows, blocks):
    n = len(rows)
    _require(
        1 <= n <= 149
        and all(isinstance(r, str) and len(r) == n and set(r) <= set(LABELS) for r in rows)
        and all(rows[i][j] == rows[j][i] for i in range(n) for j in range(i)),
        "Expected a symmetric square choice table",
    )
    labels = set("".join(rows))
    _require(isinstance(blocks, dict) and set(blocks) == labels, "Price labels mismatch")
    limits = [0] + [_threshold(k) for k in range(1, n * n + 1)]
    summary = {}
    total = 0
    for label in LABELS:
        if label not in labels:
            continue
        masks = [sum(1 << j for j, c in enumerate(row) if c == label) for row in rows]
        prices, count = _expand(masks, blocks[label])
        rectangles, prefixes = _prefixes(masks, prices, limits)
        cells, cost, units = _contribution(masks, prices)
        total += units
        summary[label] = {
            "cells": cells,
            "prices": count,
            "maximal_rectangles": rectangles,
            "prefixes": prefixes,
            "price_units": cost,
            "lower_bits": (units // cells) / SCALE,
        }
    lower_units = total // (n * n)
    return {
        "by_label": summary,
        "cells": n * n,
        "prices": sum(v["prices"] for v in summary.values()),
        "maximal_rectangles": sum(v["maximal_rectangles"] for v in summary.values()),
        "prefixes": sum(v["prefixes"] for v in summary.values()),
        "price_bits": PRICE_BITS,
        "log_bits": LOG_BITS,
        "prices_sha256": _digest(blocks),
        "lower_units": lower_units,
        "lower_bits": lower_units / SCALE,
    }


def verify(rows, record):
    """Validate the selector, every dual inequality, and all published statistics."""
    _require(isinstance(rows, list) and _digest(rows) == TARGET, "Wrong fixed choice table")
    _require(
        isinstance(record, dict)
        and set(record) == {"protocol", "choice_sha256", "prices", "summary"}
        and record["protocol"] == PROTOCOL
        and record["choice_sha256"] == TARGET,
        "Invalid dual certificate",
    )
    summary = _compute(rows, record["prices"])
    _require(_digest(summary) == _digest(record["summary"]), "Summary differs from proof")
    return summary


def _unique(items):
    obj = dict(items)
    _require(len(obj) == len(items), "Duplicate JSON field")
    return obj


def check(folder, path):
    rows = json.loads((Path(folder) / "choices.json").read_text(encoding="utf-8"))
    record = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique)
    return verify(rows, record)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("certificate", type=Path)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(check(args.folder, args.certificate), indent=2))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
