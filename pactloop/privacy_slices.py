"""Verify a rectangle-partition dual by bounding each subrectangle shape.

Uses the fixed selector, price encoding and integer arithmetic of privacy_dual.
See docs/privacy-slices.md for the two slice bounds and the pruning argument.
"""

import argparse
import json
from itertools import accumulate
from pathlib import Path

from . import privacy_dual as dual

PROTOCOL = "pactloop/privacy-slices-1"


def _slices(lines):
    """For every width, return line minima and their cheapest-prefix sums."""
    prefixes = [accumulate(sorted(line)) for line in lines]
    return [
        (costs, tuple(accumulate(sorted(costs)))) for costs in zip(*prefixes, strict=True)
    ]


def _pruned(lines, costs, sums, h, w, limit):
    """Can we rule out all h-by-w violations after discarding costly lines?"""
    # In a violation, any chosen line plus the other h-1 lines costs < limit.
    # The latter cost at least the cheapest h-1 minima, even with ties.
    other = sums[h - 2] if h > 1 else 0
    eligible = [
        line for line, cost in zip(lines, costs, strict=True) if cost + other < limit
    ]
    if len(eligible) < h:
        return True
    if len(eligible) == len(lines):
        return False  # The unrestricted opposite direction has already failed.
    opposite = (sum(sorted(col)[:h]) for col in zip(*eligible, strict=True))
    return sum(sorted(opposite)[:w]) >= limit


def _check_shapes(rows, limits):
    """Prove the dual inequalities for all subrectangles of one price matrix."""
    cols = tuple(zip(*rows, strict=True))
    by_width = _slices(rows)
    by_height = _slices(cols)
    pruned = 0
    for w, (row_minima, row_sums) in enumerate(by_width, 1):
        for h, (col_minima, col_sums) in enumerate(by_height, 1):
            limit = limits[h * w]
            if row_sums[h - 1] >= limit or col_sums[w - 1] >= limit:
                continue
            if not (
                _pruned(rows, row_minima, row_sums, h, w, limit)
                or _pruned(cols, col_minima, col_sums, w, h, limit)
            ):
                raise ValueError(f"Unproven dual constraint for shape {h} x {w}")
            pruned += 1
    return pruned


def _check_label(masks, prices, limits):
    """Count all shapes, evaluating transposed maximal rectangles only once."""
    rectangles = shapes = evaluated = pruned = 0
    for left, right in dual._concepts(masks):
        rectangles += 1
        area = len(left) * len(right)
        shapes += area
        # Symmetric labels and prices guarantee a partner with the same
        # bounds and h,w swapped. A self-transpose rectangle occurs once.
        if left > right:
            continue
        evaluated += area
        block = [[prices[i][j] for j in right] for i in left]
        pruned += _check_shapes(block, limits) * (1 if left == right else 2)
    return {
        "maximal_rectangles": rectangles,
        "shapes": shapes,
        "shapes_evaluated": evaluated,
        "shapes_requiring_pruning": pruned,
    }


def _compute(rows, blocks):
    n = len(rows)
    dual._require(
        1 <= n <= 149
        and all(
            isinstance(r, str) and len(r) == n and set(r) <= set(dual.LABELS) for r in rows
        )
        and all(rows[i][j] == rows[j][i] for i in range(n) for j in range(i)),
        "Expected a symmetric square choice table",
    )
    labels = set("".join(rows))
    dual._require(
        isinstance(blocks, dict) and set(blocks) == labels, "Price labels mismatch"
    )
    limits = [0] + [dual._threshold(k) for k in range(1, n * n + 1)]
    summary = {}
    total = 0
    for label in dual.LABELS:
        if label not in labels:
            continue
        masks = [sum(1 << j for j, c in enumerate(row) if c == label) for row in rows]
        prices, count = dual._expand(masks, blocks[label])
        cells, cost, units = dual._contribution(masks, prices)
        total += units
        summary[label] = {
            "cells": cells,
            "prices": count,
            **_check_label(masks, prices, limits),
            "price_units": cost,
            "lower_bits": (units // cells) / dual.SCALE,
        }
    lower_units = total // (n * n)
    return {
        "by_label": summary,
        "cells": n * n,
        **{
            key: sum(v[key] for v in summary.values())
            for key in (
                "prices",
                "maximal_rectangles",
                "shapes",
                "shapes_evaluated",
                "shapes_requiring_pruning",
            )
        },
        "price_bits": dual.PRICE_BITS,
        "log_bits": dual.LOG_BITS,
        "prices_sha256": dual._digest(blocks),
        "lower_units": lower_units,
        "lower_bits": lower_units / dual.SCALE,
    }


def verify(rows, record):
    """Check the selector, every shape constraint and all reported statistics."""
    dual._require(
        isinstance(rows, list) and dual._digest(rows) == dual.TARGET,
        "Wrong fixed choice table",
    )
    dual._require(
        isinstance(record, dict)
        and set(record) == {"protocol", "choice_sha256", "prices", "summary"}
        and record["protocol"] == PROTOCOL
        and record["choice_sha256"] == dual.TARGET,
        "Invalid slice certificate",
    )
    summary = _compute(rows, record["prices"])
    dual._require(
        dual._digest(summary) == dual._digest(record["summary"]),
        "Summary differs from proof",
    )
    return summary


def check(folder, path):
    rows = json.loads((Path(folder) / "choices.json").read_text(encoding="utf-8"))
    record = json.loads(
        Path(path).read_text(encoding="utf-8"), object_pairs_hook=dual._unique
    )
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
