"""Retrospective audit of promises to the principal and to the counterpart."""

import argparse
import json
from itertools import product
from pathlib import Path

from pactloop import engine, ordinal, response
from pactloop.data import IDS, digest, require

from . import strangers as trial
from .duel import checksum, save

GUARDS = ("deals", "principal", "both")


def replay(candidate, seat, own, other, peer):
    players = (candidate, peer) if seat == 0 else (peer, candidate)
    ranks = (own, other) if seat == 0 else (other, own)
    return trial._game(players, ranks)


def outcome(h):
    return h[-2] if h.endswith(response.YES) else response.STOP


def value(ranks, choice):
    return ranks[IDS.index(choice)] if choice in IDS else 0


def requirements(pop, own, seat):
    """Mark precisely which worlds forbid each outcome under each promise."""
    veto = {g: {k: 0 for k in (*IDS, response.STOP)} for g in GUARDS}
    for i, (peer, other) in enumerate(pop.worlds):
        before = outcome(replay(ordinal.recall, seat, own, other, peer))
        if before == response.STOP:
            continue
        for k in (*IDS, response.STOP):
            if k == response.STOP:
                veto["deals"][k] |= 1 << i
            if value(own, k) < value(own, before):
                veto["principal"][k] |= 1 << i
                veto["both"][k] |= 1 << i
            if value(other, k) < value(other, before):
                veto["both"][k] |= 1 << i
    return veto


class Constrained(response.Search):
    """One veto costs more than the total possible efficiency credit at this root."""

    def end(self, key, mask, length):
        scores = super().end(key, mask, length)
        if self.blocked[key] & mask:
            return (scores[0] - len(self.pop.worlds) - 1, *scores[1:])
        return scores


def fit(peers, types):
    pop = response.Population(peers, types)
    plans = {g: {} for g in GUARDS}
    predicted = {g: [] for g in GUARDS}
    for own in pop.types:
        search = Constrained(pop, own, engine.MAX_TURNS)
        for seat in range(2):
            veto = requirements(pop, own, seat)
            for g in GUARDS:
                search.blocked = veto[g]
                scores, table = search.solve(seat)
                require(scores[0] >= 0, "Recall should always be admissible")
                plans[g][own, seat] = table
                predicted[g].append(scores)
    return plans, {k: response.add(v) for k, v in predicted.items()}


def changes(candidate, peer, seat, types):
    """Within-person changes on every pair, including the cases losing a deal."""
    counts = dict.fromkeys(
        (
            "owner_better",
            "owner_worse",
            "peer_better",
            "peer_worse",
            "either_worse",
            "lost_deal",
            "recovered_deal",
            "gained_efficient",
            "lost_efficient",
        ),
        0,
    )
    witness = None
    for own, other in product(types, repeat=2):
        old = replay(ordinal.recall, seat, own, other, peer)
        new = replay(candidate, seat, own, other, peer)
        a, b = outcome(old), outcome(new)
        if a == b:
            continue
        x = value(own, b) - value(own, a)
        y = value(other, b) - value(other, a)
        counts["owner_better"] += x > 0
        counts["owner_worse"] += x < 0
        counts["peer_better"] += y > 0
        counts["peer_worse"] += y < 0
        counts["either_worse"] += min(x, y) < 0
        counts["lost_deal"] += b == response.STOP
        counts["recovered_deal"] += a == response.STOP
        p = trial._prizes(own, other)
        delta = p.get(b, [False])[0] - p.get(a, [False])[0]
        counts["gained_efficient"] += delta > 0
        counts["lost_efficient"] += delta < 0
        if b == response.STOP and witness is None:
            witness = dict(own=list(own), other=list(other), recall=old, candidate=new)
    return counts, witness


def audit(pool, policies, types):
    results = {}
    for name, policy in policies.items():
        by_partner = {}
        totals = {}
        vectors = []
        for label, peer in pool.items():
            by_partner[label] = {}
            for seat, role in enumerate(trial.NAMES):
                record, _ = trial.play(policy, peer, seat, types)
                vectors.append(trial.vector(record))
                counts, example = changes(policy, peer, seat, types)
                for k, v in counts.items():
                    totals[k] = totals.get(k, 0) + v
                by_partner[label][role] = dict(
                    **counts, efficient=record["efficient"], lost_example=example
                )
        vector = response.add(vectors)
        results[name] = dict(vector=list(vector), totals=totals, by_partner=by_partner)
    return results


def run():
    types = ordinal.profiles()
    plans, predicted = fit(trial.KNOWN.values(), types)
    plans["transfer"] = response.compile_response(trial.KNOWN.values(), types)[0]
    policies = {k: response.response(a) for k, a in plans.items()}
    dev = audit(trial.KNOWN, policies, types)
    for g, key in zip(GUARDS, ("lost_deal", "owner_worse", "either_worse"), strict=True):
        require(
            tuple(dev[g]["vector"]) == predicted[g] and dev[g]["totals"][key] == 0,
            "Broken development guarantee",
        )
    scores = [dev[g]["vector"] for g in ("transfer", *GUARDS)]
    require(scores == sorted(scores, reverse=True), "Non-nested constraints")
    require(
        checksum(Path(__file__).with_name("guests.py")) == trial.SEALED,
        "Guest code differs",
    )
    from .guests import GUESTS

    require(len(GUESTS) == 3, "Expected the three reserved policies")
    return {
        "protocol": "pactloop/promises-1",
        "policy_sha256": {k: trial.fingerprint(a) for k, a in plans.items()},
        "development": dev,
        "guests": audit(GUESTS, policies, types),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", type=Path)
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    data = run()
    if args.verify or args.path.exists():
        require(
            digest(data) == digest(json.loads(args.path.read_text(encoding="utf-8"))),
            "Promise results changed",
        )
    else:
        save(args.path, data)
    print(digest(data))


if __name__ == "__main__":
    main()
