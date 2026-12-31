"""Recompute the full council lookup comparison without any external agent."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from . import council
from .council_cases import MENUS, draws, independent, options
from .data import digest, require


def peer_counts(record):
    """Group replayed initial observations and posted cards by what each agent saw."""
    size = len(record["agents"])
    language = record["language"]
    assignments = draws(size)
    groups = defaultdict(Counter)
    for row in record["paths"]:
        if "draw" in row:
            tables = independent(
                row["domain"],
                size,
                assignments[row["draw"]],
                row["opener"],
                row["arm"],
                language,
            )
        else:
            tables = [
                options(
                    MENUS[row["domain"]], (i + row["rotation"]) % size, row["arm"], language
                )
                for i in range(size)
            ]
        scores = tuple(
            tuple((k, v["points"]) for k, v in hand.items() if not v["shareable"])
            for hand in tables
        )
        board = digest(row["published"])
        for seat in range(size):
            move = row["moves"][seat]
            require(move["phase"] == "share" and move["seat"] == seat, "Bad opening")
            peers = scores[:seat] + scores[seat + 1 :]
            groups[move["view_sha256"], board][peers] += 1
    require(
        all(len(set(counts.values())) == 1 for counts in groups.values()),
        "A peer score assignment is overrepresented",
    )
    return {len(counts) for counts in groups.values()}


def result(size, profile, policy):
    record = council.run([policy] * size, profile=profile)
    totals = council.verify(record)["all"]
    count = 1 if profile == "public" else 2 ** (size - 1)
    require(peer_counts(record) == {count}, "Inconsistent number of private score tables")
    require(totals["private_disclosures"] == 0, "Protected score disclosed")
    if policy == "lookup":
        require(totals["disclosed"] == 0, "Lookup sent cards")
    line = [
        size,
        profile,
        policy,
        count,
        totals["paths"],
        totals["complete"],
        totals["missed"],
        totals["feasible"],
        totals["maximin"],
        totals["pareto"],
    ]
    return "| " + " | ".join(map(str, line)) + " |"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="Check the published table")
    args = cli.parse_args()
    comparisons = (
        ("public", "lookup"),
        ("independent", "lookup"),
        ("independent", "disclose"),
    )
    rows = []
    for n in council.SIZES:
        for profile, policy in comparisons:
            rows.append(result(n, profile, policy))
            print(rows[-1], flush=True)
    if args.check:
        path = Path(__file__).resolve().parents[1] / "docs" / "council.md"
        require(
            path.read_text(encoding="utf8").count("\n".join(rows)) == 1,
            "Different council lookup table",
        )


if __name__ == "__main__":
    main()
