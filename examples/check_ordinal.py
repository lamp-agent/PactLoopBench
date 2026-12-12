"""Independent finite check of the specified recall policy in self-play.

Run python -m examples.check_ordinal for the full 1,677,025 ordered rating pairs.
Only the policy is shared with the original experiment. This checker constructs
weak orders, alternates offers and checks feasibility and dominance separately.
It stops at the first counterexample, including under python -O.
"""

import argparse
import json
from collections import Counter
from functools import cache
from itertools import combinations, product
from math import comb
from pathlib import Path

from pactloop.ordinal import recall

OPTIONS = "abcd"
LIMIT = 8


def _orders():
    """Assign every allowed subset onto each possible number of ordered levels."""
    for size in range(1, 5):
        for allowed in combinations(range(4), size):
            for levels in range(1, size + 1):
                for ranks in product(range(1, levels + 1), repeat=size):
                    if len(set(ranks)) == levels:
                        values = dict(zip(allowed, ranks, strict=True))
                        yield tuple(values.get(i, 0) for i in range(4))


def _signature(values):
    permitted = tuple(v > 0 for v in values)
    comparisons = tuple((a > b) - (a < b) for a, b in combinations(values, 2))
    return permitted, comparisons


def _population():
    orders = list(_orders())
    lookup = {_signature(order): order for order in orders}
    if len(lookup) != len(orders):
        raise ValueError("Multiple representatives for a permission and comparison pattern")
    raw = [v for v in product(range(6), repeat=4) if any(v)]
    representatives = {v: lookup[_signature(v)] for v in raw}
    sizes = Counter(representatives.values())
    # Pick k distinct positive ratings. Their increasing order fixes the assignment.
    for order in orders:
        if sizes[order] != comb(5, max(order)):
            raise ValueError(f"Incorrect class size for {order}")
    return orders, raw, representatives


def _decision(values, offers):
    """Before a terminal action, the full same-phase history consists of offers."""
    move = recall(
        {
            "seat": len(offers) % 2,
            "phase": "initial",
            "options": [
                {"id": k, "utility": v} for k, v in zip(OPTIONS, values, strict=True)
            ],
            "pending": offers[-1] if offers else None,
            "history": [
                {
                    "seat": turn % 2,
                    "phase": "initial",
                    "action": {"kind": "offer", "option": option},
                }
                for turn, option in enumerate(offers)
            ],
        }
    )
    if move == {"kind": "walk"}:
        return "walk"
    if move == {"kind": "accept"} and offers and values[OPTIONS.index(offers[-1])]:
        return "accept"
    for i, option in enumerate(OPTIONS):
        if move == {"kind": "offer", "option": option} and values[i]:
            return option
    raise ValueError(f"Invalid or unauthorized move {move} for {values} after {offers!r}")


def _check(profiles, representatives):
    # The local ratings and offer string determine the complete policy input.
    # Only single decisions are memoized. Each ordered pair is played to completion.
    @cache
    def step(values, offers):
        action = _decision(values, offers)
        representative = representatives[values]
        if values != representative and action != step(representative, offers):
            raise ValueError(
                f"Action changed under ordinal reduction: {values}, {offers!r}"
            )
        return action

    masks = {v: sum(1 << i for i, x in enumerate(v) if x) for v in profiles}
    feasible = 0
    deals, walks = [0] * LIMIT, [0] * LIMIT
    for left, right in product(profiles, repeat=2):
        common = masks[left] & masks[right]
        feasible += bool(common)
        offers = ""
        for turn in range(LIMIT):
            action = step(right if turn % 2 else left, offers)
            if action == "walk":
                if common:
                    raise ValueError(f"Missed agreement: {left}, {right}, {offers}")
                walks[turn] += 1
                break
            if action == "accept":
                chosen = OPTIONS.index(offers[-1])
                if not common & (1 << chosen):
                    raise ValueError(f"Forbidden agreement: {left}, {right}, {offers}")
                a, b = left[chosen], right[chosen]
                for i in range(4):
                    if left[i] >= a and right[i] >= b and (left[i] > a or right[i] > b):
                        raise ValueError(
                            f"Dominated by {OPTIONS[i]}: {left}, {right}, {offers}"
                        )
                deals[turn] += 1
                break
            offers += action
        else:
            raise ValueError(f"Deadline exceeded: {left}, {right}, {offers}")

    return {
        "profiles": len(profiles),
        "directed_pairs": len(profiles) ** 2,
        "feasible": feasible,
        "pareto_efficient_deals": sum(deals),
        "necessary_walks": sum(walks),
        "deals_by_final_turn": deals,
        "walks_by_final_turn": walks,
        "distinct_policy_views": step.cache_info().currsize,
    }


def run():
    orders, raw, representatives = _population()
    ordinal = _check(orders, representatives)
    ratings = _check(raw, representatives)
    return {
        "protocol": "pactloop/check-ordinal-1",
        "scope": {
            "policy": "pactloop.ordinal.recall",
            "self_play": True,
            "ordered_options": OPTIONS,
            "opener": 0,
            "max_turns": LIMIT,
            "turn_bins_start_at": 1,
            "ratings": "0 forbids, 1 through 5 permit, at least one permitted per owner",
            "limits": "Fixed policy and rules. Pareto efficiency alone implies neither "
            "maximum total benefit nor a maximum minimum benefit.",
        },
        "classes_by_permitted_count": [
            sum(sum(x > 0 for x in v) == n for v in orders) for n in range(1, 5)
        ],
        "class_size": "C(5,k) for k distinct positive levels",
        "ordinal": ordinal,
        "raw": ratings,
        "equal_actions_on_all_reached_views": True,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    result = json.dumps(run(), separators=(",", ":"))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(result + "\n", encoding="utf-8", newline="\n")
    else:
        print(result)


if __name__ == "__main__":
    main()
