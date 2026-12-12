"""Prefer offers that also implement the intended deal in seven-turn protocols.

The objective counts pairs requiring a seventh action. Extra disclosure and
mean turns are measured afterwards. Both can move independently of this count.
"""

from collections import Counter, defaultdict
from functools import cache, lru_cache
from itertools import permutations
from math import inf

from examples import seven
from pactloop import certificate
from pactloop.data import IDS, require
from pactloop.disclosure import ACCEPT, WALK


def _assignment(costs):
    """Find a cheapest legal injection of vectors into at most four labels."""
    best = inf, None
    for labels in permutations(range(len(IDS)), len(costs)):
        total = 0
        for i, x in enumerate(labels):
            total += costs[i][x]
            if total >= best[0]:
                break
        if total < best[0]:
            best = total, labels
            if total == 0:
                break
    return best


def _encoder(rows):
    # Keep the expensive searches local to this compilation.
    assign = lru_cache(maxsize=8192)(_assignment)

    @lru_cache(maxsize=8192)
    def costs(vector, senders):
        # A walk or acceptance on turn six ends immediately. Every different
        # positive target requires a counteroffer and a seventh action.
        deals = len(vector) - vector.count(WALK)
        return tuple(
            (deals - vector.count(x)) * len(senders)
            if all(x in seven._ALLOWED[i] for i in senders)
            else inf
            for x in IDS
        )

    def encode(left, right, pending):
        columns = tuple(right)
        accept = pending * len(columns)
        walk = WALK * len(columns)
        groups = defaultdict(list)
        vectors = defaultdict(list)
        for i in sorted(left):
            vector = "".join(map(rows[i].__getitem__, columns))
            if vector == accept:
                groups[ACCEPT].append(i)
            elif vector == walk:
                groups[WALK].append(i)
            else:
                vectors[vector].append(i)
                if len(vectors) > len(IDS):
                    return inf, None
        penalty, labels = assign(tuple(costs(v, tuple(ids)) for v, ids in vectors.items()))
        if labels is None:
            return inf, None
        for x, ids in zip(labels, vectors.values(), strict=True):
            groups[IDS[x]] = ids
        return penalty, groups

    return encode


def _columns(rows, encode, left, right, pending):
    """On turn four, try placements that require fewer seventh actions."""
    groups = defaultdict(list)
    remaining = set()
    for j in right:
        terminal = seven._terminal({rows[i][j] for i in left}, pending)
        if terminal:
            groups[terminal].append(j)
        else:
            remaining.add(j)

    @cache
    def score(columns, x):
        penalty, plan = encode(left, columns, x)
        if plan is not None:
            return penalty, sum(action in IDS for action in plan)
        return None

    penalties = Counter()
    while remaining:
        candidates = []
        for j in remaining:
            placements = []
            for x in seven._ALLOWED[j]:
                result = score((*groups[x], j), x)
                if result:
                    delta = result[0] - penalties[x]
                    placements.append((delta, result[1], -len(groups[x]), x))
            if not placements:
                return inf, None
            delta, labels, _, best = min(placements)
            candidates.append((len(placements), -delta, -labels, j, best, delta))
        _, _, _, j, best, delta = min(candidates)
        groups[best].append(j)
        penalties[best] += delta
        remaining.remove(j)
    return sum(penalties.values()), {x: cols for x, cols in groups.items() if cols}


def _third(rows, encode, left, right, first, pending, passes):
    """Repair the initial split, optionally searching for cheaper transfers."""
    groups = {x: [] for x in IDS}
    for i in sorted(left, key=lambda i: (len(seven._ALLOWED[i]), i)):
        terminal = seven._terminal({rows[i][j] for j in right}, pending)
        if terminal:
            groups.setdefault(terminal, []).append(i)
            continue

        # Use the same initial priority as seven, before either policy repairs it.
        def priority(x, i=i):
            rank = seven._TYPES[i][IDS.index(x)]
            return len(groups[x]) + (first == x) - rank, rank, first != x

        groups[min(seven._ALLOWED[i], key=priority)].append(i)

    @cache
    def solve(senders, x):
        return _columns(rows, encode, senders, right, x) if senders else (0, {})

    costs = {x: solve(tuple(groups[x]), x)[0] for x in IDS}
    for _ in range(max(1, passes)):
        moved = False
        for x in IDS:
            if costs[x] == 0 or (not passes and costs[x] != inf):
                continue
            for i in groups[x].copy():
                smaller, _ = solve(tuple(k for k in groups[x] if k != i), x)
                if smaller == inf:
                    continue
                for y in seven._ALLOWED[i]:
                    if x == y:
                        continue
                    larger, _ = solve((*groups[y], i), y)
                    if smaller + larger < costs[x] + costs[y]:
                        groups[x].remove(i)
                        groups[y].append(i)
                        costs[x], costs[y] = smaller, larger
                        moved = True
                        break
                if not passes and costs[x] != inf:
                    break
        if not moved:
            break
    require(inf not in costs.values(), "Could not construct a seven-turn protocol")
    fourth = {x: solve(tuple(groups[x]), x)[1] for x in IDS}
    return {x: ids for x, ids in groups.items() if ids}, fourth


def _finish(rows, encode, opener, responder, path, left, right):
    _, fifth = encode(left, right, path[-1])
    for prefix, senders in seven._record(opener, path, fifth):
        for j in right:
            target = rows[senders[0]][j]
            action = seven._terminal({target}, prefix[-1]) or target
            responder[prefix, seven._TYPES[j]] = action
            if action in IDS:
                for i in senders:
                    opener[prefix + action, seven._TYPES[i]] = ACCEPT


def build(rows, *, passes=0):
    """Compile a local pair. Zero passes repairs only infeasible groups."""
    require(type(passes) is int and passes >= 0, "Expected a nonnegative pass count")
    certificate.Domain().upper(rows)
    encode = _encoder(rows)
    opener, responder = {}, {}
    opening = seven._opening()
    for first, left in seven._record(opener, "", opening):
        second = defaultdict(list)
        for x, senders in opening.items():
            for j in senders:
                terminal = seven._terminal({rows[i][j] for i in left}, first)
                second[terminal or x].append(j)
        for pair, right in seven._record(responder, first, second):
            third, fourth = _third(rows, encode, left, right, first, pair[-1], passes)
            for prefix, subset in seven._record(opener, pair, third):
                for path, columns in seven._record(responder, prefix, fourth[prefix[-1]]):
                    _finish(rows, encode, opener, responder, path, subset, columns)
    return seven._callback(opener), seven._callback(responder)
