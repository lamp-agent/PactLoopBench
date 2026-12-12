"""Seat-local refinement of recall, tuned on the complete four-option domain.

In self-play it only changes negotiations whose first four offers are distinct.
Repeated proposals signal comparisons that the peer can act on. This convention
assumes a shared strategy and can reveal information beyond the final choice.
There is no lookup table or optimizer at decision time.
"""

from .ordinal import recall


def resolve(view):
    """Use recall until each party has proposed two different, disjoint options."""
    history = [
        t["action"]["option"]
        for t in view["history"]
        if t["phase"] == view["phase"] and t["action"]["kind"] == "offer"
    ]
    if len(set(history[:4])) < 4:
        return recall(view)

    # x,z came from the opener and y,w from the responder. The four ranks
    # below are always those of the acting owner, never the partner's ranks.
    values = {o["id"]: o["utility"] for o in view["options"]}
    x, y, z, w = history[:4]
    a, b, c, d = (values[k] for k in (x, y, z, w))

    def select(option):
        # Enforce the local mandate even if a peer uses a different strategy.
        if not values[option]:
            return {"kind": "walk"}
        if option == view["pending"]:
            return {"kind": "accept"}
        return {"kind": "offer", "option": option}

    if len(history) == 4:
        # Repeat x when neither incoming option works or both outgoing
        # options tie above both incoming offers. Repeat z if x beats z,
        # z beats both incoming offers and y is a permitted best incoming.
        if not (b or d) or a == c > d:
            return select(x)
        if a > c > b >= d and b:
            return select(z)
        return select(w if d > b else y)

    signal = history[4]
    if len(history) == 5:
        if signal == y:
            return select(y)
        if signal == x:
            if b > d and (a or c):
                return select(x if a >= c else z)
            # Encode the preferred fallback x or z by repeating y or w.
            return select(y if a >= c else w)
        # After z, reconsider x and z only when just one is permitted.
        if b > d and bool(a) != bool(c):
            return select(x if a else z)
        return select(y)

    if len(history) == 6:
        reply = history[5]
        if signal == z:
            # Here a counteroffer of x wins only when w was also permitted.
            return select(reply if reply == y or d else y)
        if reply == z:
            return select(z)
        if not (b or d):
            return select(x if reply == y else z)
        return select(w if d > b else y)

    # Final action. The preferred fallback may have been forbidden as well.
    return select(view["pending"])
