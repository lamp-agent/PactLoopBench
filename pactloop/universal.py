"""Check bilateral rank preservation against every legal deterministic peer.

The game is the ordinal initial phase with the opener in seat zero. Compare
against recall at every pair, giving non-agreement rank zero. We assume each
candidate is a total, legal function of its local observation. This checker
does not attempt to verify arbitrary Python programs for purity or legality.
"""

from collections import Counter

from . import engine, ordinal, response
from .data import IDS, require


def retry(view):
    """Extend only failed negotiations. Repeated requests can have other costs."""
    action = ordinal.recall(view)
    if action["kind"] != "walk" or len(view["history"]) >= engine.MAX_TURNS - 1:
        return action
    top = max(view["options"], key=lambda o: o["utility"])
    return {"kind": "offer", "option": top["id"]} if top["utility"] else action


def witness(candidate, own, prefix):
    """Construct one local peer and replay a strict rank loss after a divergence."""
    seat = len(prefix) % 2
    original = response.move(ordinal.recall, own, prefix)
    require(
        original == response.YES
        or (original in IDS and len(prefix) + 1 < engine.MAX_TURNS),
        "Reference cannot deal here",
    )
    choice = prefix[-1] if original == response.YES else original
    other = tuple(2 if k == choice else 1 for k in IDS)

    def scripted(view):
        t = len(view["history"])
        if t < len(prefix):
            return {"kind": "offer", "option": prefix[t]}
        # After our prescribed history, accept only the reference offer.
        if t == len(prefix) + 1 and original in IDS and view["pending"] == original:
            return {"kind": "accept"}
        return {"kind": "walk"}

    case = ordinal._case(*((own, other) if seat == 0 else (other, own)))

    def play(actor):
        players = (actor, scripted) if seat == 0 else (scripted, actor)
        return engine.negotiate(case, "initial", 0, players, [])

    a, b = play(ordinal.recall), play(candidate)
    require(
        a["choice"] == choice
        and b["reason"] in ("walk", "deal", "timeout")
        and b["payoffs"][1 - seat] < a["payoffs"][1 - seat],
        "No strict loss witnessed",
    )
    return {
        "seat": seat,
        "own": list(own),
        "partner": list(other),
        "prefix": prefix,
        "recall": a["choice"],
        "candidate": b["choice"],
        "partner_ranks": [a["payoffs"][1 - seat], b["payoffs"][1 - seat]],
    }


def check(candidate, types=None):
    """Explore all shared public histories up to the first differing move."""
    counts = Counter()
    example = None
    for own in ordinal.profiles() if types is None else types:
        # The candidate can open or respond to any of the four first offers.
        stack = ["", *IDS]
        while stack:
            h = stack.pop()
            counts["compared"] += 1
            a = response.move(ordinal.recall, own, h)
            b = response.move(candidate, own, h)
            live = a in IDS and len(h) + 1 < engine.MAX_TURNS
            require(not live or not h or h[-1] != a, "Reference echoes the pending offer")
            if a != b:
                if live or a == response.YES:
                    counts["unsafe_first_differences"] += 1
                    if example is None:
                        example = witness(candidate, own, h)
                else:
                    counts["safe_first_differences"] += 1
            elif live and len(h) + 2 < engine.MAX_TURNS:
                stack.extend(h + a + k for k in IDS)
    return {
        "preserves_both": counts["unsafe_first_differences"] == 0,
        **{
            k: counts[k]
            for k in ("compared", "safe_first_differences", "unsafe_first_differences")
        },
        "witness": example,
    }
