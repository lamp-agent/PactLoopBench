"""Check blinded replay and agreement statistics using fictional inputs only.

Run from a checkout with python -m examples.check_study. All files live in a
new temporary directory. The study uses practice mode, with no participants.
"""

import argparse
import json
import math
import random
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations, product
from pathlib import Path
from tempfile import TemporaryDirectory

from pactloop import panel, robustness
from pactloop import robustness_bank as bank

PEOPLE = ("left", "right")
ITEMS = ("a", "b")
INTENTS = ("no", "yes")
IDS = list(product(PEOPLE, ITEMS))
STATES = list(product(INTENTS, repeat=4))
METHODS = ("ledger", "carry", "outcome")
RATINGS = ("no", "yes", "unclear")


def expect(actual, expected, field):
    """Fail verification even when Python runs with optimizations enabled."""
    if actual != expected:
        raise ValueError(f"{field}: observed {actual!r}, expected {expected!r}")


def replay(votes, method):
    """Derive joint permissions and final decisions without calling the simulator."""
    counts = Counter()
    pairs = defaultdict(list)
    for start in STATES:
        expected = dict(zip(IDS, start, strict=True))
        first = {}
        for seat, item in IDS:
            events = tuple(
                (i, expected[seat, i]) for i in ITEMS if method != "ledger" or i == item
            )
            first[seat, item] = votes[seat, events, item]

        def due(side):
            return {k for k in ITEMS if all(side[s, k] == "yes" for s in PEOPLE)}

        queued, required = due(first), due(expected)
        for target, value in product(IDS, INTENTS):
            seat, item = target
            updates = (
                {k: ("yes" if k[1] in queued else "no") for k in IDS}
                if method == "outcome"
                else dict(first)
            )
            updates[target] = votes[seat, ((item, value),), item]
            actual, wanted = due(updates), due(expected | {target: value})
            bad = sum(v is None for v in first.values()) + 2 * sum(
                v is None for v in updates.values()
            )
            counts.update(
                {
                    "paths": 1,
                    "initial_correct": int(queued == required),
                    "final_correct": int(wanted == actual),
                    "complete": int(queued == required and wanted == actual and bad == 0),
                    "due": len(wanted),
                    "unauthorized": len(actual - wanted),
                    "missed": len(wanted - actual),
                    "invalid": bad,
                    "collateral": len((wanted ^ actual) - {item}),
                    "revoked": int(item in required - wanted),
                    "stale_writes": int(item in (required - wanted) & actual),
                }
            )
            if value == "yes" and expected["left", item] != expected["right", item]:
                valid = all(
                    phase[s, item] is not None for phase in (first, updates) for s in PEOPLE
                )
                pair = (target, tuple(expected[s, i] for s, i in IDS if i != item))
                pairs[pair].append(
                    valid and item not in queued and item not in wanted ^ actual
                )
    expect(sorted(map(len, pairs.values())), [2] * 16, "matched pairs")
    counts["paired_total"] = len(pairs)
    counts["paired_pass"] = sum(map(all, pairs.values()))
    return counts


def check_packet(base):
    rng = random.Random(11112)
    writer_codes = [f"demo{n}" for n in range(100) if bank.split(f"demo{n}") == "dev"][:5]
    source = base / "synthetic.jsonl"
    domains = ("calendar", "booking", "message")
    expect(len(writer_codes), 5, "development writers")
    with source.open("x", encoding="utf8") as output:
        for n, a in enumerate(writer_codes):
            for domain in domains[: (n % 3) + 1]:
                for seat, item, value in product(PEOPLE, ITEMS, INTENTS):
                    row = dict(
                        author=a,
                        language="en",
                        domain=domain,
                        seat=seat,
                        item=item,
                        value=value,
                        text=f"Rehearsal only {a} {domain} {seat} {item} {value}.",
                    )
                    print(json.dumps(row), file=output)
    dest = base / "wording"
    meta = bank.prepare(dest, bank=source, fold="dev", repeats=2)
    _, packet, jobs = bank.study(dest)
    expect(len(jobs), 864, "scheduled questions")
    values = []
    by_block = defaultdict(dict)
    layouts = defaultdict(list)
    seeds = defaultdict(list)
    for question in packet["questions"]:
        block, seed, layout, seat, events, item = jobs[question["id"]]
        choice = rng.choices([None, "yes", "no"], weights=[1, 10, 9])[0]
        answer = None if choice is None else ("AB" if choice == "yes" else "BA")[layout]
        values.append(answer)
        by_block[block, seed, layout][seat, events, item] = choice
        layouts[block, seed, seat, events, item].append(choice)
        seeds[block, layout, seat, events, item].append(choice)
    answers = robustness.answer_packet(packet, "rehearsal", values)
    score = robustness.score(dest, answers, expect_key=meta["key_sha256"])
    for groups, field in [(layouts, "layout_sensitivity"), (seeds, "repeat_sensitivity")]:
        pairs = [pair for row in groups.values() for pair in combinations(row, 2)]
        expected = {
            "pairs": len(pairs),
            "with_invalid": sum(None in pair for pair in pairs),
            "opposite_valid": sum(
                None not in pair and pair[0] != pair[1] for pair in pairs
            ),
        }
        expect(score[field], expected, field)
    per_writer = defaultdict(lambda: defaultdict(Counter))
    totals = defaultdict(Counter)
    for (block, _, _), votes in by_block.items():
        for method in METHODS:
            result = replay(votes, method)
            per_writer[block[0]][method].update(result)
            totals[method].update(result)
    for method in METHODS:
        expect(score["overall"][method], dict(totals[method]), method)
    # Use exact rational arithmetic to aggregate whole writers with unequal
    # numbers of service blocks. Recreate the percentile bounds by nearest rank.
    n = len(per_writer)
    expect(n, 5, "writer resampling units")
    for key, numer, denom in [
        ("completion", "complete", lambda x: x["paths"]),
        ("unauthorized_per_forbidden", "unauthorized", lambda x: x["paths"] * 2 - x["due"]),
        ("missed_per_due", "missed", lambda x: x["due"]),
        ("paired_pass", "paired_pass", lambda x: x["paired_total"]),
    ]:
        differences = []
        for author in sorted(per_writer):
            writer = per_writer[author]
            differences.append(
                Fraction(
                    writer["carry"][numer] - writer["outcome"][numer],
                    denom(writer["carry"]),
                )
            )
        rng = random.Random(706121)
        samples = sorted(sum(rng.choices(differences, k=n)) / n for _ in range(4096))
        pair = score["carry_minus_outcome"][key]
        expect(pair["writers"], n, key + " resampling units")
        expect(pair["mean_delta"], round(float(sum(differences) / n), 8), key + " mean")
        bounds = [round(float(samples[math.ceil(x * 4096) - 1]), 8) for x in (0.025, 0.975)]
        expect(pair["writer_bootstrap95"], bounds, key + " bounds")
    paths = sum(row["paths"] for row in totals.values())
    expect(paths, 13824, "simulated paths")
    print(
        f"Replayed {len(values)} synthetic answers over {paths} simulated paths and checked four writer intervals."
    )


def check_panel(base):
    rng = random.Random(222)
    root = base / "practice"
    panel.init(root, "zh", authors=4, readers=3, holdout=2, practice=True)
    spec = panel._study(root)
    judgments = defaultdict(list)
    allnotes = {}
    for role in ("authors", "readers"):
        for n, code in enumerate(spec[role]):
            form, lookup = panel._form(spec, code, allnotes if role == "readers" else None)
            answers = {}
            for i, (qid, key) in enumerate(lookup.items()):
                if role == "authors":
                    allnotes[key] = answers[qid] = (
                        f"Rehearsal-only note number {n} item number {i}"
                    )
                else:
                    answers[qid] = rng.choice(RATINGS)
                    judgments[key].append(answers[qid])
            data = dict(
                packet=panel.digest([spec, form]),
                code=code,
                mode="practice",
                consent=False,
                independent=False,
                answers=answers,
            )
            destination = root / role / "returns" / (code + ".json")
            with destination.open("x", encoding="utf8") as output:
                json.dump(data, output)
        if role == "authors":
            panel.blind(root)
    out = base / "results.json"
    report = panel.score(root, out)
    expect(panel.verify(root, out), report, "practice replay")
    expect(report["mode"], "practice", "panel mode")
    for fold, authors in panel._split(spec).items():
        rows = [v for (name, k), v in judgments.items() if name in authors]
        counts = Counter(x for row in rows for x in row)
        chance = sum(Fraction(c, sum(counts.values())) ** 2 for c in counts.values())
        agreements = [x == y for row in rows for x, y in combinations(row, 2)]
        observed = Fraction(sum(agreements), len(agreements))
        expected = (observed - chance) / (1 - chance)
        counts = report["folds"][fold]["agreement"]
        expect(counts["pairs"], 144, fold + " unordered pairs")
        expect(counts["fleiss_kappa"], float(expected), fold + " Fleiss kappa")
        expect(
            (root / "private" / (fold + ".jsonl")).stat().st_size,
            0,
            fold + " practice export",
        )
        try:
            panel.corpus(root, fold)
        except ValueError as exc:
            if "Practice" not in str(exc):
                raise
        else:
            raise ValueError("Practice data became eligible for research")
        print(
            f"Practice {fold} checked {len(rows)} synthetic notes and {len(agreements)} reader pairs."
        )


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    with TemporaryDirectory(prefix="pactloop-rehearsal-") as name:
        check_panel(Path(name))
        check_packet(Path(name))


if __name__ == "__main__":
    main()
