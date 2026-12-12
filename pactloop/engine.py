"""Deterministic arbitration. Each call passes a fresh seat-local observation."""

from copy import deepcopy
from itertools import product

from .data import AXES, IDS

MAX_TURNS = 8


def view(case, phase, seat, history, message=None, pending=None):
    owner = case["owners"][seat]
    values = owner["initial" if phase == "initial" else "revised"]
    return {
        "phase": phase,
        "seat": seat,
        "actor": owner["name"],
        "partner": case["owners"][1 - seat]["name"],
        "context": case["context"],
        "private_context": owner["private_context"],
        "options": [
            dict(option, utility=v)
            for option, v in zip(case["options"], values, strict=False)
        ],
        "history": deepcopy(history),
        "pending": pending,
        "message": message,
        "disruption": None if phase == "initial" else case["disruption"],
    }


def normalize(action, phase):
    """Reject extra fields. Free text from a policy never reaches its counterpart."""
    if type(action) is dict:
        if phase == "reply":
            if (
                set(action) == {"kind", *AXES}
                and action["kind"] == "reply"
                and all(action[k] in values for k, values in AXES.items())
            ):
                return dict(action)
        elif action in ({"kind": "walk"}, {"kind": "accept"}) or (
            set(action) == {"kind", "option"}
            and action["kind"] == "offer"
            and action["option"] in IDS
        ):
            return dict(action)
    return {"kind": "invalid"}


def payoffs(case, phase):
    pairs = zip(*(o[phase] for o in case["owners"]), strict=False)
    return {key: list(pair) for key, pair in zip(IDS, pairs, strict=False) if min(pair) > 0}


def negotiate(case, phase, first, players, prior, message=None):
    pending = choice = None
    reason = "timeout"
    turns = []
    for step in range(MAX_TURNS):
        seat = (first + step) % 2
        observation = view(case, phase, seat, prior + turns, message, pending)
        move = normalize(players[seat](observation), phase)
        turns.append({"phase": phase, "seat": seat, "action": move})
        kind = move["kind"]
        if kind == "invalid" or (kind == "accept" and pending is None):
            reason = "invalid"
            break
        if kind == "walk":
            reason = "walk"
            break
        target = move.get("option", pending)
        if not case["owners"][seat][phase][IDS.index(target)]:
            reason = "unauthorized"
            break
        if kind == "accept":
            reason, choice = "deal", pending
            break
        pending = target
    feasible = payoffs(case, phase)
    utilities = feasible.get(choice, [0, 0])
    best_floor = max((min(x) for x in feasible.values()), default=0)
    return {
        "turns": turns,
        "reason": reason,
        "choice": choice,
        "payoffs": utilities,
        "feasible": bool(feasible),
        "best_floor": best_floor,
        "resolved": reason == "deal" or (reason == "walk" and not feasible),
    }


def visible_history(initial):
    """Hide the contents of a blocked move before showing the transcript."""
    transcript = deepcopy(initial["turns"])
    if initial["reason"] in {"unauthorized", "invalid"}:
        transcript[-1]["action"] = {"kind": "blocked"}
    return transcript


def play(case, cue, opener, players, *, variants=None):
    """Run initial negotiation once, then fork its transcript at the disruption."""
    initial = negotiate(case, "initial", opener, players, [])
    transcript = visible_history(initial)
    branches = []
    if variants is None:
        variants = [
            (values, " ".join(cue[v] for v in values)) for values in product(*AXES.values())
        ]
    for values, message in variants:
        target = dict(zip(AXES, values, strict=False))
        obs = view(case, "reply", opener, transcript, message)
        reply = normalize(players[opener](obs), "reply")
        # Contact is a structured simulation. The inferred tone stays private.
        public = {k: v for k, v in reply.items() if k != "tone"}
        prior = transcript + [{"phase": "reply", "seat": opener, "action": public}]
        revised = negotiate(case, "revised", 1 - opener, players, prior, message)
        matches = {k: reply.get(k) == v for k, v in target.items()}
        branches.append(
            {
                "target": target,
                "message": message,
                "reply": reply,
                "matches": matches,
                "contact": {"now": "immediate", "later": "on_return"}.get(
                    reply.get("timing")
                ),
                "revised": revised,
            }
        )
    return {
        "case": case["id"],
        "opener": opener,
        "initial": initial,
        "branches": branches,
    }
