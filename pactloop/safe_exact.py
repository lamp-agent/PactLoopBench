"""Certify the optimum for safe retention of eight approvals in 16 states.

Run with python -m pactloop.safe_exact. The proof is in docs/safe-exact.md.
An input and a mask are eight-bit integers. A set of inputs is a 256-bit
integer, with bit x indicating membership of input x.
"""

import json
from collections import Counter, defaultdict
from itertools import chain, combinations_with_replacement, permutations, product
from math import comb

from . import safe_bound as bounds

BOOK = (0, 3, 4, 8, 12, 29, 42, 48, 51, 82, 97, 133, 152, 192, 202, 228)
MASKS = tuple(tuple(x for x in range(256) if x.bit_count() == k) for k in range(9))
LEVEL = tuple(sum(1 << x for x in level) for level in MASKS)
COVER = tuple(sum(1 << x for x in range(256) if x & m == m) for m in range(256))


def _profiles(target):
    """Use the previous coverage lemma, before any distinguished-bit refinements."""
    groups = defaultdict(list)
    for sizes in combinations_with_replacement(range(1, 9), 15):
        counts = tuple(sizes.count(k) for k in range(9))
        if any(a > comb(8, k) for k, a in enumerate(counts)):
            continue
        if bounds._union_bound(counts) < target:
            continue
        layers = tuple(bounds._layers(counts))
        if sum(bounds._total(8, layer) for layer in layers) < target:
            continue
        high = tuple(
            sum(bounds._cover(8, j, layer[: j + 1]) for layer in layers)
            for j in range(5, 9)
        )
        groups[counts[2], counts[1]].append((counts, high))
    return groups


def _rename(mask, permutation):
    return sum(bit for original, bit in permutation.items() if original & mask)


def _relabelings(edges, *, canonical):
    """Relabel vertices only within equal degree and neighbor-degree classes."""
    neighbors = {v: [e ^ v for e in edges if v & e] for v in MASKS[1]}
    colors = defaultdict(list)
    for v, adjacent in neighbors.items():
        if adjacent or not canonical:
            colors[tuple(sorted(len(neighbors[w]) for w in adjacent))].append(v)
    groups = [colors[c] for c in sorted(colors)]
    original = tuple(chain.from_iterable(groups))
    target = MASKS[1][: len(original)] if canonical else original
    for order in product(*(permutations(group) for group in groups)):
        mapping = dict(zip(chain.from_iterable(order), target, strict=True))
        renamed = tuple(sorted(_rename(e, mapping) for e in edges))
        if canonical:
            yield renamed
        elif edges == renamed:
            yield mapping


def _graphs(max_edges):
    """Every next graph is a one-edge extension of some previous representative."""
    current = {()}
    yield current
    for _ in range(max_edges):
        current = {
            min(_relabelings(edges + (edge,), canonical=True))
            for edges in current
            for edge in MASKS[2]
            if edge not in edges
        }
        yield current


def _marks(edges, sizes):
    """Represent singletons by a vertex subset and keep its stabilizer."""
    autos = tuple(_relabelings(edges, canonical=False))
    for size in sizes:
        seen = set()
        for mark in MASKS[size]:
            if mark in seen:
                continue
            stabilizer = []
            for mapping in autos:
                image = _rename(mark, mapping)
                seen.add(image)
                if image == mark:
                    stabilizer.append(mapping)
            yield mark, stabilizer


def _eligible(weighted, count, needed):
    """Keep options that can reach needed with the best count-1 companions."""
    ranked = sorted(weighted, reverse=True)
    if len(ranked) < count:
        return ()
    cutoff = needed - sum(w for w, _ in ranked[: count - 1])
    return tuple(x for w, x in ranked if w >= cutoff)


def _quad_pool(holes, missing5, count, needed):
    """Compute all 70 initial quad weights in parallel using three bit planes."""
    # Nested holes give possible scores 0..3. Their parity is the low bit.
    one, two, three = holes
    low, mid, high = one ^ two ^ three, two, 0
    for bit in MASKS[1]:
        # A four-set missing bit i gains one if adjoining i hits a missing five-set.
        add = (missing5 >> bit) & LEVEL[4] & ~COVER[bit]
        carry = low & add
        low ^= add
        high ^= mid & carry
        mid ^= carry
    # At most three holes and four extensions per mask. Work down from weight 7.
    budget = needed
    left = count - 1
    keep = 0
    for weight in range(7, -1, -1):
        if not left and weight < budget:
            break
        candidates = (high if weight & 4 else ~high) & (mid if weight & 2 else ~mid)
        candidates &= (low if weight & 1 else ~low) & LEVEL[4]
        used = min(left, candidates.bit_count())
        left -= used
        budget -= used * weight
        if not left and weight < budget:
            return ()
        keep |= candidates
    if keep.bit_count() < count:
        return ()
    return tuple(x for x in MASKS[4] if (keep >> x) & 1)


class _Search:
    def __init__(self, edges, mark, stabilizer, target, stats):
        self.target = target
        self.stats = stats
        self.stabilizer = stabilizer
        self.orbits = {}
        pairs = 0
        for edge in edges:
            pairs |= COVER[edge]
        either = pairs
        for bit in MASKS[1]:
            if mark & bit:
                either |= COVER[bit]
        self.low = (
            mark.bit_count()
            + len(edges)
            + (either & (LEVEL[2] | LEVEL[3])).bit_count()
            + (pairs & LEVEL[3]).bit_count()
        )
        self.missing_one = LEVEL[4] & ~either
        self.missing_two = LEVEL[4] & ~pairs
        self.gain3 = {x: 3 - ((either >> x) & 1) - ((pairs >> x) & 1) for x in MASKS[3]}

    def check(self, counts, high):
        self.counts = counts
        triples, self.q, self.u, self.v = counts[3:7]
        self.h5, self.h6, h7, h8 = high
        # Reserve all three lower thresholds at size four and q fourth hits.
        score = self.low + 210 + self.q + h7 + h8
        self._triples(MASKS[3], triples, score, 0, root=True)

    def _triples(self, pool, left, score, covered, *, root=False):
        if not left:
            self._finish_triples(score, covered)
            return
        # Even if quads fill q holes in each layer, triples must cover the rest.
        gap2 = max(0, (self.missing_two & ~covered).bit_count() - self.q)
        gap3 = max(0, (LEVEL[4] & ~covered).bit_count() - self.q)
        need = self.target - score - self.h5 - self.h6 + gap2 + gap3
        # Each triple belongs to five four-sets. Once a layer is full,
        # additional hits there cannot compensate for holes in another layer.
        if root:
            best3 = sum(sorted(self.gain3.values(), reverse=True)[:left])
            if best3 + min(gap2, 5 * left) + min(gap3, 5 * left) < need:
                return
        weighted = []
        for x in pool:
            new = COVER[x] & LEVEL[4] & ~covered
            gain = self.gain3[x] + new.bit_count() + (new & self.missing_two).bit_count()
            weighted.append((gain, x))
        pool = _eligible(weighted, left, need)
        while len(pool) >= left:
            x = pool[0]
            self._triples(pool[1:], left - 1, score + self.gain3[x], covered | COVER[x])
            if root:
                # Branching on x includes completions containing other orbit members.
                if x not in self.orbits:
                    self.orbits[x] = {_rename(x, p) for p in self.stabilizer}
                pool = tuple(y for y in pool if y not in self.orbits[x])
            else:
                pool = pool[1:]

    def _finish_triples(self, score, covered):
        self.stats["triple_leaves"] += 1
        holes = (
            self.missing_one & ~covered,
            self.missing_two & ~covered,
            LEVEL[4] & ~covered,
        )
        n1, n2, n3 = (h.bit_count() for h in holes)
        missing5 = LEVEL[5] & ~covered
        maximum5 = (
            112
            + 4 * self.q
            + 2 * self.u
            + min(56, 56 - missing5.bit_count() + 4 * self.q + self.u)
        )
        need = self.target - score - min(self.h5, maximum5) - self.h6
        if need + sum(max(0, n - self.q) for n in (n1, n2, n3)) > 0:
            return
        score -= n1 + n2 + n3
        # For size five, reserve all of layers 1 and 2, at most 4q+u in
        # layer 4 and u in layer 5. Each quint can also fill one layer-3 hole.
        baseline5 = 112 + 4 * self.q + 3 * self.u + 56 - missing5.bit_count()
        need = self.target - score - self.h6 - baseline5
        if not self.q:
            self._quads((), 0, score, missing5, 0, {})
            return
        pool = _quad_pool(holes, missing5, self.q, need)
        if pool:
            gain4 = {x: sum((h >> x) & 1 for h in holes) for x in pool}
            self._quads(pool, self.q, score, missing5, 0, gain4)

    def _quads(self, pool, left, score, missing5, covered, gain4):
        self.stats["quad_nodes"] += 1
        u, v = self.u, self.v
        # At size five, layer 4 gains at most four per remaining quad.
        layer4 = min(56, (LEVEL[5] & covered).bit_count() + 4 * left + u)
        layer3 = min(56, 56 - missing5.bit_count() + u)
        high5 = 112 + u + layer3 + layer4
        # At size six, higher masks add at most 3u+v, 3u+v, v to layers 4..6.
        high6 = 84 + (LEVEL[6] & covered).bit_count() + 6 * u + 3 * v
        if not left:
            self.stats["quad_leaves"] += 1
            if score + min(self.h5, high5) + min(self.h6, high6) >= self.target:
                raise AssertionError(f"Unresolved profile {self.counts}")
            return
        need = self.target - score - high5 - high6
        useful = missing5 | (LEVEL[6] & ~covered)
        weighted = [(gain4[x] + (COVER[x] & useful).bit_count(), x) for x in pool]
        pool = _eligible(weighted, left, need)
        for i in range(len(pool) - left + 1):
            x = pool[i]
            self._quads(
                pool[i + 1 :],
                left - 1,
                score + gain4[x],
                missing5 & ~COVER[x],
                covered | COVER[x],
                gain4,
            )


def verify():
    """Check an attainable code and exclude every strictly higher reward."""
    if len(set(BOOK)) != 16 or 0 not in BOOK or not all(0 <= x < 256 for x in BOOK):
        raise AssertionError("Invalid codebook")
    reward = sum(max(m.bit_count() for m in BOOK if m & x == m) for x in range(256))
    target = reward + 1
    groups = _profiles(target)
    stats = Counter(
        size_profiles=sum(map(len, groups.values())),
        marked_graphs=0,
        triple_leaves=0,
        quad_nodes=0,
        quad_leaves=0,
    )
    graph_counts = []
    for e, graphs in enumerate(_graphs(max(k for k, _ in groups))):
        graph_counts.append(len(graphs))
        sizes = sorted(s for k, s in groups if e == k)
        if not sizes:
            continue
        for edges in sorted(graphs):
            for mark, stabilizer in _marks(edges, sizes):
                stats["marked_graphs"] += 1
                search = _Search(edges, mark, stabilizer, target, stats)
                for counts, high in groups[e, mark.bit_count()]:
                    search.check(counts, high)
    return dict(
        optimum=reward,
        excluded_target=target,
        masks=list(BOOK),
        graphs_by_edges=graph_counts,
        **stats,
    )


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
