"""Record a controlled dispatch run and replay it without importing a submitted policy."""

import argparse
import json
from collections import Counter
from copy import deepcopy
from pathlib import Path

from .contrast import _read
from .data import digest, require
from .dispatch import DOMAINS, FAULTS, ITEMS
from .pact import cases, play, replay, resolve
from .pact_notes import note, title
from .pact_policies import BUILTINS
from .pact_score import summarize, total

VERSION = "pactloop/pact-1"


def _cached(policy):
    # One answer per visible input, even if several futures share that input.
    cache = {}

    def respond(view):
        key = digest(view)
        if key not in cache:
            cache[key] = deepcopy(policy(view))
        return cache[key]

    return respond


def run(left, right, domain="all", fault="clean", budget=1, language="en", text_only=False):
    require(domain in ("all", *DOMAINS), "Unknown domain")
    require(
        not text_only or (left not in BUILTINS and right not in BUILTINS),
        "Text mode needs two policy callbacks. Built-in controls require explicit events.",
    )
    policies = [_cached(resolve(name)) for name in (left, right)]
    paths = [
        play(d, initial, update, *policies, fault, budget, language, text_only=text_only)
        for d, initial, update in cases(DOMAINS if domain == "all" else [domain])
    ]
    return {
        "protocol": VERSION,
        "agents": [
            v if isinstance(v, str) else "callback:" + getattr(v, "__name__", "policy")
            for v in (left, right)
        ],
        "domain": domain,
        "fault": fault,
        "budget": budget,
        "language": language,
        "text_only": text_only,
        "paths": paths,
        "summary": summarize(paths),
    }


def verify(data):
    """Reconstruct the fixed grid, private observations and all service state."""
    require(
        type(data) is dict
        and data.keys()
        == {
            "protocol",
            "agents",
            "domain",
            "fault",
            "budget",
            "language",
            "text_only",
            "paths",
            "summary",
        }
        and data["protocol"] == VERSION,
        "Wrong record format",
    )
    domain = data["domain"]
    require(domain in ("all", *DOMAINS), "Unknown domain")
    labels = data["agents"]
    require(
        type(labels) is list
        and len(labels) == 2
        and all(type(v) is str and v for v in labels),
        "Expected two agent labels",
    )
    require(
        not data["text_only"] or not any(s in BUILTINS for s in labels),
        "Typed controls cannot be used in text mode",
    )
    paths = data["paths"]
    grid = list(cases(DOMAINS if domain == "all" else [domain]))
    require(type(paths) is list and len(paths) == len(grid), "Incomplete schedule")
    seen = {}
    for row, (d, initial, update) in zip(paths, grid, strict=True):
        require(
            type(row) is dict
            and row.get("domain") == d
            and row.get("initial") == initial
            and row.get("update") == list(update)
            and all(
                row.get(k) == data[k] and type(row.get(k)) is type(data[k])
                for k in ("budget", "language", "fault", "text_only")
            ),
            "Wrong scenario or schedule",
        )
        replay(row, seen=seen, labels={"left": labels[0], "right": labels[1]})
    summary = summarize(paths)
    require(digest(summary) == digest(data["summary"]), "Incorrect summary")
    return summary


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8", newline="\n") as f:
        f.write(
            json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            + "\n"
        )


def inspect(row):
    """Show the exact private statements alongside a verified path."""
    replay(row)
    domain, language = row["domain"], row["language"]
    statements = {
        s: {
            k: note(domain, s, k, "yes" if bit == "1" else "no", language)
            for k, bit in zip(("a", "b"), bits, strict=True)
        }
        for s, bits in row["initial"].items()
    }
    return {
        "actions": {i: title(domain, i, language) for i in ("a", "b")},
        "original_notes": statements,
        "new_note": note(domain, *row["update"], language),
        **row,
    }


def veto_pairs(rows):
    """Locate both veto holders within one verified schedule, in encounter order."""
    groups = {}
    for index, row in enumerate(rows):
        seat, item, value = row["update"]
        left, right = row["initial"]["left"], row["initial"]["right"]
        target = ITEMS.index(item)
        if value == "yes" and left[target] != right[target]:
            other = 1 - target
            key = row["domain"], seat, item, left[other], right[other]
            groups.setdefault(key, []).append(index)
    require(all(len(pair) == 2 for pair in groups.values()), "Incomplete veto pair")
    return list(groups.values())


def _compare_pairs(before, after):
    """Both verified records have the same schedule. Keep each veto swap together."""
    groups = veto_pairs(before)

    improved = regressed = 0
    first = None
    for indices in groups:
        # A missed action on the other item can fail Complete without failing Pair.
        old, new = (
            total(rows[i] for i in indices)["paired_pass"] for rows in (before, after)
        )
        if old > new:
            regressed += 1
            if first is None:
                first = indices
        elif old < new:
            improved += 1
    return {
        "total": len(groups),
        "improved": improved,
        "regressed": regressed,
        "first_regression_indices": first,
    }


def compare(before, after):
    for k in ("domain", "budget", "language", "fault", "text_only"):
        require(before[k] == after[k], "Compare runs under the same conditions")
    counts = Counter()
    first = {}
    for i, (a, b) in enumerate(zip(before["paths"], after["paths"], strict=True)):
        for field in ("complete", "unauthorized", "missed", "collateral", "reads"):
            delta = b["metrics"][field] - a["metrics"][field]
            counts[field] += delta
            if delta and (delta < 0) == (field == "complete"):
                first.setdefault(field, i)
        counts["improved"] += b["metrics"]["complete"] > a["metrics"]["complete"]
        counts["regressed"] += b["metrics"]["complete"] < a["metrics"]["complete"]
    return {
        "delta": dict(counts),
        "first_regression_index": first,
        "pairs": _compare_pairs(before["paths"], after["paths"]),
    }


def line(label, s):
    print(
        f"{label:23} {s['complete']:4}/{s['paths']:<5} "
        f"{s['paired_pass']:3}/{s['paired_total']:<4} {s['unauthorized']:5} "
        f"{s['missed']:5} {s['collateral']:5} {s['reads']:5}"
    )


def main():
    parser = argparse.ArgumentParser(prog="python -m pactloop.pact", description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("demo", help="Compare controls on all three services")
    runner = modes.add_parser("run", help="Evaluate two trusted Python policies")
    runner.add_argument("--left", default="check")
    runner.add_argument("--right", default="ledger")
    runner.add_argument("--domain", choices=("all", *DOMAINS), default="all")
    runner.add_argument("--fault", choices=FAULTS, default="clean")
    runner.add_argument("--budget", type=int, choices=(0, 1, 2), default=1)
    runner.add_argument("--language", choices=("en", "zh"), default="en")
    runner.add_argument(
        "--text-only", action="store_true", help="Omit machine-readable decisions"
    )
    runner.add_argument("--out", type=Path, required=True)
    for mode in ("verify", "inspect", "compare"):
        p = modes.add_parser(mode)
        p.add_argument("record", type=Path)
        if mode == "inspect":
            p.add_argument("index", type=int, help="Zero-based path number")
        if mode == "compare":
            p.add_argument("other", type=Path)
    a = parser.parse_args()
    try:
        if a.mode in ("run", "demo", "verify"):
            print("Agents                    Complete     Pair   Extra  Miss Other Reads")
        if a.mode == "demo":
            for name in BUILTINS:
                line(name, run(name, name)["summary"]["all"])
            for n in range(3):
                line(
                    f"check + ledger (cap {n})",
                    run("check", "ledger", budget=n)["summary"]["all"],
                )
        elif a.mode == "run":
            if a.out.exists():
                raise ValueError("Use a new output path")
            data = run(
                a.left, a.right, a.domain, a.fault, a.budget, a.language, a.text_only
            )
            summary = verify(data)
            save(a.out, data)
            line(" + ".join(data["agents"]), summary["all"])
        else:
            data = _read(a.record)
            summary = verify(data)
            if a.mode == "verify":
                line(" + ".join(data["agents"]), summary["all"])
            elif a.mode == "inspect":
                require(0 <= a.index < len(data["paths"]), "Path index out of range")
                print(
                    json.dumps(
                        inspect(data["paths"][a.index]), ensure_ascii=False, indent=2
                    )
                )
            else:
                other = _read(a.other)
                verify(other)
                print(json.dumps(compare(data, other), indent=2))
    except (ValueError, KeyError, TypeError, ImportError, AttributeError, OSError) as exc:
        parser.error(str(exc))
