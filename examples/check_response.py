"""Check the hidden and identified partner optima in a strangers report."""

import argparse
import json
from collections import defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path

from pactloop.ordinal import first_allowed, recall
from pactloop.policies import bargain
from pactloop.resolve import resolve

LABELS = "abcd"
MOVES = LABELS + "+-"
ACCEPT, WALK = 4, 5
LIMIT = 8
SIDES = ("opener", "responder")
FIELDS = ("efficient", "deals", "own_top", "peer_top", "actions")
GUEST_HASH = "d3a7019f677d991d8630d5a2ea71eace5c4e76b455c6e19964695abc578a404d"
ORDERS = tuple(
    v
    for v in product(range(5), repeat=4)
    if any(v) and set(v) | {0} == set(range(max(v) + 1))
)
# The lowest digit counts unused turns. Even across all games it cannot carry.
BASE = 10_000_000


def _same(actual, expected, where):
    if type(actual) is not type(expected) or actual != expected:
        raise ValueError(f"{where}: computed {actual!r}, recorded {expected!r}")


def _hash(obj):
    data = json.dumps(obj, sort_keys=True, allow_nan=False)
    return sha256(data.encode()).hexdigest()


def _rewards(own, peer):
    """Scan own ranks downwards, keeping every tie on the Pareto frontier."""
    common = [k for k in range(4) if own[k] and peer[k]]
    row = [None] * 4
    best_above = 0
    for level in sorted({own[k] for k in common}, reverse=True):
        group = [k for k in common if own[k] == level]
        best_here = max(peer[k] for k in group)
        for k in group:
            efficient = peer[k] == best_here and best_here > best_above
            top_self = own[k] == max(own[j] for j in common)
            top_peer = peer[k] == max(peer[j] for j in common)
            row[k] = (((efficient * BASE + 1) * BASE + top_self) * BASE + top_peer) * BASE
        best_above = max(best_above, best_here)
    return row


def _counts(value, games):
    result = {}
    for field in reversed(FIELDS):
        value, result[field] = divmod(value, BASE)
    _same(value, 0, "objective overflow")
    result["actions"] = LIMIT * games - result["actions"]
    return result


def _move(policy, values, prefix):
    """Build a fresh observation and reject any invalid or unauthorized move."""
    action = policy(
        {
            "phase": "initial",
            "seat": len(prefix) % 2,
            "pending": LABELS[prefix[-1]] if prefix else None,
            "options": [{"id": LABELS[i], "utility": v} for i, v in enumerate(values)],
            "history": [
                {
                    "phase": "initial",
                    "seat": i % 2,
                    "action": {"kind": "offer", "option": LABELS[k]},
                }
                for i, k in enumerate(prefix)
            ],
        }
    )
    if action == {"kind": "walk"}:
        return WALK
    if action == {"kind": "accept"} and prefix and values[prefix[-1]]:
        return ACCEPT
    for k, value in enumerate(values):
        if value and action == {"kind": "offer", "option": LABELS[k]}:
            return k
    raise ValueError(f"Illegal partner action {action!r} after {prefix}")


def _expand(worlds, seat):
    """List all public prefixes breadth first, recording explicit world numbers."""
    layer = {(): list(range(len(worlds)))}
    nodes, moves, branches = {}, {}, {}
    for turn in range(LIMIT):
        following = {}
        for h, ids in layer.items():
            nodes[h] = ids
            if turn % 2 == seat:
                if turn + 1 < LIMIT:
                    for k in range(4):
                        following[h + (k,)] = ids
                continue
            moves[h] = {w: _move(*worlds[w], h) for w in ids}
            groups = defaultdict(list)
            for w, action in moves[h].items():
                if action < ACCEPT and turn + 1 < LIMIT:
                    groups[h + (action,)].append(w)
            branches[h] = list(groups)
            following.update(groups)
        layer = following
    return nodes, moves, branches


def _optimize(own, seat, table, nodes, moves, branches):
    """Evaluate all legal actions in reverse layer order for one private type."""
    offers = sorted((k for k in range(4) if own[k]), key=lambda k: (-own[k], k))
    value, policy = {}, {}
    for h in reversed(nodes):
        if any(not own[k] for k in h[seat::2]):
            continue
        slack = LIMIT - len(h) - 1
        if h in moves:
            children = branches[h]
            finished = len(nodes[h]) - sum(len(nodes[c]) for c in children)
            value[h] = slack * finished + sum(value[c] for c in children)
            value[h] += sum(table[w][h[-1]] for w, a in moves[h].items() if a == ACCEPT)
            continue
        # A final offer times out and loses a tie to walking.
        stop = slack * len(nodes[h])
        candidates = [(stop, WALK)]
        if h and own[h[-1]]:
            reward = sum(table[w][h[-1]] for w in nodes[h])
            candidates.append((stop + reward, ACCEPT))
        for k in offers:
            candidates.append((value[h + (k,)] if slack else 0, k))
        value[h], policy[h] = max(candidates, key=lambda pair: pair[0])
    return value[()], policy


def _text(path):
    return "".join(MOVES[k] for k in path)


def _replay(policy, moves, table, live, histories):
    """Roll out each world to recover the reachable plan and transcript hashes."""
    totals = [0] * len(histories)
    types_per_peer = len(table) // len(histories)
    for w, rewards in enumerate(table):
        peer = w // types_per_peer
        h = ()
        for _ in range(LIMIT):
            if h in moves:
                action = moves[h][w]
            else:
                action = policy[h]
                live[_text(h)] = MOVES[action]
            if action == ACCEPT:
                totals[peer] += rewards[h[-1]]
            h += (action,)
            if action >= ACCEPT:
                break
        histories[peer].append(_text(h))
        totals[peer] += LIMIT - len(h)
    return totals


def compute(policies, types=ORDERS):
    """Optimize one shared plan per type and seat. A singleton reveals identity."""
    worlds = list(product(policies, types))
    if not worlds or LIMIT * len(worlds) * len(types) >= BASE:
        raise ValueError("Unsupported population size")
    rows = {p.__name__: {} for p in policies}
    plans = []
    for seat, side in enumerate(SIDES):
        nodes, moves, branches = _expand(worlds, seat)
        totals = [0] * len(policies)
        histories = [[] for _ in policies]
        for own in types:
            table = [_rewards(own, other) for other in types] * len(policies)
            best, policy = _optimize(own, seat, table, nodes, moves, branches)
            live = {}
            scores = _replay(policy, moves, table, live, histories)
            _same(sum(scores), best, f"replay for {own}, {side}")
            plans.append([own, seat, live])
            for i, score in enumerate(scores):
                totals[i] += score
        for i, p in enumerate(policies):
            row = _counts(totals[i], len(types) ** 2)
            row["histories_sha256"] = _hash(histories[i])
            rows[p.__name__][side] = row
    return _hash(sorted(plans)), rows


def _check_pool(name, policies, report):
    peers = {p.__name__ for p in policies}
    _same(set(report["by_peer"]), peers, f"{name} policies")
    _same(set(report["known_peer_sha256"]), peers, f"{name} individual plans")
    games = 2 * len(policies) * len(ORDERS) ** 2
    _same(games, report["ordered_games"], f"{name} games")
    shared, refit = compute(policies)
    _same(shared, report["refit_sha256"], f"{name} shared plan")
    identified = {}
    for p in policies:
        fingerprint, rows = compute([p])
        _same(
            fingerprint,
            report["known_peer_sha256"][p.__name__],
            f"{name} {p.__name__} plan",
        )
        identified.update(rows)
    result = {}
    for label, rows in (("refit", refit), ("identified", identified)):
        totals = dict.fromkeys(FIELDS, 0)
        for peer, sides in rows.items():
            for side, row in sides.items():
                saved = report["by_peer"][peer][side][label]
                for field, count in row.items():
                    _same(count, saved[field], f"{name}/{peer}/{side}/{label}/{field}")
                for field in FIELDS:
                    totals[field] += row[field]
        for field, count in totals.items():
            _same(count, report["scores"][label][field], f"{name}/{label}/{field}")
        result[label] = totals
    return result


def verify(report):
    _same("pactloop/strangers-1", report["protocol"], "protocol")
    _same(len(ORDERS), 149, "ordinal types")
    _same(
        sha256(Path(__file__).with_name("guests.py").read_bytes()).hexdigest(),
        GUEST_HASH,
        "guest file",
    )
    _same(GUEST_HASH, report["guest_code_sha256"], "guest commitment")
    from .guests import GUESTS

    pools = {
        "development": (bargain, first_allowed, recall, resolve),
        "guests": tuple(GUESTS.values()),
    }
    return {k: _check_pool(k, policies, report[k]) for k, policies in pools.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        result = verify(json.loads(args.report.read_bytes()))
    except (KeyError, TypeError, ValueError, OSError) as error:
        parser.error(f"Verification failed: {error}")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
