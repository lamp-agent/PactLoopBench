"""Search for a sharp, seat-symmetric omission certificate using optional SciPy.

Run from a checkout with Python 3.10+ and SciPy with scipy.optimize.milp.
Verification via python -m pactloop.certificate needs only the standard library.
"""

import argparse
import json
import math
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from pactloop.certificate import ALPHABET, Domain
from pactloop.data import require


class BinaryProgram:
    """Minimize a weighted sum of binary variables under sparse linear constraints."""

    def __init__(self):
        self.cost = []
        self.rows = []
        self.columns = []
        self.values = []
        self.lower = []
        self.upper = []

    def variable(self, cost=0):
        self.cost.append(cost)
        return len(self.cost) - 1

    def constrain(self, positive, negative=(), *, lower=-math.inf, upper=1):
        for indices, coefficient in ((positive, 1.0), (negative, -1.0)):
            for j in indices:
                self.rows.append(len(self.lower))
                self.columns.append(j)
                self.values.append(coefficient)
        self.lower.append(lower)
        self.upper.append(upper)

    def solve(self):
        from scipy.optimize import Bounds, LinearConstraint, milp
        from scipy.sparse import coo_matrix

        matrix = coo_matrix(
            (self.values, (self.rows, self.columns)),
            shape=(len(self.lower), len(self.cost)),
        ).tocsc()
        result = milp(
            self.cost,
            integrality=1,
            bounds=Bounds(0, 1),
            constraints=LinearConstraint(matrix, self.lower, self.upper),
            options={"mip_rel_gap": 0.0, "time_limit": 25},
        )
        require(result.success, f"Search incomplete: {result.message}")
        return {i for i, x in enumerate(result.x) if x > 0.5}


def choices(domain):
    """Minimize profitable omissions, retaining all choices on the Pareto frontier."""
    model = BinaryProgram()
    choose = []
    for i, front in enumerate(domain.front):
        left, right = divmod(i, domain.n)
        if left > right:
            # Both orderings select the same label, including in a payoff tie.
            choose.append(choose[right * domain.n + left])
        else:
            row = {x: model.variable() for x in sorted(front)}
            model.constrain(row.values(), lower=1)
            choose.append(row)

    # Each seat-1 omission is the transpose of a seat-0 omission. For every
    # rank t on the source frontier, charge the edge when its child exceeds t
    # and its parent does not. The highest rank may be skipped, since hiding
    # only removes options. One penalty covers all thresholds crossed.
    for i, edges in enumerate(domain.edges):
        true = domain.pairs[i][0]
        levels = sorted({true[x] for x in choose[i]})
        if len(levels) == 1:
            continue
        for j, seat in edges.items():
            if seat != 0:
                continue
            penalty = None
            for t in levels[:-1]:
                better = [v for y, v in choose[j].items() if true[y] > t]
                if not better:
                    continue
                if penalty is None:
                    penalty = model.variable(cost=1)
                current = [v for x, v in choose[i].items() if true[x] > t]
                model.constrain(better, [penalty, *current], upper=0)

    selected = model.solve()
    text = "".join(ALPHABET[x] for row in choose for x, v in row.items() if v in selected)
    return [text[k : k + domain.n] for k in range(0, len(text), domain.n)]


def conflicts(domain):
    """Pack incompatible requirements, charging each otherwise viable source once."""
    targets = defaultdict(list)
    for i, safe in enumerate(domain.safe):
        if not safe:
            continue
        for k in (i, *domain.edges[i]):
            if len(domain.front[k]) > 1:
                allowed = domain._requirements(i, k)
                if allowed != domain.front[k]:
                    targets[k].append((i, allowed))

    witnesses = {}
    for k, claims in targets.items():
        for (a, x), (b, y) in combinations(claims, 2):
            if x.isdisjoint(y):
                witnesses.setdefault((a, b), k)

    model = BinaryProgram()
    incident = defaultdict(list)
    triples = []
    for (a, b), k in sorted(witnesses.items()):
        edge = model.variable(cost=-1)
        triples.append([a, b, k])
        incident[a].append(edge)
        incident[b].append(edge)
    for edges in incident.values():
        model.constrain(edges)
    return [triples[e] for e in sorted(model.solve())]


def search(folder):
    folder.mkdir(parents=True, exist_ok=True)
    require(not any(folder.iterdir()), "Choose an empty output directory")
    domain = Domain()
    table = choices(domain)
    proof = conflicts(domain)
    result = domain.verify(table, proof)
    require(
        result["seat_symmetric"]
        and result["profitable_omissions"] == result["upper_bound"],
        "The selector does not attain both bounds with seat symmetry",
    )
    for name, data in (("choices.json", table), ("conflicts.json", proof)):
        with (folder / name).open("x", encoding="utf-8", newline="\n") as stream:
            stream.write("[\n  " + ",\n  ".join(map(json.dumps, data)) + "\n]\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="New or empty directory")
    args = parser.parse_args()
    try:
        print(json.dumps(search(args.out), indent=2))
    except ImportError as exc:
        parser.error(f"Search requires SciPy with scipy.optimize.milp: {exc}")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
