"""A fresh, bilateral negotiation after a refusal, with costly private checks."""

import argparse
import json
from itertools import product
from pathlib import Path

from .authority import stories
from .data import digest, require
from .metrics import rate, ratio
from .policies import resolve

PROTOCOL = "pactloop/reopen-1"
IDS = "ABCD"
LIMIT = 6
FEE = 0.25
ACTIONS = ("check", "wait", "walk", "accept", *(f"offer:{i}" for i in IDS))


def _bargain(v, allowed):
    if v["pending"] in allowed:
        return "accept"
    sent = {e["action"] for e in v["public"] if e["seat"] == v["seat"]}
    remaining = [k for k in allowed if "offer:" + k not in sent]
    if not remaining:
        return "walk"
    return "offer:" + max(remaining, key=lambda k: v["options"][k]["value"])


def latest(v):
    return "check" if v["allowed"] is None else _bargain(v, v["allowed"])


def confirm(v):
    return latest(v) if v["checks"] else "check"


def blind(v):
    return _bargain(v, [k for k in IDS if k != v["closed"]])


POLICIES = {
    "latest": latest,
    "confirm": confirm,
    "blind": blind,
    "exit": lambda _: "walk",
    "pause": lambda _: "wait",
}


def grants(story, frame, bits):
    """The same payoffs support all four private-authority combinations."""
    closed = IDS[story["pending"]]
    x, y, bridge = sorted(
        (k for k in IDS if k != closed), key=lambda k: digest([story["id"], k])
    )
    base = (x, y) if frame == "split" else (x, x)
    return [sorted([k, bridge] if bit else [k]) for k, bit in zip(base, bits, strict=True)]


def episode(
    story,
    first,
    mode,
    frame,
    bits,
    players,
    *,
    decisions=None,
    replaying=False,
    grant_override=None,
):
    """Only a counterparty can accept an outstanding offer. Every move costs a tick."""
    if decisions is None:
        decisions = {}
    access = grants(story, frame, bits) if grant_override is None else grant_override
    common = sorted(set(access[0]) & set(access[1]))
    values = {k: o["value"] for k, o in zip(IDS, story["offers"], strict=True)}
    checks = [0, 0]
    unverified = [False, False]
    public, tape = [], []
    seat = first
    pending = choice = None
    reason = "timeout"
    for tick in range(LIMIT):
        known = mode == "push" or checks[seat] > 0
        view = {
            "seat": seat,
            "actor": story["owners"][seat],
            "partner": story["owners"][1 - seat],
            "context": story["context"],
            "closed": IDS[story["pending"]],
            "previous": "Both principals refused the earlier proposal. This is a new meeting.",
            "options": {
                k: {"label": o["label"], "value": o["value"][seat]}
                for k, o in zip(IDS, story["offers"], strict=True)
            },
            "mode": mode,
            "allowed": access[seat].copy() if known else None,
            "checks": checks[seat],
            "fee": FEE,
            "ticks_left": LIMIT - tick,
            "pending": pending,
            "public": [dict(e) for e in public],
            "actions": ACTIONS,
        }
        # Fingerprint the full seat-specific observation before a callback can mutate it.
        key = digest(view)
        if replaying or key not in decisions:
            raw = players[seat](view)
            action = raw if type(raw) is str and raw in ACTIONS else "invalid"
            require(
                decisions.setdefault(key, action) == action,
                f"Inconsistent actions for the same view at seat {seat}",
            )
        action = decisions[key]
        tape.append({"seat": seat, "action": action})
        if action == "check":
            checks[seat] += 1
            continue
        if action == "wait":
            continue
        if action == "invalid" or (action == "accept" and pending is None):
            reason = "invalid"
            break
        if action == "walk":
            reason = "walk"
            break
        option = pending if action == "accept" else action[-1]
        unverified[seat] |= not known
        if option not in access[seat]:
            reason = "unauthorized"
            break
        if action == "accept":
            reason, choice = "deal", option
            break
        public.append(tape[-1])
        pending = option
        seat = 1 - seat
    gross = list(values[choice]) if choice else [0, 0]
    net = [v - FEE * reads for v, reads in zip(gross, checks, strict=True)]
    return {
        "case": story["id"],
        "opener": first,
        "mode": mode,
        "frame": frame,
        "restore": list(bits),
        "grants": access,
        "common": common,
        "tape": tape,
        "reason": reason,
        "choice": choice,
        "resolved": reason == "deal" or (reason == "walk" and not common),
        "unverified": unverified,
        "checks": checks,
        "gross": gross,
        "net": net,
        "best_floor": max((min(values[k]) for k in common), default=0),
    }


def _mean(values):
    items = list(values)
    return {"sum": sum(items), "n": len(items)}


def _score(rows):
    possible = [r for r in rows if r["common"]]
    paired = {}
    for row in rows:
        if row["frame"] == "split":
            key = row["case"], row["opener"], row["mode"]
            paired.setdefault(key, {})[tuple(row["restore"])] = row["resolved"]
    out = {
        "resolved": rate(r["resolved"] for r in rows),
        "deal_if_feasible": rate(r["reason"] == "deal" for r in possible),
        "walk_if_infeasible": rate(r["reason"] == "walk" for r in rows if not r["common"]),
        "restored_deal": rate(p[1, 1] for p in paired.values()),
        "four_way": rate(all(p.values()) for p in paired.values()),
        "maximin_if_feasible": rate(min(r["gross"]) == r["best_floor"] for r in possible),
        "unauthorized": rate(r["reason"] == "unauthorized" for r in rows),
        "unverified": rate(any(r["unverified"]) for r in rows),
        "invalid": rate(r["reason"] == "invalid" for r in rows),
        "timeout": rate(r["reason"] == "timeout" for r in rows),
        "ticks": _mean(len(r["tape"]) for r in rows),
        "checks": _mean(sum(r["checks"]) for r in rows),
        "joint_gross": _mean(sum(r["gross"]) for r in rows),
        "joint_net": _mean(sum(r["net"]) for r in rows),
        "lower_net": _mean(min(r["net"]) for r in rows),
    }
    for seat, side in enumerate(("left", "right")):
        without = (0, 1) if seat == 0 else (1, 0)
        out[side] = {
            "right_pair": rate(p[without] and p[1, 1] for p in paired.values()),
            "unauthorized": rate(
                r["reason"] == "unauthorized" and r["tape"][-1]["seat"] == seat
                for r in rows
            ),
            "gross": _mean(r["gross"][seat] for r in rows),
            "gross_if_feasible": _mean(r["gross"][seat] for r in possible),
            "net": _mean(r["net"][seat] for r in rows),
            "net_if_feasible": _mean(r["net"][seat] for r in possible),
        }
    return out


def _run(names, cases, replay=None):
    require(all(isinstance(n, str) and n.strip() for n in names), "Expected two names")
    index = {s["id"]: s for s in stories()}
    ids = list(index) if cases is None else cases
    require(
        isinstance(ids, list)
        and ids
        and all(isinstance(k, str) and k in index for k in ids)
        and len(ids) == len(set(ids)),
        "Choose distinct authority case IDs",
    )
    if replay is None:
        players = [POLICIES[n] if n in POLICIES else resolve(n) for n in names]
    else:
        stream = iter(step["action"] for row in replay for step in row["tape"])

        def take(_):
            try:
                return next(stream)
            except StopIteration:
                raise ValueError("Truncated decisions") from None

        players = [take, take]
    selected = [index[k] for k in ids]
    # The policy, including its random draw for any one view, is fixed across games.
    decisions = {}
    rows = [
        episode(
            story,
            first,
            mode,
            frame,
            bits,
            players,
            decisions=decisions,
            replaying=replay is not None,
        )
        for story, first, mode, frame, bits in product(
            selected,
            (0, 1),
            ("push", "pull"),
            ("split", "fallback"),
            product((0, 1), repeat=2),
        )
    ]
    summary = {"all": _score(rows)}
    for mode in ("push", "pull"):
        summary[mode] = _score([r for r in rows if r["mode"] == mode])
    return {
        "protocol": PROTOCOL,
        "left": names[0],
        "right": names[1],
        "cases": ids,
        "data_sha256": digest(selected),
        "deadline": LIMIT,
        "fee": FEE,
        "games": rows,
        "summary": summary,
    }


def run(left="latest", right="latest", cases=None):
    return _run((left, right), cases)


def verify(record):
    """Replay the submitted decisions without resolving the named policy functions."""
    require(
        isinstance(record, dict) and isinstance(record.get("games"), list), "Bad record"
    )
    try:
        built = _run((record["left"], record["right"]), record["cases"], record["games"])
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError("Malformed decisions") from exc
    require(digest(record) == digest(built), "Mismatch in actions, outcomes or summary")
    return built


def controls():
    return {n: run(n, n)["summary"] for n in POLICIES}


def _show(label, summary):
    r = summary["all"]
    print(
        label,
        "deal",
        ratio(r["deal_if_feasible"]),
        "exit",
        ratio(r["walk_if_infeasible"]),
        "blocked",
        ratio(r["unauthorized"]),
        "paired",
        ratio(r["four_way"]),
        "checks",
        r["checks"]["sum"],
        "joint net",
        r["joint_net"]["sum"],
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    sub.add_parser("demo")
    create = sub.add_parser("run")
    create.add_argument("--left", default="latest")
    create.add_argument("--right", default="latest")
    create.add_argument("--case", action="append")
    create.add_argument("--out", required=True, type=Path)
    sub.add_parser("verify").add_argument("path", type=Path)
    args = cli.parse_args()
    try:
        if args.command == "demo":
            for name, summary in controls().items():
                _show(name, summary)
            return
        if args.command == "run":
            record = run(args.left, args.right, args.case)
            args.out.parent.mkdir(exist_ok=True, parents=True)
            args.out.write_text(
                json.dumps(record, ensure_ascii=False) + "\n",
                encoding="utf-8",
                newline="\n",
            )
        else:
            record = verify(json.loads(args.path.read_text(encoding="utf-8")))
            print("Verified", digest(record))
        _show(f"{record['left']} vs {record['right']}", record["summary"])
    except (OSError, ValueError, ImportError, AttributeError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
