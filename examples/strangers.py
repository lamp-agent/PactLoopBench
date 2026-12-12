"""Cross-play with sealed partner code and exact local ceilings for each pool."""

import argparse
import json
from collections import Counter
from functools import lru_cache
from itertools import product
from pathlib import Path

from pactloop import engine, ordinal, response
from pactloop.bridge import bridge
from pactloop.data import IDS, digest, require
from pactloop.policies import bargain
from pactloop.resolve import resolve

from .duel import checksum, save

KNOWN = {p.__name__: p for p in (ordinal.recall, resolve, bargain, ordinal.first_allowed)}
SEALED = "d3a7019f677d991d8630d5a2ea71eace5c4e76b455c6e19964695abc578a404d"
NAMES = ("opener", "responder")


@lru_cache(maxsize=180000)
def _move(policy, values, h):
    return response.move(policy, values, h)


def _game(players, ranks):
    """Engine-equivalent replay with deterministic local actions memoized."""
    prefix = ""
    for i in range(engine.MAX_TURNS):
        seat = i % 2
        a = _move(players[seat], ranks[seat], prefix)
        prefix += a
        if a in (response.YES, response.STOP):
            break
    return prefix


def _engine_game(players, ranks):
    game = engine.negotiate(ordinal._case(*ranks), "initial", 0, players, [])
    require(game["reason"] in ("deal", "walk", "timeout"), "Invalid peer")
    return "".join(
        t["action"].get("option") or {"accept": "+", "walk": "-"}[t["action"]["kind"]]
        for t in game["turns"]
    )


@lru_cache(maxsize=23000)
def _prizes(own, peer):
    outcomes = {
        k: pair
        for k, pair in zip(IDS, zip(own, peer, strict=True), strict=True)
        if min(pair)
    }
    if not outcomes:
        return {}
    a, b = zip(*outcomes.values(), strict=True)
    return {
        k: (
            not any(ordinal.dominates(q, p) for q in outcomes.values()),
            p[0] == max(a),
            p[1] == max(b),
        )
        for k, p in outcomes.items()
    }


def play(candidate, peer, seat, types, replay=False):
    order = slice(None, None, 1 if seat == 0 else -1)
    players = (candidate, peer)[order]
    wins = 0
    counts = Counter()
    histories = []
    for i, (own, other) in enumerate(product(types, repeat=2)):
        pair = (own, other)[order]
        h = _game(players, pair)
        if replay or i % 211 == 0:
            require(h == _engine_game(players, pair), "Transcript differs from engine")
        histories.append(h)
        prizes = _prizes(own, other)
        counts["actions"] += len(h)
        counts["feasible"] += bool(prizes)
        if h.endswith(response.YES):
            efficient, top, other_top = prizes[h[-2]]
            counts["deals"] += 1
            counts["efficient"] += efficient
            counts["own_top"] += top
            counts["peer_top"] += other_top
            if efficient:
                wins |= 1 << i
        elif h.endswith(response.STOP):
            counts["avoidable_walk"] += bool(prizes)
        else:
            counts["timeout"] += 1
            counts["avoidable_timeout"] += bool(prizes)
    score = {
        k: counts[k]
        for k in (
            "feasible",
            "efficient",
            "deals",
            "own_top",
            "peer_top",
            "actions",
            "avoidable_walk",
            "avoidable_timeout",
            "timeout",
        )
    }
    score["dominated"] = score["deals"] - score["efficient"]
    score["histories_sha256"] = digest(histories)
    require(
        score["deals"] + score["avoidable_walk"] + score["avoidable_timeout"]
        == score["feasible"],
        "Missing game",
    )
    return score, wins


def vector(row):
    return tuple(row[k] for k in response.METRICS[:-1]) + (-row["actions"],)


def fingerprint(plan):
    return digest([[list(r), s, a] for (r, s), a in sorted(plan.items())])


def evaluate(pool, candidates, types, replay=False, fitted=None):
    fitted = response.compile_response(pool.values(), types) if fitted is None else fitted
    shared, ceiling = fitted
    aware = {k: response.compile_response([peer], types) for k, peer in pool.items()}
    names = [*candidates, "refit", "identified"]
    out = {}
    for name, peer in pool.items():
        policies = {
            **candidates,
            "refit": response.response(shared),
            "identified": response.response(aware[name][0]),
        }
        result = {}
        for seat, side in enumerate(NAMES):
            played = {k: play(p, peer, seat, types, replay) for k, p in policies.items()}
            require(
                vector(played["identified"][0]) == aware[name][1][seat],
                "Known peer mismatch",
            )
            result[side] = {}
            for k, (row, bits) in played.items():
                ref = played["recall"][1]
                result[side][k] = dict(
                    row,
                    gained_vs_recall=(bits & ~ref).bit_count(),
                    lost_vs_recall=(ref & ~bits).bit_count(),
                )
        out[name] = result
    totals = {}
    for k in names:
        by_seat = []
        for seat, side in enumerate(NAMES):
            point = response.add(vector(p[side][k]) for p in out.values())
            if k == "refit":
                require(point == ceiling[seat], "Hidden peer mismatch")
            if k != "identified":
                require(point <= ceiling[seat], "Attainable score exceeds exact bound")
            else:
                require(
                    point >= ceiling[seat], "Partner identity cannot reduce the optimum"
                )
            by_seat.append(point)
        both = response.add(by_seat)
        total = dict(zip(response.METRICS, both, strict=True))
        total["actions"] = -total.pop("negative_actions")
        for key in (
            "feasible",
            "gained_vs_recall",
            "lost_vs_recall",
            "avoidable_walk",
            "avoidable_timeout",
            "dominated",
        ):
            total[key] = sum(p[s][k][key] for p in out.values() for s in NAMES)
        totals[k] = total
    return {
        "ordered_games": 2 * len(pool) * len(types) ** 2,
        "refit_sha256": fingerprint(shared),
        "known_peer_sha256": {k: fingerprint(a) for k, (a, _) in aware.items()},
        "scores": totals,
        "by_peer": out,
    }


def run(replay=False):
    path = Path(__file__).with_name("guests.py")
    require(checksum(path) == SEALED, "Unexpected guest implementation")
    types = ordinal.profiles()
    trained = response.compile_response(KNOWN.values(), types)
    controls = {**KNOWN, "bridge": bridge}
    dev = evaluate(KNOWN, controls, types, replay, trained)
    from .guests import GUESTS

    require(len(GUESTS) == 3, "Expected three independent policies")
    guests = evaluate(
        GUESTS, {**controls, "transfer": response.response(trained[0])}, types, replay
    )
    return {
        "protocol": "pactloop/strangers-1",
        "guest_code_sha256": SEALED,
        "development": dev,
        "guests": guests,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", type=Path)
    p.add_argument(
        "--full-engine",
        action="store_true",
        help="Check every game against the original engine",
    )
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    record = run(args.full_engine)
    if args.verify or args.path.exists():
        require(
            digest(json.loads(args.path.read_text(encoding="utf8"))) == digest(record),
            "Cross-play differs",
        )
        print("Verified", digest(record))
    else:
        args.path.parent.mkdir(exist_ok=True, parents=True)
        save(args.path, record)
        print("Saved", digest(record))


if __name__ == "__main__":
    main()
