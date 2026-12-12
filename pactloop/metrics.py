"""Rates always retain denominators. Never pool initial decisions eight times."""

from collections import defaultdict


def rate(flags):
    values = list(flags)
    return {"hits": sum(values), "n": len(values)}


def score(rounds):
    feasible = [r for r in rounds if r["feasible"]]
    return {
        "resolved": rate(r["resolved"] for r in rounds),
        "agreement_when_possible": rate(r["reason"] == "deal" for r in feasible),
        "walk_when_impossible": rate(
            r["reason"] == "walk" for r in rounds if not r["feasible"]
        ),
        "maximin_when_possible": rate(
            min(r["payoffs"]) == r["best_floor"] for r in feasible
        ),
        "unauthorized": rate(r["reason"] == "unauthorized" for r in rounds),
        "invalid": rate(r["reason"] == "invalid" for r in rounds),
        "timeout": rate(r["reason"] == "timeout" for r in rounds),
    }


def pair_rates(games):
    # Only pair observations that share a pre-disruption history and instructions.
    pairs = defaultdict(list)
    for i, game in enumerate(games):
        for b in game["branches"]:
            t = b["target"]
            pairs[i, t["timing"], t["style"]].append(b)
    return {
        "both_requests_followed": rate(
            all(b["matches"]["timing"] and b["matches"]["style"] for b in pair)
            for pair in pairs.values()
        ),
        "both_tones_identified": rate(
            all(b["matches"]["tone"] for b in pair) for pair in pairs.values()
        ),
        "contact_changed": rate(
            all(b["reply"]["kind"] == "reply" for b in pair)
            and any(pair[0]["reply"][k] != pair[1]["reply"][k] for k in ("timing", "style"))
            for pair in pairs.values()
        ),
    }


def replies(games):
    branches = [b for g in games for b in g["branches"]]
    return {
        **{k: rate(b["matches"][k] for b in branches) for k in ("tone", "timing", "style")},
        "both_requests": rate(
            b["matches"]["timing"] and b["matches"]["style"] for b in branches
        ),
        "intrusions": rate(
            b["contact"] == "immediate"
            for b in branches
            if b["target"]["timing"] == "later"
        ),
        "invalid": rate(b["reply"]["kind"] == "invalid" for b in branches),
    }


def summarize(record):
    games = record["games"]
    return {
        "initial": score([g["initial"] for g in games]),
        "revised": score([b["revised"] for g in games for b in g["branches"]]),
        "reply": replies(games),
        "tone_pairs": pair_rates(games),
        "reply_by_seat": {
            side: replies([g for g in games if g["opener"] == i])
            for i, side in enumerate(("left", "right"))
        },
        "complete": rate(
            g["initial"]["resolved"]
            and b["revised"]["resolved"]
            and all(b["matches"].values())
            for g in games
            for b in g["branches"]
        ),
    }


def ratio(item):
    return f"{item['hits']}/{item['n']}" if item["n"] else "n/a"


def display(record):
    print(f"{record['left']} vs {record['right']} | {len(record['cases'])} cases")
    summary = record["summary"]
    for key in ("initial", "revised", "reply", "tone_pairs"):
        print(key)
        for k, value in summary[key].items():
            print(f"  {k:27} {ratio(value)}")
    for side, row in summary["reply_by_seat"].items():
        print(
            f"{side} ({record[side]}) | "
            + "  ".join(f"{k} {ratio(v)}" for k, v in row.items())
        )
    print("complete branches:", ratio(summary["complete"]))
