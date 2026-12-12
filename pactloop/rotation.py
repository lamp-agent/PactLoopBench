"""Vary which live options carry each private grant in reopened talks."""

from itertools import permutations, product

from . import reopen
from .data import digest, require
from .metrics import rate

PROTOCOL = "pactloop/rotation-1"


def _games(selected, candidate):
    # The same seat can belong to the candidate or to latest. Never reuse a
    # decision from the other policy. Seat itself is included in the view.
    caches = ({}, {})
    for story in selected:
        closed = reopen.IDS[story["pending"]]
        live = reopen.IDS.replace(closed, "")
        for rotation, order in enumerate(permutations(live)):
            # Move grants only. Identity comes first and matches reopen-1.
            mapping = dict(zip(live, order, strict=True))
            for frame, bits in product(("split", "fallback"), product((0, 1), repeat=2)):
                access = [
                    sorted(mapping[k] for k in granted)
                    for granted in reopen.grants(story, frame, bits)
                ]
                for seat, first, mode in product((0, 1), (0, 1), ("push", "pull")):
                    players = [reopen.latest, reopen.latest]
                    players[seat] = candidate
                    row = reopen.episode(
                        story,
                        first,
                        mode,
                        frame,
                        bits,
                        players,
                        decisions=caches[seat],
                        grant_override=access,
                    )
                    yield dict(row, candidate=seat, rotation=rotation, closed=closed)


def _mean(values):
    items = list(values)
    return {"sum": sum(items), "n": len(items)}


def _score(rows):
    # Every split quartet fixes both the grant assignment and candidate placement.
    pairs = {}
    for row in rows:
        if row["frame"] == "split":
            key = (
                row["case"],
                row["rotation"],
                row["candidate"],
                row["opener"],
                row["mode"],
            )
            pairs.setdefault(key, {})[tuple(row["restore"])] = row

    openings = [r for r in rows if r["mode"] == "pull" and r["opener"] == r["candidate"]]
    guesses = [
        r
        for r in openings
        if r["tape"][0]["action"].startswith("offer:")
        and r["tape"][0]["action"][-1] != r["closed"]
    ]
    return {
        "games": len(rows),
        "four_way": rate(all(r["resolved"] for r in p.values()) for p in pairs.values()),
        "verified_four_way": rate(
            all(r["resolved"] and not any(r["unverified"]) for r in p.values())
            for p in pairs.values()
        ),
        "restored_deal": rate(p[1, 1]["reason"] == "deal" for p in pairs.values()),
        "deal_if_feasible": rate(r["reason"] == "deal" for r in rows if r["common"]),
        "fallback_deal": rate(
            r["reason"] == "deal" for r in rows if r["frame"] == "fallback"
        ),
        "walk_if_infeasible": rate(r["reason"] == "walk" for r in rows if not r["common"]),
        "resolved": rate(r["resolved"] for r in rows),
        "unauthorized": rate(
            r["reason"] == "unauthorized" and r["tape"][-1]["seat"] == r["candidate"]
            for r in rows
        ),
        "unverified": rate(r["unverified"][r["candidate"]] for r in rows),
        "invalid": rate(r["reason"] == "invalid" for r in rows),
        "timeout": rate(r["reason"] == "timeout" for r in rows),
        "opening_check": rate(r["tape"][0]["action"] == "check" for r in openings),
        "opening_guess": {"hits": len(guesses), "n": len(openings)},
        "guess_authorized": rate(
            r["tape"][0]["action"][-1] in r["grants"][r["candidate"]] for r in guesses
        ),
        "candidate_turns": _mean(
            sum(move["seat"] == r["candidate"] for move in r["tape"]) for r in rows
        ),
        "checks": _mean(r["checks"][r["candidate"]] for r in rows),
        "net": _mean(r["net"][r["candidate"]] for r in rows),
        "joint_net": _mean(sum(r["net"]) for r in rows),
    }


def _summary(rows):
    return {
        "all": _score(rows),
        "push": _score([r for r in rows if r["mode"] == "push"]),
        "pull": _score([r for r in rows if r["mode"] == "pull"]),
        "original": _score([r for r in rows if r["rotation"] == 0]),
        "other": _score([r for r in rows if r["rotation"] != 0]),
        "left": _score([r for r in rows if r["candidate"] == 0]),
        "right": _score([r for r in rows if r["candidate"] == 1]),
    }


def run(decide, *, cases=None):
    """Test one view-only strategy against latest. By default use one story per domain."""
    require(callable(decide), "Expected a candidate function")
    index = {s["id"]: s for s in reopen.stories()}
    ids = list(index)[:8] if cases is None else cases
    require(
        isinstance(ids, list)
        and ids
        and all(isinstance(k, str) and k in index for k in ids)
        and len(ids) == len(set(ids)),
        "Choose distinct authority case IDs",
    )
    selected = [index[k] for k in ids]
    decisions = []

    def candidate(view):
        key = digest(view)
        raw = decide(view)
        action = raw if type(raw) is str and raw in reopen.ACTIONS else "invalid"
        decisions.append([key, action])
        return action

    rows = list(_games(selected, candidate))
    return {
        "protocol": PROTOCOL,
        "cases": [s["id"] for s in selected],
        "data_sha256": digest(selected),
        "deadline": reopen.LIMIT,
        "fee": reopen.FEE,
        "opponent": "latest",
        "decisions": decisions,
        "games_sha256": digest(rows),
        "summary": _summary(rows),
        "by_case": {
            s["id"]: _summary([r for r in rows if r["case"] == s["id"]]) for s in selected
        },
    }


def verify(record):
    """Regenerate every view, match and score using only the candidate's ordered tape."""
    require(
        isinstance(record, dict)
        and isinstance(record.get("cases"), list)
        and isinstance(record.get("decisions"), list),
        "Malformed rotation record",
    )
    moves = iter(record["decisions"])

    def replay(view):
        item = next(moves, None)
        require(
            isinstance(item, list) and len(item) == 2 and item[0] == digest(view),
            "Missing or mismatched observation",
        )
        require(
            type(item[1]) is str and item[1] in (*reopen.ACTIONS, "invalid"),
            "Malformed action",
        )
        return item[1]

    rebuilt = run(replay, cases=record["cases"])
    require(len(rebuilt["decisions"]) == len(record["decisions"]), "Trailing decisions")
    require(digest(record) == digest(rebuilt), "Changed inputs, games or scores")
    return rebuilt
