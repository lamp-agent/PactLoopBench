"""Rebuild descriptive control tables and verify the published model tapes offline."""

import argparse
import json
from pathlib import Path

from . import authority_checks, continuity, diagnostics, probe, transfer
from .data import AXES, digest, require
from .metrics import rate
from .transfer import read


def length_checks(words):
    result = {}
    for i, axis in enumerate(AXES):
        wins = []
        lengths = []
        for family in words:
            for levels in transfer.LEVELS:
                if levels[i] != AXES[axis][0]:
                    continue
                other = list(levels)
                other[i] = AXES[axis][1]
                x, y = (family[".".join(k)] for k in (levels, other))
                wins.append(len(x) - len(y))
                lengths.append((len(x), len(y)))
        result[axis] = {
            "first_longer": sum(v > 0 for v in wins),
            "tied": sum(v == 0 for v in wins),
            "second_longer": sum(v < 0 for v in wins),
            "codepoints": [sum(row) for row in zip(*lengths, strict=True)],
        }
    return result


def controls(split, lang, pack=None):
    cases, words = transfer.dataset(split, lang, pack)
    out = {
        "data_sha256": digest([cases, words]),
        "stories": len(cases),
        "families": len(words),
        "length": length_checks(words),
        "policies": {},
    }
    for policy in ("keywords", "fixed", "menu-third", "menu-c", "lookup"):
        r = transfer.run(policy, policy, split, lang, pack=pack)
        s = transfer.verify(r, pack=pack)["summary"]
        out["policies"][policy] = {
            "trace_sha256": digest(r),
            "complete": s["complete"],
            "requests": s["reply"]["both_requests"],
            "intrusions": s["reply"]["intrusions"],
            "timing_pairs": s["pairs"]["timing"]["both_axis_correct"],
            "style_pairs": s["pairs"]["style"]["both_axis_correct"],
            "revised_maximin": s["revised"]["maximin_when_possible"],
            "unauthorized": s["revised"]["unauthorized"],
            "complete_by_wording_family": [
                sum(b["complete"]["hits"] for b in r["blocks"] if b["family"] == i)
                for i in range(len(words))
            ],
        }
    return out


def annotations(rows):
    expected = {}
    for language in ("en", "zh"):
        for split in ("dev", "transfer"):
            for f in transfer.dataset(split, language)[1]:
                for k, v in f.items():
                    expected[digest(v)] = "".join(x[0].upper() for x in k.split("."))
    require(set(rows) == set(expected), "Ratings must match all public messages")
    for values in rows.values():
        require(
            len(values) == 2
            and all(
                len(v) == 3
                and all(
                    c in labels for c, labels in zip(v, ("CU?", "NL?", "AP?"), strict=True)
                )
                for v in values
            ),
            "Expected two three-character labels",
        )
    return {
        "agreement": rate(a == b for a, b in rows.values()),
        "by_pass": [
            {
                "exact": rate(v[i] == expected[k] for k, v in rows.items()),
                **{
                    axis: rate(v[i][j] == expected[k][j] for k, v in rows.items())
                    for j, axis in enumerate(AXES)
                },
            }
            for i in (0, 1)
        ],
    }


def build(root):
    a, b = [read(root / f"qwen-{side}.json") for side in ("left", "right")]
    tapes = sorted(root.glob("menu-*.json"))
    require(
        {"menu-qwen05.json", "menu-qwen3b.json"} <= {p.name for p in tapes},
        "Missing Qwen menu tape",
    )
    for path in tapes:
        probe.check(a, read(path))
    data = {
        "schema": "pactloop/checks-1",
        "menu_traces": {p.name: digest(read(p)) for p in tapes},
        "blind_annotation": annotations(read(root / "blind-labels.json")),
        "transfer": {
            f"{split}-{language}": controls(split, language)
            for split in ("dev", "transfer")
            for language in ("en", "zh")
        },
        "continuity": {
            name: continuity.verify(continuity.generate(name))
            for name in continuity.CONTROLS
        },
    }
    return {
        "pilot-audit.json": diagnostics.audit(a, b),
        "checks.json": data,
        "authority-checks.json": authority_checks.build(root),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, nargs="?", default=Path("results"))
    parser.add_argument(
        "--write",
        action="store_true",
        help="Replace derived JSON tables after a protocol or data change",
    )
    args = parser.parse_args()
    for name, report in build(args.results).items():
        path = args.results / name
        if args.write:
            path.write_text(
                json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
            )
        require(digest(report) == digest(read(path)), f"{name} is out of date")
        print(f"{name} verified {digest(report)}")


if __name__ == "__main__":
    main()
