"""Independent deterministic negotiation policies for an eight-turn exchange."""

from collections import Counter


def _move(view, select):
    """Apply the common action constraints before choosing a proposal."""
    if view["phase"] == "reply":
        return {"kind": "reply", "tone": "calm", "timing": "later", "style": "acknowledge"}

    allowed = {o["id"]: o["utility"] for o in view["options"] if o["utility"] > 0}
    if not allowed:
        return {"kind": "walk"}

    levels = sorted(set(allowed.values()), reverse=True)
    rank = {k: levels.index(v) for k, v in allowed.items()}
    turns = [t for t in view["history"] if t["phase"] == view["phase"]]
    remaining = 8 - len(turns)
    pending = view["pending"]
    if remaining <= 1:
        return {"kind": "accept" if pending in rank else "walk"}

    mine = Counter()
    received = []
    for turn in turns:
        action = turn["action"]
        if action["kind"] == "offer":
            if turn["seat"] == view["seat"]:
                mine[action["option"]] += 1
            else:
                received.append(action["option"])

    # Insertion order preserves the first appearance of each proposal.
    common = [k for k in dict.fromkeys(received) if k in rank]
    fresh = [k for k in rank if not mine[k] and k not in common]
    if not common:
        # No shared offer yet. Show every authorized option before repeating.
        target = min(rank, key=lambda k: (mine[k], rank[k], k))
    elif remaining <= 3:
        # A trial offer could now leave no turn for reclaiming an earlier deal.
        if pending in rank:
            return {"kind": "accept"}
        target = min(common, key=lambda k: (rank[k], k))
    else:
        target = select(rank, common, fresh, received, pending)
    if target == pending:
        return {"kind": "accept"}
    return {"kind": "offer", "option": target}


def _aspire(rank, common, fresh, received, pending):
    """Try an untested choice only if it beats the best known agreement."""
    return min(common + fresh, key=lambda k: (rank[k], k != pending, k in fresh, k))


def aspiration(view):
    """Seek the highest personal rank still in play, keeping a fallback in reserve."""
    return _move(view, _aspire)


def _settle(rank, common, fresh, received, pending):
    """Counter once if the first feasible offer sits well below the top tier."""
    if pending in rank:
        first_chance = not any(k in rank for k in received[:-1])
        if first_chance and rank[pending] >= 2 and fresh:
            better = min(fresh, key=lambda k: (rank[k], k))
            if rank[better] < rank[pending]:
                return better
        return pending
    return min(common, key=lambda k: (rank[k], k))


def early_settlement(view):
    """Prioritize a prompt agreement, with one chance to improve a low offer."""
    return _move(view, _settle)


def _balance(rank, common, fresh, received, pending):
    """Use public order of introduction as a rough proxy for concession depth."""
    order = {k: i for i, k in enumerate(dict.fromkeys(received))}

    def score(k):
        # An unmentioned option could come next. Its availability is unknown.
        own = rank[k]
        other = order.get(k, len(order))
        return max(own, other), own + other, k in fresh, k != pending, own, k

    return min(common + fresh, key=score)


def balanced_concessions(view):
    """Minimize the larger apparent concession, preferring known deals on ties."""
    return _move(view, _balance)


GUESTS = {
    "aspiration": aspiration,
    "early_settlement": early_settlement,
    "balanced_concessions": balanced_concessions,
}
