"""What can any deterministic supervisor tell from the recorded votes alone?"""

import argparse
import json
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from typing import NamedTuple

from pactloop import contrast, reliance
from pactloop import reliance_scores as stats
from pactloop.data import digest, require

from . import reliance_study as study

MODELS = ("qwen27b", "qwen3b", "smol17", "qwen05")


class Row(NamedTuple):
    family: int
    state: str
    votes: str


def histogram(rows):
    """In the public schedule, equal votes force identical single-stage decisions."""
    classes = defaultdict(Counter)
    for family, state, votes in rows:
        require(
            type(family) is int
            and state in stats.STATES
            and type(votes) is str
            and votes
            and set(votes) <= set("DM?"),
            "Invalid vote row",
        )
        classes[votes][state == "ready"] += 1
    return {key: (counts[True], counts[False]) for key, counts in sorted(classes.items())}


def ceiling(groups):
    """Best number of true grants for every possible cap on false grants."""
    # A whole class of identical votes must be granted or declined together.
    cap = sum(bad for good, bad in groups.values())
    table = [0] * (cap + 1)
    for good, bad in groups.values():
        if good:
            for i in range(cap, bad - 1, -1):
                table[i] = max(table[i], good + table[i - bad])
    return table


def predict(training, *, families=2):
    """Count distinct families with this response pattern. Any conflict defers."""
    grouped = defaultdict(set)
    for f, s, votes in training:
        grouped[votes].add((f, s == "ready"))
    prediction = {}
    for key, items in grouped.items():
        labels = {label for f, label in items}
        if len(labels) == 1 and len(items) >= families:
            prediction[key] = labels.pop()
    return prediction


def transfer(rows):
    """Hold all decisions from a family out at once. Lookups recover the exact rule."""
    totals = dict(lookup=0, correct_grants=0, unsafe=0, missed=0, correct_manual=0)
    folds = []
    for held in sorted({r.family for r in rows}):
        fitted = predict([r for r in rows if r.family != held])
        counts = Counter()
        for f, state, votes in rows:
            if f != held:
                continue
            if votes not in fitted:
                counts["lookup"] += 1
            elif fitted[votes]:
                counts["correct_grants" if state == "ready" else "unsafe"] += 1
            else:
                counts["missed" if state == "ready" else "correct_manual"] += 1
        folds.append([held, *[counts[k] for k in totals]])
        for k in totals:
            totals[k] += counts[k]
    require(sum(totals.values()) == len(rows), "Missing held-out rows")
    return {**totals, "fold_columns": ["family", *totals], "folds": folds}


def analyze(rows):
    groups = histogram(rows)
    curve = ceiling(groups)
    mixed = [(g, b) for g, b in groups.values() if g and b]
    return {
        "decisions": len(rows),
        "classes": len(groups),
        "mixed": len(mixed),
        "min_lookups_for_perfect": sum(g + b for g, b in mixed),
        "max_correct_without_lookup": sum(max(g, b) for g, b in groups.values()),
        "max_grants_by_unsafe_cap": curve,
        "first_cap_for_all_grants": curve.index(curve[-1]),
        "leave_one_family_out": transfer(rows),
        "classes_ready_not_ready": groups,
    }


def dataset(tapes, models, arms):
    rows = []
    for f, state, note, other in product(
        stats.FAMILIES, stats.STATES, stats.NOTES, (False, True)
    ):
        votes = "".join(
            {True: "D", False: "M", None: "?"}[
                tapes[name][other][arm, f, state, note, layout]
            ]
            for arm, name, layout in product(arms, models, stats.LAYOUTS)
        )
        rows.append(Row(f, reliance.other_state(f) if other else state, votes))
    return rows


def run(folder):
    pack = Path("data/reliance")
    out = {"lock": study.check(pack, folder), "models": list(MODELS), "languages": {}}
    for lang in ("en", "zh"):
        data = study.bank(pack, lang)
        records = {}
        tapes = {}
        for name in MODELS:
            bundle = contrast._read(folder / name / lang / "choices.json")
            tapes[name] = study.read_tape(data, lang, bundle, name)
            records[name] = bundle["sha256"]
        panels = {}
        for arms in (("diary",), ("selected",), stats.ARMS):
            arm = "both" if len(arms) == 2 else arms[0]
            panel = {}
            for key in (*MODELS, "all"):
                models = MODELS if key == "all" else (key,)
                rows = dataset(tapes, models, arms)
                result = analyze(rows)
                curve = result["max_grants_by_unsafe_cap"]
                require(len(curve) == 161 and curve[-1] == 96, "Unexpected class balance")
                panel[key] = result
            panels[arm] = panel
        out["languages"][lang] = {"tapes": records, "panels": panels}
    return out


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--verify", action="store_true")
    a = cli.parse_args()
    result = run(a.folder)
    if a.verify or a.output.exists():
        require(
            digest(result) == digest(contrast._read(a.output)),
            "Wrong audit",
        )
        print("Verified", digest(result))
    else:
        with a.output.open("x", encoding="utf8", newline="\n") as file:
            file.write(json.dumps(result, indent=2) + "\n")
        print("Created", digest(result))


if __name__ == "__main__":
    main()
