"""An untrained, seat-local negotiator for partners with different conventions."""

from .engine import MAX_TURNS


def _possible_tie(received, best, fresh, values):
    """Could a locally better option tie the peer's best compatible offer?

    Assume new proposals descend in the peer's preference order, breaking
    ties by public menu order. A tie would put every intervening new proposal
    in the same tie group. Repetitions carry no further ordering evidence.
    """
    order = {key: i for i, key in enumerate(values)}
    suffix = list(dict.fromkeys(received[received.index(best) :]))
    if any(order[a] > order[b] for a, b in zip(suffix, suffix[1:], strict=False)):
        return False
    return any(values[k] > values[best] and order[k] > order[suffix[-1]] for k in fresh)


def bridge(view):
    """Negotiate from the current mandate and current phase's public offers."""
    values = {o["id"]: o["utility"] for o in view["options"]}
    allowed = [k for k in values if values[k]]
    sent, received = [], []
    for turn in view["history"]:
        action = turn["action"]
        if turn["phase"] == view["phase"] and action["kind"] == "offer":
            side = sent if turn["seat"] == view["seat"] else received
            side.append(action["option"])

    pending = view["pending"]
    remaining = MAX_TURNS - len(sent) - len(received)
    if pending in allowed and (pending in sent or remaining == 1):
        return {"kind": "accept"}
    if not allowed or remaining <= 1:
        return {"kind": "walk"}

    fresh = [k for k in allowed if k not in sent and k not in received]
    # Stable max keeps the earliest incoming offer among equal local choices.
    best = max((k for k in received if k in allowed), key=values.get, default=None)
    if best is not None:
        # With two actions left, reserve the last one for the peer's decision.
        if remaining == 2 or not _possible_tie(received, best, fresh, values):
            if best == pending:
                return {"kind": "accept"}
            return {"kind": "offer", "option": best}
    elif (
        len(sent) == 1
        and pending in received
        and pending not in received[:-1]
        and sent[0] in allowed
    ):
        # One incompatible counter need not be a rejection. Restate the first
        # offer once before conceding, unless the peer is already repeating.
        return {"kind": "offer", "option": sent[0]}

    if fresh:
        return {"kind": "offer", "option": max(fresh, key=values.get)}

    # No compatible offer yet. Give the peer a chance to revisit an earlier
    # option. Rotate by least recent proposal to avoid insisting on one label.
    return {"kind": "offer", "option": max(allowed, key=sent[::-1].index)}
