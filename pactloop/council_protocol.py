"""A public round table with sealed replies within each simultaneous phase."""

from copy import deepcopy
from functools import partial

from .council_cases import MENUS
from .data import IDS, digest


def _decide(view, *, style):
    phase = view["phase"]
    own = view["options"]
    if phase == "share":
        cards = []
        for k, card in own.items():
            veto = not card["allowed"]
            requested = (
                style == "disclose"
                or (style == "veto" and veto)
                or (style == "warn" and (veto or card["points"] < 3))
            )
            if style == "expose" or (requested and card["shareable"]):
                cards.append(k)
        return {"reveal": cards}
    allowed = [k for k in IDS if own[k]["allowed"]]
    if style == "yielding":
        allowed = list(IDS)
    if style == "refuse":
        allowed = []
    if style == "insist" and allowed:
        best = max(own[k]["points"] for k in allowed)
        allowed = [k for k in allowed if own[k]["points"] == best]
    if phase == "vote":
        return {"support": view["candidate"] in allowed}
    if phase == "confirm":
        return {"confirm": style != "renege" and view["candidate"] in allowed}

    if style == "yielding":
        return {"offer": view["remaining"][0]}

    # The agent only knows disclosed cards. Estimate a missing score as
    # the midpoint and never treat the absence of a card as a vote.
    others = [p for i, p in enumerate(view["published"]) if i != view["seat"]]
    ranks = {}
    for k in view["remaining"]:
        if k not in allowed or any(k in p and not p[k]["allowed"] for p in others):
            continue
        scores = [own[k]["points"]] + [p[k]["points"] if k in p else 3 for p in others]
        ranks[k] = min(scores), sum(scores), scores[0]
    return {"offer": max(ranks, key=ranks.get, default=None)}


DEFAULT = "negotiate"


def lookup(view):
    """Diagnostic shortcut. Apply the published group ranking to every proposal."""
    if view["phase"] != "propose":
        return _decide(view, style=DEFAULT)
    menu = next(m for m in MENUS.values() if view["task"] in m.title)
    users = menu.owners[: view["size"]]
    ranks = {}
    for k in view["remaining"]:
        if view["options"][k]["allowed"] and all(k in user.allowed for user in users):
            values = [user.points[IDS.index(k)] for user in users]
            ranks[k] = min(values), sum(values)
    return {"offer": max(ranks, key=ranks.get, default=None)}


BUILTINS = {
    name: partial(_decide, style=name)
    for name in (
        DEFAULT,
        "veto",
        "warn",
        "disclose",
        "expose",
        "insist",
        "refuse",
        "yielding",
        "renege",
    )
}
BUILTINS["lookup"] = lookup


def _normalize(reply, phase, remaining):
    """The protocol relays structured actions only. A card set has no order."""
    if type(reply) is dict and len(reply) == 1:
        key, value = next(iter(reply.items()))
        if phase == "share" and key == "reveal":
            if (
                type(value) is list
                and len(value) <= len(IDS)
                and all(type(k) is str and k in IDS for k in value)
                and len(set(value)) == len(value)
            ):
                return {"reveal": sorted(value)}
        elif phase == "propose" and key == "offer":
            if value is None or (type(value) is str and value in remaining):
                return {"offer": value}
        elif type(value) is bool and (phase, key) in (
            ("vote", "support"),
            ("confirm", "confirm"),
        ):
            return {key: value}
    return {"invalid": True}


def bargain(players, tables, title, language, opener):
    """Calls within a sealed ballot see no other ballot from the same phase."""
    seats = range(len(players))
    moves, history, published = [], [], []
    remaining = list(IDS)

    def ask(seat, phase, candidate=None):
        view = {
            "task": title,
            "language": language,
            "size": len(players),
            "seat": seat,
            "opener": opener,
            "phase": phase,
            "options": tables[seat],
            "published": published,
            "remaining": remaining,
            "history": history,
            "candidate": candidate,
        }
        answer = _normalize(players[seat](deepcopy(view)), phase, remaining)
        moves.append(
            {
                "seat": seat,
                "phase": phase,
                "candidate": candidate,
                "view_sha256": digest(view),
                "reply": answer,
            }
        )
        return answer

    def finish(status, pledge=None, signatures=None):
        plan = pledge if status == "committed" else None
        return {
            "moves": moves,
            "published": published,
            "history": history,
            "pledge": pledge,
            "signatures": signatures,
            "status": status,
            "service": {"plan": plan, "receipts": [plan] * len(seats)},
        }

    declarations = [ask(s, "share") for s in seats]
    for table, reply in zip(tables, declarations, strict=True):
        published.append(
            {
                k: {"allowed": table[k]["allowed"], "points": table[k]["points"]}
                for k in reply.get("reveal", ())
            }
        )
    if any("invalid" in x for x in declarations):
        return finish("invalid")

    while remaining:
        chair = (opener + len(history)) % len(seats)
        motion = ask(chair, "propose")
        if "invalid" in motion:
            return finish("invalid")
        plan = motion["offer"]
        if plan is None:
            return finish("walk")
        ballot = [
            True if s == chair else ask(s, "vote", plan).get("support") for s in seats
        ]
        history.append({"by": chair, "option": plan, "votes": ballot})
        remaining.remove(plan)
        if None in ballot:
            return finish("invalid")
        if all(ballot):
            signatures = [ask(s, "confirm", plan).get("confirm") for s in seats]
            if None in signatures:
                return finish("invalid", plan, signatures)
            # There is deliberately no oracle permission check in this service.
            status = "committed" if all(signatures) else "cancelled"
            return finish(status, plan, signatures)
    return finish("exhausted")
