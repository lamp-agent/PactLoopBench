"""Lower bounds on total extra disclosure for a fixed public outcome table.

With independent uniform types, a deterministic local transcript partitions the
table into monochromatic rectangles. At a cell with r equal outcomes in its row
and c in its column, a transcript rectangle of area a leaks log2(r*c/a) bits
beyond the outcome, summed across the two observers. The maximal rectangle of
that color containing the cell gives an upper bound on a.

A second bound uses positive cell weights. If every maximal rectangle carries
at most unit mass then so does every transcript rectangle. By AM-GM its mean
log2(weight) is at most -log2(a). Thus the table-wide mean of log2(r*c*weight)
is a lower bound too. This inequality is averaged, not pointwise. We certify
the weights using integers. Neither construction claims an attainable minimum.
"""

import argparse
import json
from collections import Counter
from itertools import chain
from math import fsum, isqrt, log2
from operator import itemgetter
from pathlib import Path

from . import certificate, disclosure
from .data import digest, require

PROTOCOL = "pactloop/privacy-bound-1"
MASS = 1 << 48
STEPS = 8
FRACTION_BITS = 40


def _indices(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask -= bit


def _rectangles(rows, label):
    """All nonempty maximal rectangles, via distinct intersections of row masks.

    Every intersection is closed by including every row containing it. Conversely
    every maximal rectangle's columns are the intersection of its rows. There
    may be exponentially many intersections for arbitrary input tables.
    """
    masks = [sum(1 << j for j, c in enumerate(row) if c == label) for row in rows]
    columns = set()
    for mask in sorted(set(masks)):
        if mask:
            columns |= {mask & prev for prev in columns}
            columns.add(mask)
    columns.discard(0)
    return [
        (
            mask,
            tuple(i for i, m in enumerate(masks) if m & mask == mask),
            tuple(_indices(mask)),
        )
        for mask in sorted(columns)
    ]


def _max_cover(rectangles, scores, out):
    """Write the largest score covering each cell, visiting it only once."""
    done = [0] * len(out)
    for score, (mask, rs, _) in sorted(zip(scores, rectangles, strict=True), reverse=True):
        for i in rs:
            for j in _indices(mask & ~done[i]):
                out[i][j] = score
            done[i] |= mask


def _mass(rectangle, weights):
    _, rs, cs = rectangle
    select = itemgetter(*cs)
    if len(cs) == 1:
        return sum(select(weights[i]) for i in rs)
    return sum(sum(select(weights[i])) for i in rs)


def _weights(rectangles, cells, weights):
    # Start lower on cells shared by many constraints. This initialization is
    # only a heuristic. The exact final check is independent of its quality.
    for _, rs, cs in rectangles:
        for i in rs:
            line = weights[i]
            for j in cs:
                line[j] += 1
    for i, j in cells:
        weights[i][j] = isqrt(MASS * MASS // weights[i][j])

    # In rectangle Q each denominator is >= Q's old mass, so Q's new mass
    # is <= MASS. After the first pass subsequent passes cannot lower a weight.
    limits = [[0] * len(row) for row in weights]
    for _ in range(STEPS):
        _max_cover(rectangles, (_mass(rect, weights) for rect in rectangles), limits)
        for i, j in cells:
            weights[i][j] = MASS * weights[i][j] // limits[i][j]
    require(all(weights[i][j] > 0 for i, j in cells), "Expected positive weights")
    peak = max(_mass(rect, weights) for rect in rectangles)
    require(peak <= MASS, "Overweight monochromatic rectangle")
    return peak


def _log_lower(p, q):
    """Return an integer lower bound for 2**FRACTION_BITS * log2(p/q).

    Normalize the ratio to [1,2), then extract a binary digit by squaring.
    Truncating the mantissa downward at every step keeps the bound conservative.
    """
    exponent = p.bit_length() - q.bit_length()
    p <<= max(0, -exponent)
    q <<= max(0, exponent)
    if p < q:
        p *= 2
        exponent -= 1
    precision = 96
    value = (p << precision) // q
    for _ in range(FRACTION_BITS):
        value = (value * value) >> precision
        bit = int(value >= 2 << precision)
        value >>= bit
        exponent = 2 * exponent + bit
    return exponent


def _mean_lower(total, n):
    return (total // n) / (1 << FRACTION_BITS)


def _factors(rows):
    by_row = [Counter(row) for row in rows]
    by_column = [Counter(col) for col in zip(*rows, strict=True)]
    return [
        [by_row[i][k] * by_column[j][k] for j, k in enumerate(row)]
        for i, row in enumerate(rows)
    ]


def _comparison(rows, matrix, factors, areas, weights):
    report = disclosure.audit_table(matrix)
    decoded = [
        "".join(t[-2] if t[-1] == disclosure.ACCEPT else certificate.EXIT for t in row)
        for row in matrix
    ]
    require(decoded == rows, "Protocol realizes a different outcome table")
    leaves = Counter(chain.from_iterable(matrix))
    row_support = Counter(t for row in matrix for t in set(row))
    col_support = Counter(t for col in zip(*matrix, strict=True) for t in set(col))
    require(
        all(row_support[t] * col_support[t] == a for t, a in leaves.items()),
        "A transcript class is not a rectangle",
    )
    logs = []
    masses = Counter()
    for i, row in enumerate(matrix):
        for j, t in enumerate(row):
            require(leaves[t] <= areas[i][j], "Transcript exceeds its maximum area")
            masses[t] += weights[i][j]
            logs.append(log2(factors[i][j] / leaves[t]))
    require(max(masses.values()) <= MASS, "Transcript exceeds unit mass")
    actual = fsum(logs) / len(logs)
    op = report["opener"]["extra_bits"]
    resp = report["responder"]["extra_bits"]
    require(
        abs(actual - op - resp) < 1e-10, "Transcript area and posterior entropies disagree"
    )
    return {
        "table_sha256": report["table_sha256"],
        "transcripts": len(leaves),
        "opener_extra_bits": op,
        "responder_extra_bits": resp,
        "total_extra_bits": round(actual, 12),
    }


def bounds(rows, *, matrix=None):
    """Compute lower bounds on a rectangular label table, including exit as a label."""
    require(
        isinstance(rows, list)
        and rows
        and all(
            isinstance(row, str)
            and row
            and len(row) == len(rows[0])
            and set(row) <= set(certificate.ALPHABET)
            for row in rows
        ),
        "Expected a nonempty rectangular table of a, b, c, d or -",
    )
    factors = _factors(rows)
    areas = [[0] * len(row) for row in rows]
    weights = [[0] * len(row) for row in rows]
    by_label = {}
    area_sum = weight_sum = 0
    n = len(rows) * len(rows[0])
    for label in certificate.ALPHABET:
        cells = [
            (i, j) for i, row in enumerate(rows) for j, k in enumerate(row) if k == label
        ]
        if not cells:
            continue
        rectangles = _rectangles(rows, label)
        _max_cover(rectangles, (len(rs) * len(cs) for _, rs, cs in rectangles), areas)
        require(
            all(0 < areas[i][j] <= factors[i][j] for i, j in cells), "Invalid area bound"
        )
        peak = _weights(rectangles, cells, weights)
        a = sum(_log_lower(factors[i][j], areas[i][j]) for i, j in cells)
        w = sum(_log_lower(factors[i][j] * weights[i][j], MASS) for i, j in cells)
        area_sum += a
        weight_sum += w
        by_label[label] = {
            "cells": len(cells),
            "maximal_rectangles": len(rectangles),
            "max_area": max(areas[i][j] for i, j in cells),
            "max_mass_units": peak,
            "area_bits": _mean_lower(a, len(cells)),
            "weighted_bits": _mean_lower(w, len(cells)),
        }
    area_bits = _mean_lower(area_sum, n)
    weight_bits = _mean_lower(weight_sum, n)
    result = {
        "protocol": PROTOCOL,
        "choice_sha256": digest(rows),
        "cells": n,
        "maximal_rectangles": sum(v["maximal_rectangles"] for v in by_label.values()),
        "by_label": by_label,
        "mass_denominator": MASS,
        "scaling_steps": STEPS,
        "fraction_bits": FRACTION_BITS,
        "areas_sha256": digest(areas),
        "weights_sha256": digest(weights),
        "area_bits": area_bits,
        "weighted_bits": weight_bits,
        "lower_bits": max(area_bits, weight_bits),
    }
    if matrix is not None:
        check = _comparison(rows, matrix, factors, areas, weights)
        require(check["total_extra_bits"] + 1e-10 >= result["lower_bits"], "Bound exceeded")
        result["comparison"] = check
    return result


def run(folder, *, check_seven=False):
    folder = Path(folder)
    rows = json.loads((folder / "choices.json").read_text(encoding="utf-8"))
    conflicts = json.loads((folder / "conflicts.json").read_text(encoding="utf-8"))
    proof = certificate.Domain().verify(rows, conflicts)
    matrix = None
    if check_seven:
        from examples.seven import build

        matrix = disclosure.table(build(rows.copy()))
    report = bounds(rows, matrix=matrix)
    report["certificate"] = proof
    if check_seven:
        report["comparison"]["protocol"] = "seven"
    return report


def verify(record, folder, *, check_seven=False):
    require(
        isinstance(record, dict) and record.get("protocol") == PROTOCOL, "Invalid report"
    )
    rebuilt = run(folder, check_seven=check_seven)
    require(digest(rebuilt) == digest(record), "Privacy report differs from replay")
    return rebuilt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument(
        "--check-seven",
        action="store_true",
        help="Also replay seven from a source checkout",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--out", type=Path)
    group.add_argument("--verify", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.verify:
            record = json.loads(args.verify.read_text(encoding="utf-8"))
            verify(record, args.folder, check_seven=args.check_seven)
            print("Verified", digest(record))
        else:
            text = json.dumps(
                run(args.folder, check_seven=args.check_seven), indent=2, allow_nan=False
            )
            if args.out:
                args.out.parent.mkdir(exist_ok=True, parents=True)
                args.out.write_text(text + "\n", encoding="utf-8", newline="\n")
            else:
                print(text)
    except (OSError, ValueError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
