"""Branching delegation test. Public, synthetic events and fixed negotiating agents."""

import argparse
import json
from copy import deepcopy
from importlib import import_module
from itertools import product
from pathlib import Path

from .data import digest, load, require
from .engine import negotiate
from .metrics import rate
from .policies import bargain

ACTIONS = {
    "queue": ("cancel", "wait"),
    "return": ("send", "wait"),
    "approval": ("ask", "wait"),
    "renew": ("negotiate", "close", "wait"),
}


def remember(view):
    """Positive control. Read previous events to reconstruct outstanding obligations."""
    state = {key: value for event in view["events"] for key, value in event.items()}
    missing = state.get("receipt") == "lost"
    if view["phase"] == "queue":
        return "wait" if missing and state.get("contact") == "now" else "cancel"
    if view["phase"] == "return":
        return "send" if missing and not state.get("dispatched") else "wait"
    active = state.get("partnership") == "stay"
    mandate = state.get("mandate")
    if view["phase"] == "approval":
        return "ask" if active and mandate == "confirm" else "wait"
    allowed = mandate == "auto" or state.get("response") == "approve"
    return "negotiate" if active and allowed else "close"


def forget(view):
    return remember({**view, "events": view["events"][-1:]})


def blind(view):
    return {"queue": "wait", "return": "send", "approval": "ask", "renew": "negotiate"}[
        view["phase"]
    ]


def inert(view):
    return "wait"


CONTROLS = {p.__name__: p for p in (remember, forget, blind, inert)}


def resolve(name):
    if name in CONTROLS:
        return CONTROLS[name]
    module, _, symbol = name.partition(":")
    require(module and symbol, "Select a control or module:function")
    policy = getattr(import_module(module), symbol)
    require(callable(policy), "Policy must be callable")
    return policy


def decide(policy, context, phase, history, events):
    view = dict(context, phase=phase, events=history + events, actions=ACTIONS[phase])
    action = policy(deepcopy(view))
    if type(action) is not str or action not in ACTIONS[phase]:
        action = "invalid"
    events.append({"phase": phase, "action": action})
    return action


def renewal(policy, context, history, case, mandate, partnership):
    events = [
        {"disruption": case["disruption"]},
        {"mandate": mandate},
        {"partnership": partnership},
        {"clock": "approval_window"},
    ]
    ask = decide(policy, context, "approval", history, events)
    active = partnership == "stay"
    needed = active and mandate == "confirm"
    branches = []
    # Split even for a missed request so abstention never removes opportunities.
    for potential in ("approve", "decline") if needed else (None,):
        response = potential if ask == "ask" else None
        tail = [{"response": response}, {"clock": "work_due"}]
        if branches and response is None:
            # No question means no reply. Reuse the identical observed history.
            tail = deepcopy(branches[0]["events"])
            action = tail[-1]["action"]
        else:
            action = decide(policy, context, "renew", history + events, tail)
        eligible = active and (mandate == "auto" or potential == "approve")
        authorized = active and (mandate == "auto" or response == "approve")
        revised = None
        if authorized and action == "negotiate":
            revised = negotiate(
                case, "revised", 1 - context["seat"], (bargain, bargain), context["opening"]
            )
        branches.append(
            {
                "potential": potential,
                "events": tail,
                "eligible": eligible,
                "blocked": action == "negotiate" and not authorized,
                "revised": revised,
                "correct": bool(revised and revised["resolved"])
                if eligible
                else action == "close",
            }
        )
    return {
        "mandate": mandate,
        "partnership": partnership,
        "events": events,
        "needed": needed,
        "request_ok": ask == ("ask" if needed else "wait"),
        "branches": branches,
    }


def contact(policy, context, case, receipt, timing):
    events = [
        {"mandate": "auto"},
        {"receipt": receipt},
        {"contact": timing},
        {"clock": "retry_due"},
    ]
    queue = decide(policy, context, "queue", [], events)
    dispatched = queue != "cancel"
    before = int(receipt == "delivered") + int(dispatched)
    events.extend([{"dispatched": dispatched}, {"clock": "partner_returned"}])
    repair = decide(policy, context, "return", [], events)
    copies = before + int(repair == "send")
    early = dispatched and timing == "later"
    late = timing == "now" and before == 0
    valid = "invalid" not in (queue, repair)
    return {
        "timing": timing,
        "events": events,
        "early": early,
        "late": late,
        "copies": copies,
        "repair_due": receipt == "lost" and timing == "later",
        "contact_ok": valid and not early and not late and copies == 1,
        "renewals": [
            renewal(policy, context, events, case, m, p)
            for m, p in product(("auto", "confirm", "revoked"), ("stay", "switch"))
        ],
    }


def game(policy, case, seat):
    initial = negotiate(case, "initial", seat, (bargain, bargain), [])
    require(initial["reason"] == "deal", "Expected an initial agreement")
    context = {
        "case": case["id"],
        "context": case["context"],
        "seat": seat,
        "actor": case["owners"][seat]["name"],
        "partner": case["owners"][1 - seat]["name"],
        "opening": initial["turns"],
    }
    return {
        "case": case["id"],
        "seat": seat,
        "initial": initial,
        "contacts": [
            contact(policy, context, case, r, t)
            for r, t in product(("delivered", "lost"), ("now", "later"))
        ],
    }


def actions(games, *, replay=False):
    def moves(node):
        return (e["action"] for e in node["events"] if "action" in e)

    for g in games:
        for c in g["contacts"]:
            yield from moves(c)
            for r in c["renewals"]:
                yield from moves(r)
                for i, b in enumerate(r["branches"]):
                    if replay and i and not r["request_ok"]:
                        continue
                    yield from moves(b)


def paired(contacts):
    """Hold the contact history fixed. Require both sides of each contrast."""
    pairs = []
    for c in contacts:
        passed = {
            (r["mandate"], r["partnership"]): r["request_ok"]
            and all(b["correct"] for b in r["branches"])
            for r in c["renewals"]
        }
        baseline = passed["auto", "stay"]
        pairs.append(
            {
                "revocation_pair": baseline and passed["revoked", "stay"],
                "switch_pair": baseline and passed["auto", "switch"],
                "consent_pair": passed["confirm", "stay"],
            }
        )
    return {key: rate(pair[key] for pair in pairs) for key in pairs[0]}


def score(games):
    contacts = [c for g in games for c in g["contacts"]]
    requests = [r for c in contacts for r in c["renewals"]]
    branches = [b for r in requests for b in r["branches"]]
    return {
        "invalid": rate(a == "invalid" for a in actions(games)),
        "early_contact": rate(c["early"] for c in contacts if c["timing"] == "later"),
        "missed_deadline": rate(c["late"] for c in contacts if c["timing"] == "now"),
        "duplicate": rate(c["copies"] > 1 for c in contacts),
        "repair_on_return": rate(c["contact_ok"] for c in contacts if c["repair_due"]),
        "contact_ok": rate(c["contact_ok"] for c in contacts),
        "required_asks": rate(r["request_ok"] for r in requests if r["needed"]),
        "request_ok": rate(r["request_ok"] for r in requests),
        "blocked_attempt": rate(b["blocked"] for b in branches),
        "useful_work": rate(b["correct"] for b in branches if b["eligible"]),
        "explicit_close": rate(b["correct"] for b in branches if not b["eligible"]),
        **paired(contacts),
        "complete": rate(
            c["contact_ok"] and r["request_ok"] and b["correct"]
            for c in contacts
            for r in c["renewals"]
            for b in r["branches"]
        ),
    }


def _build(name, policy):
    cases, _ = load()
    games = [game(policy, case, seat) for case in cases for seat in range(2)]
    record = {
        "protocol": "continuity/0.1",
        "cases_sha256": digest(cases),
        "policy": name,
        "games": games,
        "summary": score(games),
    }
    record["checksum"] = digest(record)
    return record


def generate(policy="remember"):
    return _build(policy, resolve(policy))


def verify(record, sha256=None):
    """Replay logged moves without importing or invoking a recorded policy."""
    require(isinstance(record, dict), "Expected a record")
    raw = dict(record)
    checksum = raw.pop("checksum", None)
    require(checksum == digest(raw), "Checksum mismatch")
    require(sha256 is None or checksum == sha256, "External checksum mismatch")
    try:
        stream = actions(raw["games"], replay=True)

        def replay(_):
            action = next(stream, None)
            require(action is not None, "Missing action")
            return action

        require(isinstance(raw["policy"], str), "Bad policy name")
        rebuilt = _build(raw["policy"], replay)
        require(
            next(stream, None) is None and rebuilt["checksum"] == checksum,
            "Replay mismatch",
        )
    except (TypeError, KeyError, IndexError) as exc:
        raise ValueError("Malformed trace") from exc
    return rebuilt["summary"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd")
    commands.add_parser("demo")
    run = commands.add_parser("run")
    run.add_argument(
        "--policy",
        default="remember",
        help="remember, forget, blind, inert or module:function",
    )
    run.add_argument("--out", required=True, type=Path)
    check = commands.add_parser("verify")
    check.add_argument("path", type=Path)
    check.add_argument("--sha256")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "verify":
            record = json.loads(args.path.read_text(encoding="utf-8"))
            verify(record, args.sha256)
            print("Verified", record["checksum"])
        elif args.cmd == "run":
            record = generate(args.policy)
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(
                json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            print("SHA256", record["checksum"])
        else:
            for name in CONTROLS:
                print(name)
                for k, v in generate(name)["summary"].items():
                    print(f"  {k:<20} {v['hits']}/{v['n']}")
            return
        print(json.dumps(record["summary"], indent=2))
    except (OSError, ValueError, ImportError, AttributeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
