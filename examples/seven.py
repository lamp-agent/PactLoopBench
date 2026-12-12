"""Compile a public ordinal choice table into two local, seven-turn policies.

This heuristic is for paired use with the supplied four-option certificate.
Offers carry information. A shorter transcript need not reveal less.
"""

from collections import defaultdict
from functools import cache
from itertools import permutations

from pactloop import certificate, ordinal
from pactloop.data import IDS, require
from pactloop.disclosure import ACCEPT, WALK

_TYPES = ordinal.profiles()
_ALLOWED = [tuple(x for x, rank in zip(IDS, v, strict=True) if rank) for v in _TYPES]


def _terminal(targets, pending):
    """Can this type finish without knowing which peer remains?"""
    if targets == {pending}:
        return ACCEPT
    if targets == {WALK}:
        return WALK
    return None


def _opening():
    groups = {x: [] for x in IDS}
    for i in sorted(range(len(_TYPES)), key=lambda i: -len(_ALLOWED[i])):
        ranks = _TYPES[i]
        tops = [x for x in _ALLOWED[i] if ranks[IDS.index(x)] == max(ranks)]
        groups[min(tops, key=lambda x: len(groups[x]))].append(i)
    return groups


def _encode(rows, left, right, pending):
    """Turn five. Distinguish remaining outcome vectors by authorized offers."""
    groups = defaultdict(list)
    vectors = defaultdict(list)
    for i in sorted(left):
        vector = tuple(rows[i][j] for j in right)
        terminal = _terminal(set(vector), pending)
        if terminal:
            groups[terminal].append(i)
        else:
            vectors[vector].append(i)
    # At most 4! assignments. Every sender in a group must permit its symbol.
    for labels in permutations(IDS, len(vectors)):
        trial = dict(zip(labels, vectors.values(), strict=True))
        if all(x in _ALLOWED[i] for x, senders in trial.items() for i in senders):
            return dict(groups) | trial
    return None


def _columns(rows, left, right, pending):
    """Turn four. Assign the most constrained responder type first."""
    groups = defaultdict(list)
    remaining = set()
    for j in right:
        terminal = _terminal({rows[i][j] for i in left}, pending)
        if terminal:
            groups[terminal].append(j)
        else:
            remaining.add(j)

    @cache
    def cost(x, columns):
        plan = _encode(rows, left, columns, x)
        return None if plan is None else sum(label in IDS for label in plan)

    while remaining:
        candidates = []
        for j in remaining:
            possible = []
            for x in _ALLOWED[j]:
                count = cost(x, (*groups[x], j))
                if count is not None:
                    possible.append((count, -len(groups[x]), x))
            if not possible:
                return None
            # Prioritize difficult columns. Prefer placements that leave more
            # turn-five labels free, then pack into the larger existing group.
            count, _, best = min(possible)
            candidates.append((len(possible), -count, j, best))
        _, _, j, best = min(candidates)
        groups[best].append(j)
        remaining.remove(j)
    return {x: columns for x, columns in groups.items() if columns}


def _repair(rows, groups, x, right):
    """Try moving one sender out of a failed turn-three group."""
    for i in groups[x]:
        smaller = [k for k in groups[x] if k != i]
        if _columns(rows, smaller, right, x) is None:
            continue
        for y in _ALLOWED[i]:
            if y != x and _columns(rows, groups[y] + [i], right, y) is not None:
                groups[x].remove(i)
                groups[y].append(i)
                return
    raise ValueError("No seven-turn construction found by this heuristic")


def _third(rows, left, right, first, pending):
    groups = {x: [] for x in IDS}
    for i in sorted(left, key=lambda i: (len(_ALLOWED[i]), i)):
        terminal = _terminal({rows[i][j] for j in right}, pending)
        if terminal:
            groups.setdefault(terminal, []).append(i)
            continue

        # Balance group sizes, favor high ranks and penalize a repeated signal.
        def priority(x, i=i):
            rank = _TYPES[i][IDS.index(x)]
            return len(groups[x]) + (first == x) - rank, rank, first != x

        groups[min(_ALLOWED[i], key=priority)].append(i)

    for x in IDS:
        if groups[x] and _columns(rows, groups[x], right, x) is None:
            _repair(rows, groups, x, right)
    return {x: senders for x, senders in groups.items() if senders}


def _record(table, prefix, groups):
    """Write local decisions, yielding only the branches that continue."""
    require(groups is not None, "No seven-turn construction found by this heuristic")
    for action, senders in groups.items():
        for i in senders:
            table[prefix, _TYPES[i]] = action
        if action in IDS:
            yield prefix + action, senders


def _finish(rows, opener, responder, prefix, left, right):
    fifth = _encode(rows, left, right, prefix[-1])
    for history, senders in _record(opener, prefix, fifth):
        for j in right:
            # All senders behind the same fifth offer have the same vector.
            target = rows[senders[0]][j]
            action = _terminal({target}, history[-1]) or target
            responder[history, _TYPES[j]] = action
            if action in IDS:
                for i in senders:
                    opener[history + action, _TYPES[i]] = ACCEPT


def _callback(table):
    def decide(view):
        values = {item["id"]: item["utility"] for item in view["options"]}
        own = ordinal.dense(tuple(values[x] for x in IDS))
        history = "".join(
            t["action"]["option"]
            for t in view["history"]
            if t["phase"] == view["phase"] and t["action"]["kind"] == "offer"
        )
        action = table.get((history, own), WALK)
        if action == ACCEPT:
            return {"kind": "accept"}
        if action == WALK:
            return {"kind": "walk"}
        return {"kind": "offer", "option": action}

    return decide


def build(rows):
    """Return opener and responder callbacks. Missing off-protocol paths walk."""
    certificate.Domain().upper(rows)
    opener, responder = {}, {}
    opening = _opening()
    for first, left in _record(opener, "", opening):
        second = defaultdict(list)
        for x, senders in opening.items():
            for j in senders:
                terminal = _terminal({rows[i][j] for i in left}, first)
                second[terminal or x].append(j)
        for pair, right in _record(responder, first, second):
            third = _third(rows, left, right, first, pair[-1])
            for prefix, subset in _record(opener, pair, third):
                fourth = _columns(rows, subset, right, prefix[-1])
                for path, columns in _record(responder, prefix, fourth):
                    _finish(rows, opener, responder, path, subset, columns)
    return _callback(opener), _callback(responder)
