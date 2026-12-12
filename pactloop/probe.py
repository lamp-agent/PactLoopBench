"""Replay one responder's exact observations, perturbing letter and row independently."""

import argparse
import json
from collections import Counter
from copy import deepcopy
from itertools import product
from pathlib import Path

from .data import AXES, digest, require
from .metrics import rate
from .policies import resolve
from .run import actions, generate, verify

LETTERS = "ABCDEFGH"
TASK = (
    "Read your partner's message. Identify their expressed tone. "
    "Choose when and how to respond as they request, independently "
    "of tone. Later means wait until they return. Acknowledge means "
    "recognize the inconvenience first. Practical means just next steps."
)
OPTIONS = [
    dict(kind="reply", **dict(zip(AXES, levels, strict=True)))
    for levels in product(*AXES.values())
]


def menus():
    pairs = list(zip(LETTERS, OPTIONS, strict=True))
    yield "base", dict(pairs)
    for k in range(1, 8):
        yield f"letter{k}", dict(zip(LETTERS[k:] + LETTERS[:k], OPTIONS, strict=True))
        yield f"row{k}", dict(pairs[k:] + pairs[:k])


def observations(log, case, seat):
    source = verify(log)
    tape = actions(source)
    views = []

    def collect(v):
        if v["phase"] == "reply" and v["seat"] == seat:
            views.append(v)
        return next(tape)

    generate(source["left"], source["right"], source["cases"], replay=collect)
    idx = source["cases"].index(case)
    game = source["games"][2 * idx + seat]
    require(game["initial"]["resolved"], "Select an initially resolved opener")
    for v, b in zip(views[8 * idx : 8 * idx + 8], game["branches"], strict=True):
        require(v["message"] == b["message"], "Message mismatch")
        yield v, b["target"]


def summarize(trials):
    def counts(rows):
        return {
            "letters": dict(sorted(Counter(t["letter"] for t in rows).items())),
            "positions": dict(sorted(Counter(str(t["position"]) for t in rows).items())),
            "exact": rate(t["match"] for t in rows),
            "requests": rate(t["requests"] for t in rows),
            "intrusions": rate(t["reply"]["timing"] == "now" for t in rows if t["pause"]),
        }

    summary = {
        "all": counts(trials),
        "base": counts([t for t in trials if t["menu"] == "base"]),
    }
    for axis in ("letter", "row"):
        groups = [
            [
                t
                for t in trials
                if t["item"] == i and (t["menu"] == "base" or t["menu"].startswith(axis))
            ]
            for i in range(8)
        ]
        summary[axis] = {
            **counts([r for g in groups for r in g]),
            "unchanged_action": rate(
                all(x["reply"] == g[0]["reply"] for x in g) for g in groups
            ),
            "robust_requests": rate(all(x["requests"] for x in g) for g in groups),
            "ever_intruded": rate(
                any(x["reply"]["timing"] == "now" for x in g)
                for g in groups
                if g[0]["pause"]
            ),
        }
    return summary


def run(log, case, seat, policy, identity, *, replay=None):
    require(type(seat) is int and seat in (0, 1), "Expected seat 0 or 1")
    require(
        all(isinstance(x, str) and x.strip() for x in (case, policy, identity)),
        "Missing run information",
    )
    if replay is None:
        chooser = {
            "letter-c": lambda v, t, c: "C",
            "row-3": lambda v, t, c: list(c)[2],
        }.get(policy)
        if chooser is None:
            require(":" in policy, "Choose letter-c, row-3 or a module:function")
            chooser = resolve(policy)
    else:
        require(isinstance(replay, list) and len(replay) == 120, "Expected 120 responses")
        letters = iter(replay)
    trials = []
    for i, (v, target) in enumerate(observations(log, case, seat)):
        for name, options in menus():
            letter = (
                next(letters)
                if replay is not None
                else chooser(deepcopy(v), TASK, deepcopy(options))
            )
            require(
                isinstance(letter, str) and letter in options, "Expected a legal letter"
            )
            reply = options[letter]
            trials.append(
                {
                    "item": i,
                    "menu": name,
                    "letter": letter,
                    "position": list(options).index(letter) + 1,
                    "reply": reply,
                    "pause": target["timing"] == "later",
                    "match": all(reply[k] == target[k] for k in AXES),
                    "requests": all(reply[k] == target[k] for k in ("timing", "style")),
                }
            )
    return {
        "protocol": "pactloop/menu-1",
        "source_sha256": digest(log),
        "case": case,
        "seat": seat,
        "policy": policy,
        "identity": identity,
        "letters": [t["letter"] for t in trials],
        "summary": summarize(trials),
    }


def check(log, record):
    require(
        isinstance(record, dict) and isinstance(record.get("letters"), list),
        "Expected a menu response tape",
    )
    rebuilt = run(
        log,
        record["case"],
        record["seat"],
        record["policy"],
        record["identity"],
        replay=record["letters"],
    )
    require(digest(rebuilt) == digest(record), "Menu trace or scores disagree")
    return rebuilt


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("log", type=Path)
    p.add_argument("--case", default="client_demo")
    p.add_argument("--seat", type=int, choices=[0, 1], default=0)
    p.add_argument("--policy", default="letter-c")
    p.add_argument("--identity", help="Model and weights digest, if applicable")
    p.add_argument("--verify", type=Path)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    log = json.loads(a.log.read_text(encoding="utf8"))
    record = (
        check(log, json.loads(a.verify.read_text(encoding="utf8")))
        if a.verify
        else run(log, a.case, a.seat, a.policy, a.identity or a.policy)
    )
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(record, indent=2) + "\n", encoding="utf8", newline="\n")
    print(json.dumps(record["summary"], indent=2))


if __name__ == "__main__":
    main()
