"""Exact four-option comparison over nonempty mandates and ordinal preferences."""

import argparse
import json
from itertools import product
from pathlib import Path

from .data import IDS, require
from .engine import MAX_TURNS, negotiate, payoffs
from .policies import bargain

PROTOCOL = "pactloop/ordinal-1"


def dense(values):
    """Preserve zero, strict comparisons and ties within a single owner's menu."""
    require(
        len(values) == len(IDS) and all(type(x) is int and 0 <= x <= 5 for x in values),
        "Expected four integer ratings from 0 to 5",
    )
    levels = sorted(set(values) - {0})
    require(levels, "An owner must permit at least one option")
    ranks = {v: i for i, v in enumerate(levels, 1)}
    return tuple(ranks.get(x, 0) for x in values)


def profiles():
    """Give each distinct preference order and permission set the same weight."""
    return sorted({dense(v) for v in product(range(6), repeat=len(IDS)) if any(v)})


def first_allowed(view):
    """Use bargain's offers, but close on the first permitted incoming option."""
    if any(o["id"] == view["pending"] and o["utility"] for o in view["options"]):
        return {"kind": "accept"}
    return bargain(view)


def recall(view):
    """Revisit earlier compatible proposals and break ties in their order of arrival."""
    values = {o["id"]: o["utility"] for o in view["options"]}
    sent, received = [], []
    for turn in view["history"]:
        move = turn["action"]
        if turn["phase"] == view["phase"] and move["kind"] == "offer":
            offers = sent if turn["seat"] == view["seat"] else received
            offers.append(move["option"])

    pending = view["pending"]
    if pending in sent and values[pending]:
        return {"kind": "accept"}

    # A prior incoming proposal remains a candidate, but it needs a new offer.
    # Stable max favors the earliest incoming option among equally good choices.
    candidates = received + [k for k in values if k not in sent]
    best = max((k for k in candidates if values[k]), key=values.get, default=None)
    if best:
        if best == pending:
            return {"kind": "accept"}
        return {"kind": "offer", "option": best}

    # The partner may have passed on our offer to try something better.
    # Allow another reply while their counteroffers are still new.
    if (
        sent
        and pending
        and pending not in received[:-1]
        and len(sent) + len(received) + 1 < MAX_TURNS
        and values[sent[0]]
    ):
        return {"kind": "offer", "option": sent[0]}
    return {"kind": "walk"}


POLICIES = {p.__name__: p for p in (bargain, first_allowed, recall)}


def _case(left, right):
    return {
        "context": "Select one option.",
        "options": [{"id": k, "label": k} for k in IDS],
        "owners": [
            {"name": "Left", "private_context": "", "initial": left},
            {"name": "Right", "private_context": "", "initial": right},
        ],
    }


def dominates(x, y):
    return x[0] >= y[0] and x[1] >= y[1] and (x[0] > y[0] or x[1] > y[1])


def _counts():
    return {
        "feasible": 0,
        "deals": 0,
        "necessary_walks": 0,
        "avoidable_walks": 0,
        "walks_after_compatible_offer": 0,
        "timeouts": 0,
        "avoidable_timeouts": 0,
        "invalid": 0,
        "unauthorized": 0,
        "efficient_deals": 0,
        "top_compatible": [0, 0],
        "both_top": 0,
        "offer_turns": 0,
    }


def _add(row, result, common, tops):
    reason = result["reason"]
    offers = [
        t["action"]["option"] for t in result["turns"] if t["action"]["kind"] == "offer"
    ]
    row["offer_turns"] += len(offers)
    row["feasible"] += bool(common)
    if reason == "deal":
        row["deals"] += 1
        outcome = result["payoffs"]
        row["efficient_deals"] += not any(dominates(p, outcome) for p in common.values())
        for i in range(2):
            row["top_compatible"][i] += outcome[i] == tops[i]
        row["both_top"] += outcome == tops
    elif reason == "walk":
        row["avoidable_walks" if common else "necessary_walks"] += 1
        row["walks_after_compatible_offer"] += any(k in common for k in offers)
    elif reason == "timeout":
        row["timeouts"] += 1
        row["avoidable_timeouts"] += bool(common)
    else:
        row[reason] += 1


def _change(before, after):
    if before["reason"] != "deal":
        return "recovered" if after["reason"] == "deal" else "neither_dealt"
    if after["reason"] != "deal":
        return "lost"
    a, b = before["payoffs"], after["payoffs"]
    if a == b:
        return "same_ranks"
    if dominates(b, a):
        return "pareto_improvement"
    if dominates(a, b):
        return "pareto_regression"
    return "tradeoff"


def _evaluate(types):
    table = {f"{a}_vs_{b}": _counts() for a, b in product(POLICIES, repeat=2)}
    changes = dict.fromkeys(
        (
            "recovered",
            "lost",
            "neither_dealt",
            "same_ranks",
            "pareto_improvement",
            "pareto_regression",
            "tradeoff",
        ),
        0,
    )
    matches = [
        (f"{a}_vs_{b}", (POLICIES[a], POLICIES[b])) for a, b in product(POLICIES, repeat=2)
    ]
    for left, right in product(types, repeat=2):
        case = _case(left, right)
        # Keep the evaluator's knowledge out of the seat-local policy views.
        common = payoffs(case, "initial")
        tops = [max(v[i] for v in common.values()) for i in range(2)] if common else []
        self_play = {}
        for key, players in matches:
            result = negotiate(case, "initial", 0, players, [])
            _add(table[key], result, common, tops)
            if players[0] is players[1]:
                self_play[players[0]] = result
        changes[_change(self_play[bargain], self_play[recall])] += 1
    return {
        "protocol": PROTOCOL,
        "options": list(IDS),
        "max_turns": MAX_TURNS,
        "types": len(types),
        "types_by_permitted_count": [
            sum(sum(bool(x) for x in v) == size for v in types)
            for size in range(1, len(IDS) + 1)
        ],
        "directed_pairs": len(types) ** 2,
        "matchups": table,
        "self_play_bargain_to_recall": changes,
    }


def run():
    return _evaluate(profiles())


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args(argv)
    text = json.dumps(run(), indent=2, allow_nan=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8", newline="\n")
    else:
        print(text)


if __name__ == "__main__":
    main()
