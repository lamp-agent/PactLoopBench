"""Lower bounds on first-offer deviations or long conversations for one selector."""

import argparse
import json
from functools import lru_cache
from itertools import combinations, permutations, product
from pathlib import Path

from .data import IDS, digest, require
from .ordinal import profiles

TABLE = "fb3f65db4120242c91cc94c2518e3f6327b3993fd47e4f5916fbb5cf037630a3"
# For this one column favorite per opener, check a mixed deletion instead
# of the separate one-column and two-row checks. See docs/six-deviations.md.
MIXED = {"a": "c", "b": "c", "c": "b", "d": "c"}
# The longer replay tests a wider range of row and column deletions.
# Each omitted pair is checked for exact isomorphism to a listed pair.
EXTENDED = {
    "ab": ((0, 1), (2, 0)),
    "ba": ((0, 1), (2, 0)),
    "ac": ((0, 3), (1, 2), (2, 1), (4, 0)),
    "bc": ((0, 3), (1, 2), (2, 1), (4, 0)),
    "ca": ((1, 2), (2, 1), (4, 0)),
    "cb": ((0, 3), (1, 2), (2, 1), (4, 0)),
    "cd": ((0, 3), (1, 1), (4, 0)),
    "dc": ((0, 3), (1, 1), (4, 0)),
}


def _obstruction(vertices, free, edges):
    """Return zero for a list coloring, or an uncolorable subset of vertices.

    Each of the four free masks lists the columns that can still offer that
    letter. Each adjacency mask lists columns that must use another letter.
    """
    if not vertices:
        return 0
    a, b, c, d = free
    blocked = vertices & ~(a | b | c | d)
    if blocked:
        return blocked & -blocked
    # Choose a column with the fewest available offers.
    two = ((a | b) & (c | d)) | (a & b) | (c & d)
    three = ((a & b) & (c | d)) | ((c & d) & (a | b))
    pool = vertices & ~two or vertices & ~three or vertices & ~(a & b & c & d) or vertices
    bit = pool & -pool
    remaining = vertices ^ bit
    if not remaining:
        return 0
    compatible = ~edges[bit.bit_length() - 1]
    witness = bit
    for y, available in enumerate(free):
        if not available & bit or available in free[:y]:
            continue
        updated = free[:y] + (available & compatible,) + free[y + 1 :]
        failure = _obstruction(remaining, updated, edges)
        if not failure:
            return 0
        # Keeping this vertex and every failed child's witness rules out
        # every possible color even if all other vertices are removed.
        witness |= failure
    return witness


def _scenarios(size, budget):
    """Give each possible deletion set one bit. Index the sets by deleted column."""
    drops = [0] * size
    bit = 1  # Keep bit zero for deleting nothing.
    for k in range(1, budget + 1):
        for deleted in combinations(range(size), k):
            bit <<= 1
            for j in deleted:
                drops[j] |= bit
    return 2 * bit - 1, drops


def _vector_filter(vertices, edges, cases, drops, budget):
    """On columns with no exits, different outcome vectors need distinct letters."""
    # lost[h] collects cases that erase at least h entire vector classes.
    lost = [cases] + [0] * budget
    count = 0
    while vertices:
        count += 1
        if count > 4 + budget:
            return 0
        first = (vertices & -vertices).bit_length() - 1
        same = vertices & ~edges[first]
        vertices ^= same
        if same.bit_count() <= budget:
            gone = cases
            while same:
                bit = same & -same
                same ^= bit
                gone &= drops[bit.bit_length() - 1]
            for h in range(budget, 0, -1):
                lost[h] |= lost[h - 1] & gone
    return lost[max(0, count - 4)]


def _colorings(vertices, free, edges, cases, drops, budget):
    """Filter deletion scenarios using the necessary list-coloring condition."""
    bad = _obstruction(vertices, free, edges)
    if not bad:
        return cases
    if not budget:
        return 0
    # Partition surviving scenarios by the first deleted vertex of the witness.
    possible = 0
    while bad and cases:
        bit = bad & -bad
        bad ^= bit
        here = cases & drops[bit.bit_length() - 1]
        if here:
            possible |= _colorings(vertices ^ bit, free, edges, here, drops, budget - 1)
            cases ^= here
    return possible


def _placement(table, legal, rows, columns, second, omit_rows, omit_columns):
    """Can rows be assigned third offers after the specified deletions?"""
    rows = [i for i in rows if any(table[i][j] not in (second, "-") for j in columns)]

    def mask(indices):
        return sum(1 << j for j in indices)

    def positions(predicate):
        return mask(k for k, j in enumerate(columns) if predicate(j))

    free = tuple(positions(lambda j, y=y: y in legal[j]) for y in range(4))
    cases, drops = _scenarios(len(columns), omit_columns)
    complete = {}
    active = {}
    edges = {}
    for i in rows:
        line = table[i]
        complete[i] = positions(lambda j, line=line: line[j] != "-")
        active[i] = tuple(
            positions(lambda j, x=x, line=line: line[j] not in (x, "-")) for x in IDS
        )
        edges[i] = tuple(
            0
            if line[h] == "-"
            else positions(lambda j, h=h, line=line: line[j] not in ("-", line[h]))
            for h in columns
        )

    @lru_cache(maxsize=12000)
    def graph(group):
        if not group:
            return (0,) * 4, (0,) * len(columns)
        pending, adjacent = graph(group[:-1])
        last = group[-1]
        return (
            tuple(x | y for x, y in zip(pending, active[last], strict=True)),
            tuple(x | y for x, y in zip(adjacent, edges[last], strict=True)),
        )

    tested = {}

    def possible(group, letter, scenarios):
        seen, good = tested.get((group, letter), (0, 0))
        new = scenarios & ~seen
        if not new:
            return good & scenarios
        pending, adjacent = graph(group)
        vertices = pending[letter]
        deals = vertices
        for i in group:
            deals &= complete[i]
        new = _vector_filter(deals, adjacent, new, drops, omit_columns)
        if new:
            good |= _colorings(vertices, free, adjacent, new, drops, omit_columns)
        if len(tested) >= 60000:
            tested.clear()
        tested[group, letter] = seen | scenarios, good
        return good & scenarios

    # The ordering affects runtime only. All legal third offers are tried.
    weight = {i: sum(v.bit_count() for v in edges[i]) for i in rows}
    order = sorted(rows, key=lambda i: (len(legal[i]), -weight[i], i))
    groups = [()] * 4

    def search(remaining, scenarios, budget):
        if not remaining:
            return True
        best = None
        for i in order:
            if i not in remaining:
                continue
            options = []
            for x in legal[i]:
                group = tuple(sorted((*groups[x], i)))
                keep = possible(group, x, scenarios)
                if keep:
                    options.append((x, group, keep))
            if not options:
                return budget > 0 and search(remaining - {i}, scenarios, budget - 1)
            weight_left = sum(keep.bit_count() for _, _, keep in options)
            priority = (weight_left, len(options), -weight[i], i)
            if best is None or priority < best[0]:
                best = priority, options
            if len(options) == 1 and options[0][2] == scenarios:
                break
        priority, options = best
        i = priority[-1]
        left = remaining - {i}
        for x, group, keep in options:
            saved, groups[x] = groups[x], group
            if search(left, keep, budget):
                return True
            groups[x] = saved
        return budget > 0 and search(left, scenarios, budget - 1)

    result = search(set(rows), cases, omit_rows)
    graph.cache_clear()
    tested.clear()
    return result


def _possible(table, legal, rows, columns, first, second, omit_rows, omit_columns):
    """Handle early second-turn terminals, including those enabled by row deletions."""
    witnesses = {
        j: frozenset(i for i in rows if table[i][j] not in (first, "-")) for j in columns
    }
    live = [j for j in columns if witnesses[j]]
    if _placement(table, legal, rows, live, second, omit_rows, omit_columns):
        return True
    # The search above assumed all live columns remained nonterminal unless
    # explicitly deleted. Otherwise the omitted rows contain an entire witness set.
    for removed in set(witnesses.values()):
        if 0 < len(removed) <= omit_rows and _possible(
            table,
            legal,
            rows - removed,
            columns,
            first,
            second,
            omit_rows - len(removed),
            omit_columns,
        ):
            return True
    return False


def _population():
    types = profiles()
    legal = [tuple(i for i, value in enumerate(row) if value) for row in types]
    groups = {x: set() for x in IDS}
    for i, row in enumerate(types):
        if row.count(max(row)) == 1:
            groups[IDS[row.index(max(row))]].add(i)
    require(len(types) == 149 and all(len(g) == 26 for g in groups.values()), "Bad domain")
    return legal, groups


def _response_counts(checks):
    """Number of forced responder deviations for each opener deviation count."""
    stop = 1 + max(r for budgets in checks.values() for r, _ in budgets)
    return {
        a: [
            sum(
                max((d + 1 for r, d in checks[a + b] if r >= k), default=0)
                for b in IDS
                if b != a
            )
            for k in range(stop + 1)
        ]
        for a in IDS
    }


def _bounds(checks, tied_permissions=None):
    """Convert the local exclusions to disjoint counts of ordered pairs."""
    minimum = _response_counts(checks)
    for a in IDS:
        for k, bypass in enumerate(minimum[a]):
            for ties in range(46):
                count = 149 * k + (26 - k + ties) * bypass
                require(count >= 6 * (26 + ties), "Insufficient deviation bound")
    long_pairs = sum(max(r + d for r, d in limits) + 1 for limits in checks.values())
    if tied_permissions is None:
        return 149 * 6, long_pairs
    # After the last tested row budget, the responder bound is zero. More
    # opening deviations would only increase the charge, so stop there.
    best = 149**2
    for counts in product(*(range(len(minimum[a])) for a in IDS)):
        rates = [minimum[a][k] for a, k in zip(IDS, counts, strict=True)]
        charge = 149 * sum(counts)
        charge += sum((26 - k) * d for k, d in zip(counts, rates, strict=True))
        charge += sum(min(rates[x] for x in options) for options in tied_permissions)
        best = min(best, charge)
    return best, long_pairs


def _swap_certificate(table, groups, pair):
    """Check the c/d exchange on this rectangle only. Neither role changes."""
    rename = str.maketrans("cd", "dc")
    types = profiles()
    index = {v: i for i, v in enumerate(types)}
    swap = [index[(a, b, d, c)] for a, b, c, d in types]
    a, b = pair
    for letter in pair:
        require(
            {swap[i] for i in groups[letter]} == groups[letter.translate(rename)],
            "Favorite group changed under exchange",
        )
    for i, j in product(groups[a], groups[b]):
        require(
            table[i][j].translate(rename) == table[swap[i]][swap[j]],
            f"Invalid exchange for {pair}",
        )
    return pair.translate(rename)


def verify(table, *, extended=False):
    require(digest(table) == TABLE, "Expected the fixed optimal choice table")
    legal, groups = _population()
    checks = {}
    for a, b in permutations(IDS, 2):
        if extended:
            if a + b not in EXTENDED:
                source = _swap_certificate(table, groups, a + b)
                checks[a + b] = EXTENDED[source]
                continue
            checks[a + b] = EXTENDED[a + b]
        else:
            checks[a + b] = [(1, 1)] if MIXED[a] == b else [(0, 1), (2, 0)]
        for rows, columns in checks[a + b]:
            require(
                not _possible(
                    table, legal, groups[a], sorted(groups[b]), a, b, rows, columns
                ),
                f"Uncertified prefix {a + b} with deletions {(rows, columns)}",
            )
    tied = set(range(len(legal))) - set.union(*groups.values())
    deviations, long_pairs = _bounds(checks, [legal[i] for i in tied] if extended else None)
    return {
        "protocol": "pactloop/six-deviations-1",
        "choice_sha256": TABLE,
        "extended": extended,
        "excluded_deletion_budgets": checks,
        "responder_deviations_by_opener_count": _response_counts(checks),
        "pairs": 149**2,
        "first_offer_deviation_pairs_if_six_at_least": deviations,
        "over_six_pairs_if_top_first_at_least": long_pairs,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("choices", type=Path)
    cli.add_argument("--extended", action="store_true", help="Run the longer certificate")
    args = cli.parse_args()
    table = json.loads(args.choices.read_text(encoding="utf8"))
    print(json.dumps(verify(table, extended=args.extended)))


if __name__ == "__main__":
    main()
