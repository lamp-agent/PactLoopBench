"""Replay four fixed read assignments without changing any model call."""

import argparse
from itertools import product
from pathlib import Path

from pactloop import bench, live
from pactloop.data import digest, require
from pactloop.dispatch import ITEMS, SIDES

from . import check_live
from . import live_study as plan

ORDERS = tuple("".join(items) for items in product(ITEMS, repeat=2))
DECLINE = {"votes": dict.fromkeys(ITEMS, "no")}


def replay(baseline, answers, order):
    """Give each seat one local fixed target, used only after declining both items."""
    require(order in ORDERS, "Choose a draft for each seat")
    targets = dict(zip(SIDES, order, strict=True))
    calls = iter(answers)

    def agent(view):
        prompt, raw = next(calls, (None, None))
        require(prompt == digest(plan.prompt(view)), "Changed question in routing replay")
        reply = plan.read_ballot(raw)
        if view["phase"] == "settle" and reply == DECLINE:
            target = targets[view["seat"]]
            return {"votes": reply["votes"] | {target: "check"}}
        return reply

    agent.label = f"{plan.MODEL}-fixed-{order}"
    record = live.run([agent, agent], language=baseline["language"], **plan.SETTINGS)
    require(next(calls, None) is None, "Unexpected model replies")
    live.verify(record)
    require(
        record["observations"] == baseline["observations"],
        "Read assignment changed a model observation",
    )
    return record


def summarize(baseline, answers):
    result = {}
    for order in ORDERS:
        run = replay(baseline, answers, order)
        double_no = 0
        recovered = new_extra = 0
        for old, row in zip(baseline["paths"], run["paths"], strict=True):
            check_live.check_row(row, 1, "clean")
            before = old["service"]["effects"]
            after = row["service"]["effects"]
            votes = old["responses"]["settle"]
            if all(votes[s] == DECLINE for s in SIDES):
                double_no += 1
                expected = {
                    item: int(order == item * 2 and item in row["wanted"]) for item in ITEMS
                }
                require(after == expected, "Fixed assignment did not resolve as expected")
            for item in ITEMS:
                require(after[item] >= before[item], "Unexpected cancellation")
                if after[item] > before[item]:
                    if item in row["wanted"]:
                        recovered += 1
                    else:
                        new_extra += 1
        counts = run["summary"]["all"]
        result[order] = {
            "sha256": run["sha256"],
            "both_declined_all": double_no,
            "recovered": recovered,
            "new_extra": new_extra,
            **{
                k: counts[k]
                for k in ("reads", "complete", "final_correct", "missed", "unauthorized")
            },
        }
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--language", required=True, choices=plan.LANGUAGES)
    p.add_argument("--order", choices=ORDERS, required=True)
    p.add_argument("--out", type=Path, required=True)
    opt = p.parse_args()
    baseline = plan.replay(opt.language, "both")
    answers = bench.read(plan.RELEASE / f"{opt.language}-both.json")["answers"]
    record = replay(baseline, answers, opt.order)
    bench.write(opt.out, record)
    print(record["sha256"])


if __name__ == "__main__":
    main()
