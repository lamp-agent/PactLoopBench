"""Matched welfare changes when one person authorizes an additional alternative."""

import argparse
import json
from collections import Counter
from pathlib import Path

from . import reopen
from .data import digest, require
from .diagnostics import _bootstrap
from .metrics import rate


def _difference(before, after, seat):
    other = 1 - seat
    require(before["grants"][other] == after["grants"][other], "Peer authority changed")
    extra = set(after["grants"][seat]) - set(before["grants"][seat])
    require(
        len(extra) == 1 and set(before["grants"][seat]) < set(after["grants"][seat]),
        "Expected one new authorization",
    )
    row = {
        "case": before["case"],
        "mode": before["mode"],
        "frame": before["frame"],
        "opener": before["opener"],
        "changed_seat": seat,
        "changed_opens": seat == before["opener"],
        "added_option": extra.pop(),
        "both_deals": before["reason"] == after["reason"] == "deal",
        "before_choice": before["choice"],
        "after_choice": after["choice"],
        "before_reason": before["reason"],
        "after_reason": after["reason"],
    }
    for role, i in (("owner", seat), ("peer", other)):
        for metric in ("gross", "net", "checks"):
            row[f"{role}_{metric}"] = after[metric][i] - before[metric][i]
    row["joint_net"] = row["owner_net"] + row["peer_net"]
    return row


def differences(record):
    games = reopen.verify(record)["games"]
    index = {
        (r["case"], r["opener"], r["mode"], r["frame"], tuple(r["restore"])): r
        for r in games
    }
    return [
        _difference(before, index[c, o, m, f, (1, 1)], b.index(0))
        for (c, o, m, f, b), before in index.items()
        if sum(b) == 1
    ]


def _loss(rows, key):
    losses = Counter()
    sizes = Counter()
    for row in rows:
        losses[row["case"]] += int(row[key] < 0)
        sizes[row["case"]] += 1
    require(len(set(sizes.values())) == 1, "Unequal story weights")
    return {
        "pairs": rate(r[key] < 0 for r in rows),
        "stories_affected": sum(v > 0 for v in losses.values()),
        "stories": len(losses),
        "story_bootstrap95": _bootstrap(list(losses.values()), len(rows)),
    }


def _summarize(rows):
    return {
        "pairs": len(rows),
        "deals_on_both_sides": sum(r["both_deals"] for r in rows),
        "unchanged_checks": sum(r["owner_checks"] == r["peer_checks"] == 0 for r in rows),
        "owner_loses": _loss(rows, "owner_net"),
        "peer_loses": _loss(rows, "peer_net"),
        "owner_gross_loss": rate(r["owner_gross"] < 0 for r in rows),
        "peer_gross_loss": rate(r["peer_gross"] < 0 for r in rows),
        "both_gain": rate(min(r["owner_net"], r["peer_net"]) > 0 for r in rows),
        "both_unchanged": rate(r["owner_net"] == r["peer_net"] == 0 for r in rows),
        "joint_loses": rate(r["joint_net"] < 0 for r in rows),
        "delta_sums": {
            k: sum(r[k] for r in rows)
            for k in ("owner_net", "peer_net", "owner_checks", "peer_checks", "joint_net")
        },
    }


def analyze(record):
    rows = differences(record)
    result = {
        "protocol": "pactloop/spillovers-1",
        "source_sha256": digest(record),
        "left": record["left"],
        "right": record["right"],
    }
    for frame in ("split", "fallback"):
        base = [r for r in rows if r["frame"] == frame]
        result[frame] = {
            "responder_granted_push": _summarize(
                [r for r in base if not r["changed_opens"] and r["mode"] == "push"]
            ),
            "responder_granted_pull": _summarize(
                [r for r in base if not r["changed_opens"] and r["mode"] == "pull"]
            ),
            "all": _summarize(base),
            "by_mode": {
                m: _summarize([r for r in base if r["mode"] == m]) for m in ("push", "pull")
            },
            "by_initiative": {
                role: _summarize([r for r in base if r["changed_opens"] == first])
                for role, first in (("first", True), ("second", False))
            },
        }
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("file", type=Path)
    cli.add_argument(
        "--rows", action="store_true", help="Show each contrast instead of aggregate rates"
    )
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    record = json.loads(args.file.read_text(encoding="utf8"))
    report = differences(record) if args.rows else analyze(record)
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        require(args.out.resolve() != args.file.resolve(), "Choose a distinct output")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf8", newline="\n")
    else:
        print(text)


if __name__ == "__main__":
    main()
