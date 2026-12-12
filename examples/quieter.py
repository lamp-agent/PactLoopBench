"""Compile a top-first protocol by maximizing transcript rectangle sizes."""

import argparse
import json
from collections import Counter, defaultdict
from functools import cache, lru_cache
from math import fsum, log2, prod
from pathlib import Path

from pactloop import certificate, disclosure, ordinal, top_first
from pactloop.data import IDS, digest, require
from pactloop.disclosure import ACCEPT, WALK

from . import protocols, seven, shorter

PROTOCOL = "pactloop/quieter-1"


def _opening(rows):
    groups = {x: [] for x in IDS}
    for i, values in enumerate(seven._TYPES):
        tops = [x for x, v in zip(IDS, values, strict=True) if v == max(values)]
        # Break ties by deal frequency under the public uniform prior.
        groups[max(tops, key=rows[i].count)].append(i)
    return groups


@cache
def _mass(area):
    return area**area


def _scorer(rows, encode):
    """Compare product(area ** area) over all terminal transcripts exactly."""

    @lru_cache(maxsize=16384)
    def score(left, right, action):
        if not left or not right:
            return 1
        if action in (ACCEPT, WALK):
            return _mass(len(left) * len(right))
        _, plan = encode(left, right, action)
        if plan is None:
            return 0
        value = 1
        for senders in plan.values():
            # The shared fifth action fixes one outcome vector. Each different
            # outcome in that vector then corresponds to exactly one leaf.
            counts = Counter(rows[senders[0]][j] for j in right)
            value *= prod(_mass(n * len(senders)) for n in counts.values())
        return value

    return score


def _insert(i, groups, plans, evaluate):
    """Choose the greatest multiplicative improvement without division."""
    best, replacement = None, None
    for x in seven._ALLOWED[i]:
        candidate = evaluate(groups[x] + (i,), x)
        if candidate[0] and (
            best is None or candidate[0] * plans[best][0] > replacement[0] * plans[x][0]
        ):
            best, replacement = x, candidate
    if best is None:
        return False
    groups[best] += (i,)
    plans[best] = replacement
    return True


def _moves(ids, signatures):
    """Propose whole groups of indistinguishable types, then individual types."""
    bundles = defaultdict(list)
    for i in ids:
        bundles[signatures[i]].append(i)
    yield from (tuple(group) for group in bundles.values())
    yield from ((i,) for i in ids if len(bundles[signatures[i]]) > 1)


def _relocate(groups, plans, signatures, evaluate):
    """Change two branches only when their combined score strictly improves."""
    changed = False
    for x in IDS:
        for batch in _moves(groups[x], signatures):
            if not set(batch).issubset(groups[x]):
                continue
            rest = tuple(i for i in groups[x] if i not in batch)
            smaller = evaluate(rest, x)
            if not smaller[0]:
                continue
            for y in IDS:
                if x == y or any(y not in seven._ALLOWED[i] for i in batch):
                    continue
                merged = tuple(sorted(groups[y] + batch))
                larger = evaluate(merged, y)
                if smaller[0] * larger[0] > plans[x][0] * plans[y][0]:
                    groups[x], groups[y] = rest, merged
                    plans[x], plans[y] = smaller, larger
                    changed = True
                    break
    return changed


def _fourth(rows, left, right, pending, old, score):
    """Keep legal fourth offers after a row change and reassign displaced columns."""
    if not left:
        return 1, {}

    def evaluate(cols, action):
        return score(left, cols, action), None

    groups = {x: () for x in (*IDS, ACCEPT, WALK)}
    displaced = []
    for action, columns in (old or {None: right}).items():
        for j in columns:
            terminal = seven._terminal({rows[i][j] for i in left}, pending)
            if terminal:
                groups[terminal] += (j,)
            elif action in IDS:
                groups[action] += (j,)
            else:
                displaced.append(j)

    for x in IDS:
        if score(left, groups[x], x):
            continue
        original, groups[x] = groups[x], ()
        for j in original:
            if score(left, groups[x] + (j,), x):
                groups[x] += (j,)
            else:
                displaced.append(j)
    plans = {x: evaluate(cols, x) for x, cols in groups.items()}
    for j in sorted(displaced, key=lambda j: len(seven._ALLOWED[j])):
        if not _insert(j, groups, plans, evaluate):
            return 0, None
    return prod(p[0] for p in plans.values()), {x: c for x, c in groups.items() if c}


def _refine(rows, left, old, score):
    """Look for fourth-offer transfers with a fixed set of opener types."""
    left = tuple(sorted(left))
    groups = {x: tuple(sorted(old.get(x, ()))) for x in IDS}
    signatures = {
        j: tuple(rows[i][j] for i in left) for cols in groups.values() for j in cols
    }

    def evaluate(columns, x):
        return score(left, columns, x), None

    plans = {x: evaluate(cols, x) for x, cols in groups.items()}
    while _relocate(groups, plans, signatures, evaluate):
        pass
    groups.update({x: old[x] for x in (ACCEPT, WALK) if x in old})
    groups = {x: cols for x, cols in groups.items() if cols}
    return prod(score(left, cols, x) for x, cols in groups.items()), groups


def _trial(rows, signatures, right, order, score):
    groups = {x: () for x in IDS}
    plans = {x: (1, {}) for x in IDS}

    def evaluate(senders, x):
        return _fourth(rows, senders, right, x, plans[x][1], score)

    for i in order:
        if not _insert(i, groups, plans, evaluate):
            return 0, None, None

    while True:
        before = prod(p[0] for p in plans.values())
        _relocate(groups, plans, signatures, evaluate)
        for x in IDS:
            if groups[x]:
                plans[x] = _refine(rows, groups[x], plans[x][1], score)
        after = prod(p[0] for p in plans.values())
        require(after >= before, "A local move decreased the privacy score")
        if after == before:
            return after, {x: ids for x, ids in groups.items() if ids}, plans


def _split(rows, left, right, pending, score):
    """Try a small deterministic set of insertion orders at each public prefix."""
    stops = defaultdict(list)
    signatures = {}
    priorities = {}
    for i in left:
        vector = "".join(rows[i][j] for j in right)
        terminal = seven._terminal(set(vector), pending)
        if terminal:
            stops[terminal].append(i)
            continue
        signatures[i] = vector
        counts = Counter(vector)
        modal = max(counts.values())
        priorities[i] = (-modal, len(counts), -len(counts), modal, vector)

    def orders():
        for t in range(5):
            yield tuple(
                sorted(
                    signatures,
                    key=lambda i, t=t: (len(seven._ALLOWED[i]), priorities[i][t], i),
                )
            )

    trials = (
        _trial(rows, signatures, right, order, score) for order in dict.fromkeys(orders())
    )
    value, groups, plans = max(trials, key=lambda trial: trial[0])
    require(value, "No feasible seven-turn partition found by this heuristic")
    return groups | stops, plans


def build(rows):
    """Compile separate callbacks that retain only own-type and prefix decisions."""
    certificate.Domain().upper(rows)
    encode = shorter._encoder(rows)
    score = _scorer(rows, encode)
    opener, responder = {}, {}
    opening = _opening(rows)
    for first, left in seven._record(opener, "", opening):
        second = defaultdict(list)
        for x, senders in opening.items():
            for j in senders:
                terminal = seven._terminal({rows[i][j] for i in left}, first)
                second[terminal or x].append(j)
        for pair, right in seven._record(responder, first, second):
            third, plans = _split(rows, left, right, pair[-1], score)
            for prefix, subset in seven._record(opener, pair, third):
                fourth = plans[prefix[-1]][1]
                for path, columns in seven._record(responder, prefix, fourth):
                    shorter._finish(rows, encode, opener, responder, path, subset, columns)
    return seven._callback(opener), seven._callback(responder)


def _check_matrix(rows, matrix):
    """Independently replay the selector, opening rule and rectangle identity."""
    areas = Counter(path for line in matrix for path in line)
    row_counts = [Counter(row) for row in rows]
    col_counts = [Counter(col) for col in zip(*rows, strict=True)]
    leaks = []
    for i, paths in enumerate(matrix):
        for j, path in enumerate(paths):
            outcome = path[-2] if path[-1] == ACCEPT else WALK
            require(outcome == rows[i][j], f"Wrong outcome at ({i},{j})")
            for actor, action in zip((i, j), path[:2], strict=True):
                if action in IDS:
                    values = seven._TYPES[actor]
                    require(values[IDS.index(action)] == max(values), "Opening below top")
            opportunities = row_counts[i][outcome] * col_counts[j][outcome]
            leaks.append(log2(opportunities / areas[path]))
    return len(areas), fsum(leaks) / len(leaks)


def run(folder):
    """Validate the certificate, compile, and replay every ordered pair."""
    folder = Path(folder)
    rows = json.loads((folder / "choices.json").read_text(encoding="utf-8"))
    bound = top_first.verify(rows)
    conflicts = json.loads((folder / "conflicts.json").read_text(encoding="utf-8"))
    domain = certificate.Domain()
    proof = domain.verify(rows, conflicts)
    players = build(rows)
    matrix = disclosure.table(players)
    report = disclosure.audit_table(matrix)
    paths, direct = _check_matrix(rows, matrix)
    extra = report["opener"]["extra_bits"] + report["responder"]["extra_bits"]
    require(abs(extra - direct) < 1e-10, "Disclosure disagrees with transcript areas")
    require(report["choice_sha256"] == proof["choice_sha256"], "Choice table mismatch")
    require(report["turns"]["max"] == bound["turn_lower_bound"], "Turn bound mismatch")
    return {
        "protocol": PROTOCOL,
        "distinct_transcripts": paths,
        "extra_bits_sum": round(extra, 12),
        "audit": report,
        "mixed": {
            "opener": protocols._mixed((players[0], ordinal.recall), domain),
            "responder": protocols._mixed((ordinal.recall, players[1]), domain),
        },
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("report", type=Path)
    args = cli.parse_args()
    result = run(args.folder)
    if args.report.is_file():
        saved = json.loads(args.report.read_text(encoding="utf-8"))
        require(digest(result) == digest(saved), "Quieter report differs from replay")
    else:
        with args.report.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")
    print("Combined extra bits", result["extra_bits_sum"])
    print("Mean turns", result["audit"]["turns"]["mean"])


if __name__ == "__main__":
    main()
