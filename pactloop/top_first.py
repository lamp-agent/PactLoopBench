"""Check a six-turn obstruction for protocols that open with unique favorites."""

import argparse
import json
from itertools import combinations
from pathlib import Path

from .certificate import ALPHABET
from .data import IDS, digest, require
from .ordinal import profiles

# Zero-based profile indices. Each rectangle separately rules out six turns.
WITNESSES = (
    ((65, 67, 74, 75, 69), (25, 76, 77, 143, 144, 121, 145, 123, 146)),
    ((35, 64, 73, 59, 61), (25, 76, 83, 145, 119, 143, 147, 131, 148)),
    ((34, 71, 50, 58, 63), (25, 77, 83, 146, 120, 144, 130, 148, 147)),
)


def _favorite(types, indices):
    favorites = set()
    for i in indices:
        values = types[i]
        require(values.count(max(values)) == 1, "Opening favorite must be unique")
        favorites.add(IDS[values.index(max(values))])
    require(len(favorites) == 1, "Opening offer must be common to the group")
    return favorites.pop()


def _rectangle(types, rows, left, right):
    require(len(set(left)) > len(IDS), "Too few distinct opener types")
    first = _favorite(types, left)
    second = _favorite(types, right)

    # Every cell must end in a deal, hence nobody can walk, even on turn six.
    for i in left:
        for j in right:
            x = rows[i][j]
            require(x in IDS, "Witness contains an exit")
            k = IDS.index(x)
            require(types[i][k] and types[j][k], "Witness contains an unauthorized deal")

    # A terminal action must work for every peer still possible at this prefix.
    for j in right:
        require(any(rows[i][j] != first for i in left), "Turn two can accept")
    for i in left:
        require(any(rows[i][j] != second for j in right), "Turn three can accept")

    counts = []
    for i, k in combinations(left, 2):
        vectors = {(rows[i][j], rows[k][j]) for j in right}
        for position, offer in enumerate(IDS):
            if not (types[i][position] and types[k][position]):
                continue
            # Only (offer, offer) could end by accepting on turn four. Each
            # remaining vector needs a different fourth offer. For either row,
            # turn five fixes the result by accepting or making a final offer.
            needed = len(vectors - {(offer, offer)})
            require(needed > len(IDS), "A row pair passes the fourth-offer count")
            counts.append(needed)
    return {
        "prefix": first + second,
        "rows": list(left),
        "columns": list(right),
        "shared_third_offers_checked": len(counts),
        "min_fourth_offers_needed": min(counts),
    }


def verify(rows):
    """Bound turns for this table only, with a forced first offer for unique tops."""
    types = profiles()
    n = len(types)
    require(
        isinstance(rows, list)
        and len(rows) == n
        and all(
            isinstance(row, str) and len(row) == n and set(row) <= set(ALPHABET)
            for row in rows
        ),
        "Expected an ordered 149 by 149 choice table",
    )
    used = set()
    evidence = []
    for left, right in WITNESSES:
        require(used.isdisjoint(left), "Witnesses must have disjoint opener sets")
        used.update(left)
        evidence.append(_rectangle(types, rows, left, right))
    return {
        "protocol": "pactloop/top-first-1",
        "choice_sha256": digest(rows),
        "turn_lower_bound": 7,
        "pairs_requiring_over_six_at_least": len(evidence),
        "witnesses": evidence,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("choices", type=Path)
    args = cli.parse_args()
    print(
        json.dumps(verify(json.loads(args.choices.read_text(encoding="utf-8"))), indent=2)
    )


if __name__ == "__main__":
    main()
