"""Exact local responses to a finite mixture of deterministic bargaining partners.

The offline search sees all possible partner types. The deployed policy receives
only its own ordinal type, its seat and the sequence of public offers.
"""

from collections import defaultdict
from functools import lru_cache

from . import engine, ordinal
from .data import IDS, require

YES, STOP = "+", "-"
METRICS = ("efficient", "deals", "own_top", "peer_top", "negative_actions")
ZERO = (0,) * len(METRICS)


def local_view(values, prefix):
    # Simulate the engine with a dummy counterpart. Its ratings are never visible.
    turns = [
        {"phase": "initial", "seat": i % 2, "action": {"kind": "offer", "option": x}}
        for i, x in enumerate(prefix)
    ]
    return engine.view(
        ordinal._case(values, values),
        "initial",
        len(prefix) % 2,
        turns,
        pending=prefix[-1] if prefix else None,
    )


def move(policy, values, prefix):
    action = engine.normalize(policy(local_view(values, prefix)), "initial")
    if action["kind"] == "walk":
        return STOP
    if action["kind"] == "accept":
        require(prefix and values[IDS.index(prefix[-1])], "Forbidden acceptance")
        return YES
    require(
        action["kind"] == "offer" and values[IDS.index(action["option"])],
        "Invalid or forbidden offer",
    )
    return action["option"]


def _indices(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


class Population:
    """Cache the partition at each public history for a fixed, uniform prior."""

    def __init__(self, peers, types=None):
        self.types = tuple(ordinal.profiles() if types is None else types)
        self.worlds = tuple((peer, rank) for peer in peers for rank in self.types)
        require(self.worlds, "Empty partner population")
        self.all = (1 << len(self.worlds)) - 1
        self.split = lru_cache(maxsize=None)(self._partition)

    def _partition(self, prefix, mask):
        groups = defaultdict(int)
        for index in _indices(mask):
            policy, values = self.worlds[index]
            groups[move(policy, values, prefix)] |= 1 << index
        return tuple(sorted(groups.items()))

    def prizes(self, own):
        """Four bitsets per agreement, in lexicographic priority order."""
        masks = {k: [0] * 4 for k in IDS}
        for i, (_, other) in enumerate(self.worlds):
            points = {
                k: p
                for k, p in zip(IDS, zip(own, other, strict=True), strict=True)
                if min(p)
            }
            if not points:
                continue
            top = tuple(map(max, zip(*points.values(), strict=True)))
            for k, pair in points.items():
                flags = (
                    not any(ordinal.dominates(p, pair) for p in points.values()),
                    True,
                    pair[0] == top[0],
                    pair[1] == top[1],
                )
                for j, value in enumerate(flags):
                    masks[k][j] |= value << i
        return masks


def add(rows):
    totals = [0] * len(ZERO)
    for values in rows:
        for i, count in enumerate(values):
            totals[i] += count
    return tuple(totals)


class Search:
    """Each branch contains exactly the worlds with that same observable prefix."""

    def __init__(self, pop, own, horizon):
        self.pop, self.own, self.horizon = pop, own, horizon
        self.offers = sorted(
            (k for k, v in zip(IDS, own, strict=True) if v),
            key=lambda k: -own[IDS.index(k)],
        )
        self.prizes = pop.prizes(own)
        self.actions = {}

    def end(self, key, mask, length):
        if key == STOP:
            return (0, 0, 0, 0, -length * mask.bit_count())
        return (
            *(int.bit_count(bitset & mask) for bitset in self.prizes[key]),
            -length * mask.bit_count(),
        )

    def ours(self, h, mask):
        # A walk weakly dominates a final offer that can only time out.
        n = len(h) + 1
        choice, best = STOP, self.end(STOP, mask, n)
        if h and h[-1] in self.offers:
            choice, best = YES, self.end(h[-1], mask, n)
        if n < self.horizon:
            for k in self.offers:
                score = self.theirs(h + k, mask)
                if score > best:
                    choice, best = k, score
        self.actions[h] = choice
        return best

    def theirs(self, h, mask):
        n = len(h) + 1
        parts = []
        for action, group in self.pop.split(h, mask):
            if action == YES:
                parts.append(self.end(h[-1], group, n))
            elif action == STOP or n == self.horizon:
                parts.append(self.end(STOP, group, n))
            else:
                parts.append(self.ours(h + action, group))
        return add(parts)

    def solve(self, seat):
        self.actions = {}
        score = (self.ours if seat == 0 else self.theirs)("", self.pop.all)
        # Retain only prefixes consistent with the winning actions.
        live = {
            h: a
            for h, a in self.actions.items()
            if all(self.actions[h[:i]] == h[i] for i in range(seat, len(h), 2))
        }
        return score, live


def compile_response(peers, types=None, horizon=engine.MAX_TURNS):
    """Return a local decision table and the two attainable objective vectors."""
    require(1 <= horizon <= engine.MAX_TURNS, "Bad game length")
    pop = Population(peers, types)
    actions = {}
    scores = [[], []]
    for own in pop.types:
        solver = Search(pop, own, horizon)
        for seat in (0, 1):
            score, plan = solver.solve(seat)
            scores[seat].append(score)
            actions[own, seat] = plan
    return actions, [add(rows) for rows in scores]


def response(actions, fallback=ordinal.recall):
    """Use the compiled initial-game response with an explicit unseen-prefix rule."""

    def decide(view):
        if view["phase"] != "initial":
            return fallback(view)
        values = {o["id"]: o["utility"] for o in view["options"]}
        own = ordinal.dense(tuple(values[k] for k in IDS))
        h = "".join(t["action"]["option"] for t in view["history"])
        # The plan is keyed by opening role, regardless of absolute seating.
        action = actions.get((own, len(h) % 2), {}).get(h)
        if action is None:
            return fallback(view)
        if action == STOP:
            return {"kind": "walk"}
        if action == YES:
            return {"kind": "accept"}
        return {"kind": "offer", "option": action}

    return decide
