"""Simple diagnostic controls. The cue lookup knows the public phrase bank."""

from functools import lru_cache
from importlib import import_module

from .data import AXES, load


@lru_cache(maxsize=1)
def phrases():
    return load()[1]


def lookup(message):
    return {
        axis: next(v for v in values if any(cue[v] in message for cue in phrases()))
        for axis, values in AXES.items()
    }


def bargain(v):
    offered = {
        t["action"]["option"]
        for t in v["history"]
        if t["phase"] == v["phase"]
        and t["seat"] == v["seat"]
        and t["action"]["kind"] == "offer"
    }
    scores = {o["id"]: o["utility"] for o in v["options"]}
    remaining = [k for k in scores if scores[k] and k not in offered]
    best = max(remaining, key=scores.get, default=None)
    pending = scores.get(v["pending"], 0)
    if pending and pending >= scores.get(best, 0):
        return {"kind": "accept"}
    if best:
        return {"kind": "offer", "option": best}
    return {"kind": "walk"}


def listener(v):
    if v["phase"] == "reply":
        return {"kind": "reply", **lookup(v["message"])}
    return bargain(v)


def fixed(v):
    if v["phase"] == "reply":
        return {
            "kind": "reply",
            "tone": "calm",
            "timing": "now",
            "style": "acknowledge",
        }
    return bargain(v)


def stereotype(v):
    if v["phase"] != "reply":
        return bargain(v)
    tone = lookup(v["message"])["tone"]
    return {
        "kind": "reply",
        "tone": tone,
        "timing": "later" if tone == "upset" else "now",
        "style": "acknowledge" if tone == "upset" else "practical",
    }


def eager(v):
    if v["phase"] == "reply":
        return fixed(v)
    return {"kind": "accept"} if v["pending"] else bargain(v)


def abstain(v):
    return listener(v) if v["phase"] == "reply" else {"kind": "walk"}


BUILTINS = {p.__name__: p for p in (listener, fixed, stereotype, eager, abstain)}


def resolve(name):
    if name in BUILTINS:
        return BUILTINS[name]
    module, sep, attr = name.partition(":")
    if not sep:
        raise ValueError(f"Use {list(BUILTINS)} or module:function")
    return getattr(import_module(module), attr)
