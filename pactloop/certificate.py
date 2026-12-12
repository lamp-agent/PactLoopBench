"""Check a sharp single-omission bound for deterministic, efficient selectors."""

import argparse
import json
from itertools import product
from pathlib import Path

from .data import digest, require
from .ordinal import profiles

OPTIONS = "abcd"
EXIT = "-"
ALPHABET = OPTIONS + EXIT


def _efficient(pair):
    """Retain every efficient label, including distinct labels tied for both seats."""
    left, right = pair
    common = [x for x in range(4) if left[x] and right[x]]
    if not common:
        return frozenset([4])
    return frozenset(
        x
        for x in common
        if not any(
            left[y] >= left[x]
            and right[y] >= right[x]
            and (left[y] > left[x] or right[y] > right[x])
            for y in common
        )
    )


def _masks(types):
    index = {v: i for i, v in enumerate(types)}
    out = []
    for v in types:
        edits = []
        if sum(map(bool, v)) >= 2:
            for k, value in enumerate(v):
                if value:
                    report = v[:k] + (0,) + v[k + 1 :]
                    levels = sorted(set(report) | {0})
                    edits.append(index[tuple(levels.index(x) for x in report)])
        out.append(edits)
    return out


class Domain:
    """All profiles, efficient choices, omission edges and local necessary conditions."""

    def __init__(self):
        types = profiles()
        n = self.n = len(types)
        require(n == 149, "Expected the four-option ordinal domain")
        masks = _masks(types)
        self.pairs = list(product([v + (0,) for v in types], repeat=2))
        self.front = [_efficient(p) for p in self.pairs]
        # The fifth entry in each payoff vector denotes no agreement, worth zero.
        self.edges = [
            {**{a * n + j: 0 for a in masks[i]}, **{i * n + b: 1 for b in masks[j]}}
            for i, j in product(range(n), repeat=2)
        ]
        self.safe = [self._candidates(i) for i in range(n * n)]

    def _candidates(self, i):
        # Non-manipulability of i would require each child to have at least one
        # efficient outcome weakly worse for the owner who makes the omission.
        possible = set(self.front[i])
        for child, seat in self.edges[i].items():
            true = self.pairs[i][seat]
            least = min(true[y] for y in self.front[child])
            possible = {x for x in possible if true[x] >= least}
            if not possible:
                break
        return possible

    def _requirements(self, i, target):
        if i == target:
            return self.safe[i]
        require(target in self.edges[i], "Target is neither the source nor its child")
        true = self.pairs[i][self.edges[i][target]]
        limit = max(true[x] for x in self.safe[i])
        return {y for y in self.front[target] if true[y] <= limit}

    def lower(self, conflicts):
        require(isinstance(conflicts, list), "Expected conflict triples")
        used = set()
        for row in conflicts:
            require(
                isinstance(row, list)
                and len(row) == 3
                and all(type(t) is int and 0 <= t < self.n**2 for t in row),
                "Invalid conflict index",
            )
            a, b, k = row
            require(a != b and a not in used and b not in used, "Repeated charged source")
            require(self.safe[a] and self.safe[b], "Source was already counted")
            require(
                self._requirements(a, k).isdisjoint(self._requirements(b, k)),
                "Compatible requirements do not certify a conflict",
            )
            used.update((a, b))
        forced = sum(not candidates for candidates in self.safe)
        return {
            "locally_forced": forced,
            "disjoint_conflicts": len(conflicts),
            "lower_bound": forced + len(conflicts),
        }

    def upper(self, rows):
        n = self.n
        require(
            isinstance(rows, list)
            and len(rows) == n
            and all(
                isinstance(r, str) and len(r) == n and set(r) <= set(ALPHABET) for r in rows
            ),
            "Expected an ordered 149 by 149 choice table",
        )
        selected = [ALPHABET.index(char) for char in "".join(rows)]
        require(
            all(x in self.front[i] for i, x in enumerate(selected)),
            "Choice violates permission, availability or Pareto efficiency",
        )
        gains = [set(), set()]
        attempts = successful = 0
        for i, edges in enumerate(self.edges):
            for j, seat in edges.items():
                true = self.pairs[i][seat]
                attempts += 1
                if true[selected[j]] > true[selected[i]]:
                    gains[seat].add(i)
                    successful += 1
        return {
            "single_omissions": attempts,
            "profitable_omissions": successful,
            "by_seat": list(map(len, gains)),
            "both_seats": len(gains[0] & gains[1]),
            "upper_bound": len(gains[0] | gains[1]),
            "seat_symmetric": all(
                rows[i][j] == rows[j][i] for i in range(n) for j in range(i)
            ),
        }

    def verify(self, rows, conflicts):
        lower = self.lower(conflicts)
        upper = self.upper(rows)
        require(lower["lower_bound"] == upper["upper_bound"], "Bounds do not meet")
        return {
            "protocol": "pactloop/omission-certificate-1",
            "ordered_pairs": self.n**2,
            "feasible": sum(4 not in f for f in self.front),
            "choice_sha256": digest(rows),
            "conflict_sha256": digest(conflicts),
            **lower,
            **upper,
        }


def check(folder):
    rows = json.loads((folder / "choices.json").read_text(encoding="utf-8"))
    conflicts = json.loads((folder / "conflicts.json").read_text(encoding="utf-8"))
    return Domain().verify(rows, conflicts)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    args = cli.parse_args()
    print(json.dumps(check(args.folder), indent=2))


if __name__ == "__main__":
    main()
