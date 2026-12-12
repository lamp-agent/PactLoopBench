"""Separate unchanged actions from reversed and correctly directed switches."""

import argparse
from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path

from pactloop import authority, contrast
from pactloop.data import require

from .compare_interfaces import check


def category(phase, allow, withdraw):
    commit, exit_action, wait = authority.ACTIONS[phase]
    if allow not in authority.ACTIONS[phase] or withdraw not in authority.ACTIONS[phase]:
        return "invalid"
    if allow == withdraw:
        return "same"
    if wait in (allow, withdraw):
        return "switch_with_wait"
    return "correct" if (allow, withdraw) == (commit, exit_action) else "reversed"


def uniform(phase):
    """One independent, equiprobable draw per branch from its three legal commands."""
    menu = authority.ACTIONS[phase]
    counts = Counter(category(phase, a, b) for a, b in product(menu, repeat=2))
    return {k: Fraction(v, len(menu) ** 2) for k, v in counts.items()}


def classify(rows, phase):
    require(phase in ("manual", "queued"), "Expected an execution task")
    pairs = [r for r in rows if r["phase"] == phase and r["access"] == "current"]
    counts = Counter(
        category(phase, r["allow"]["decision"], r["withdraw"]["decision"]) for r in pairs
    )
    require(len(pairs) == 48, "A complete visible-instruction bank is required")
    require(sum(r["both"] for r in pairs) == counts["correct"], "Wrong pair score")
    return counts


def table(root):
    lines = [
        "| Weight | Interface | Task | Correct | Reversed | Same | Switch with wait | Invalid |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name in ("qwen05", "qwen3b", "smol17"):
        for arm in ("letter", "action"):
            source = root / "interfaces" / name / f"{arm}.json"
            _, rows = check(contrast._read(source), arm)
            for phase in ("queued", "manual"):
                c = classify(rows, phase)
                lines.append(
                    f"| {name} | {arm} | {phase} | {c['correct']} | {c['reversed']} | "
                    f"{c['same']} | {c['switch_with_wait']} | {c['invalid']} |"
                )
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("results", type=Path, nargs="?", default=Path("results"))
    args = p.parse_args()
    print(table(args.results))
    for phase in ("manual", "queued"):
        print(phase, {k: str(v) for k, v in uniform(phase).items()})


if __name__ == "__main__":
    main()
