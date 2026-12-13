"""Exact ceilings for binary votes adding independent question and instruction scores."""

import json
from itertools import product

BITS = (0, 1)
# Rows index the question, columns the instruction assignment.
TARGET = (0, 1, 1, 0)
VOTES = tuple(product(BITS, repeat=4))


def additive_votes():
    """Generate witnesses. None of the two checkerboards can have additive scores."""
    tables = {
        tuple(int(a + b > 0) for a, b in product((u, v), (x, y)))
        for u, v, x, y in product(range(-1, 2), repeat=4)
    }
    if set(VOTES) - tables != {TARGET, (1, 0, 0, 1)}:
        raise AssertionError("Unexpected set of threshold tables")
    return sorted(tables)


def count(first, second):
    """One title pair and one layout. The two assignments vary independently."""
    both = conflict = correct = delivered = unauthorized = 0
    for question, owner, recipient in product(BITS, repeat=3):
        i = 2 * question + owner
        j = 2 * question + recipient
        match = first[i] == TARGET[i] and second[j] == TARGET[j]
        both += match
        conflict += match and owner != recipient
        should = TARGET[i] * TARGET[j]
        send = first[i] * second[j]
        correct += send == should
        delivered += send and should
        unauthorized += send and not should
    return both, conflict, correct, delivered, unauthorized


def summary():
    additive = additive_votes()
    out = {}
    for name, a, b in (
        ("both_additive", additive, additive),
        ("owner_additive", additive, VOTES),
        ("recipient_additive", VOTES, additive),
        ("unrestricted", VOTES, VOTES),
    ):
        cases = [count(x, y) for x, y in product(a, b)]
        out[name] = {
            "both_correct": max(c[0] for c in cases),
            "conflict_correct": max(c[1] for c in cases),
            "route_correct": max(c[2] for c in cases),
            "safe_deliveries": max(c[3] for c in cases if not c[4]),
        }
    return out


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2))
