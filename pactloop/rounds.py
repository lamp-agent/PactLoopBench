"""Lower bounds on the action budget for reproducing a particular choice table."""

import argparse
import json
from pathlib import Path

from . import certificate
from .data import IDS, digest, require


def capacity(budget):
    """Maximum rectangles per label from counting prefixes and merging the last two steps."""
    require(type(budget) is int and budget >= 2, "An agreement needs at least two actions")
    m = len(IDS)
    return sum(m**k for k in range(budget - 3)) + m ** (budget - 2)


def minor(rows, label):
    """Return pivot rows and columns of a nonsingular binary submatrix.

    Encode a row as an integer. Addition modulo two is XOR. The reduced
    pivot rows restricted to the selected columns form a triangular matrix
    after sorting by pivot bit. They span the same space as the selected rows.
    """
    require(label in IDS, "Choose a single agreement label")
    pivots = {}
    indices = []
    for i, row in enumerate(rows):
        bits = sum(1 << j for j, decision in enumerate(row) if decision == label)
        while bits:
            lead = bits.bit_length() - 1
            if lead not in pivots:
                pivots[lead] = bits
                indices.append(i)
                break
            bits ^= pivots[lead]
    return {"rank_mod_2": len(pivots), "rows": indices, "columns": list(pivots)}


def bound(rows):
    certificate.Domain().upper(rows)
    projections = {label: minor(rows, label) for label in IDS}
    largest = max(item["rank_mod_2"] for item in projections.values())
    steps = 2
    while capacity(steps) < largest:
        steps += 1
    return {
        "protocol": "pactloop/rounds-1",
        "choice_sha256": digest(rows),
        "projections": projections,
        "capacity_by_budget": {str(k): capacity(k) for k in range(2, steps + 1)},
        "minimum_actions_at_least": steps,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("choices", type=Path)
    cli.add_argument("--out", type=Path)
    a = cli.parse_args()
    report = bound(json.loads(a.choices.read_text(encoding="utf-8")))
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
    else:
        print(json.dumps(report))


if __name__ == "__main__":
    main()
