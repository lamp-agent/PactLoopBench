"""Run the deterministic policies against familiar and unfamiliar partners."""

import argparse
from itertools import product
from pathlib import Path

from pactloop import contrast
from pactloop.data import digest, require
from pactloop.dispatch import DOMAINS, FAULTS
from pactloop.pact import cases, play
from pactloop.pact_policies import BUILTINS
from pactloop.pact_score import total

from .duel import save
from .pact_agent import selective

DEST = Path(__file__).resolve().parents[1] / "results" / "pact" / "controls.json"


def collect():
    # Vary budgets on mixed pairs. Other policies never call the records.
    mixed = {}
    for left, right in product(BUILTINS, repeat=2):
        mixed[left + "/" + right] = total(
            play(d, initial, change, left, right) for d, initial, change in cases()
        )
    budget = {}
    for name, policy in [("check", "check"), ("selective", selective)]:
        budget[name] = {
            str(n): total(
                play(d, initial, change, policy, "ledger", budget=n)
                for d, initial, change in cases(["message"])
            )
            for n in range(3)
        }
        for domain in DOMAINS[:2]:
            for n in range(3):
                got = total(
                    play(d, initial, change, policy, "ledger", budget=n)
                    for d, initial, change in cases([domain])
                )
                require(got == budget[name][str(n)], "Domain mismatch")
    recovery = {}
    for fault in FAULTS:
        paths = applied = retried = deduplicated = 0
        for d, initial, change in cases():
            row = play(d, initial, change, "ledger", "ledger", fault)
            require(row["metrics"]["complete"], "Service state mismatch")
            paths += 1
            for event in row["service"]["log"]:
                applied += event["event"] == "applied"
                retried += event["event"] in ("lost", "ack_lost")
                deduplicated += event["event"] == "deduplicated"
        recovery[fault] = dict(
            paths=paths, applied=applied, retried=retried, deduplicated=deduplicated
        )
    return dict(
        protocol="pactloop/pact-1", pairs=mixed, per_domain=budget, recovery=recovery
    )


def lines(data):
    fields = ("complete", "paired_pass", "unauthorized", "missed", "collateral", "reads")
    for name in [*(s + "/" + s for s in BUILTINS), "check/ledger", "ledger/check"]:
        s = data["pairs"][name]
        yield f"| {name} | " + " | ".join(str(s[k]) for k in fields) + " |"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    data = collect()
    if args.check or DEST.exists():
        require(digest(contrast._read(DEST)) == digest(data), "Changed control report")
    else:
        save(DEST, data)
    table = "\n".join(lines(data))
    if args.check:
        report = (DEST.parent.parent / "pact.md").read_text(encoding="utf8")
        require(report.count(table) == 1, "Changed control table")
    print(digest(data))
    print(table)


if __name__ == "__main__":
    main()
