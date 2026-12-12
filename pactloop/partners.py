"""Compare the same representative with each of two partners, after swapping seats."""

import argparse
import json
from itertools import combinations
from pathlib import Path

from . import contrast, transfer
from .data import digest, require
from .engine import visible_history
from .metrics import rate

PAIRS = {
    "duel-smol": ("qwen05", "smol17"),
    "duel-qwen": ("qwen05", "qwen3b"),
    "duel-mixed": ("smol17", "qwen3b"),
}


def _changes(one, two):
    """Align by story, candidate's seat and full message, never by run order."""
    require(one.keys() == two.keys() and one, "Missing matched replies")
    rows = []
    for key, (history, a) in one.items():
        other_history, b = two[key]
        require(
            a["message"] == b["message"] and a["target"] == b["target"],
            "Unmatched messages",
        )
        rows.append(
            {
                "same": history == other_history,
                "reply": a["reply"] != b["reply"],
                "timing": a["reply"].get("timing") != b["reply"].get("timing"),
                "deal": a["revised"]["choice"] != b["revised"]["choice"],
            }
        )
    return {
        name: {
            "changed_" + metric: rate(row[metric] for row in cases)
            for metric in ("reply", "timing", "deal")
        }
        for name, cases in (
            ("all", rows),
            ("same_visible_history", [r for r in rows if r["same"]]),
            ("different_visible_history", [r for r in rows if not r["same"]]),
        )
    }


def _replies(games, index):
    rows = {}
    for placement, match in enumerate(games):
        seat = index ^ placement
        for g in match:
            if g["opener"] != seat:
                continue
            history = digest(visible_history(g["initial"]))
            for b in g["branches"]:
                key = (g["case"], seat, digest(b["target"]))
                require(key not in rows, "Duplicate decision")
                rows[key] = history, b
    return rows


def analyze(matches):
    """Use three complete matches, each identified by its two model labels."""
    weights, common, identities, replies, results = {}, None, set(), {}, {}
    require(len(matches) == 3, "Expected three pairings")
    for names, (ab, ba, manifest) in matches.items():
        require(
            len(names) == 2 and names[0] != names[1] and frozenset(names) not in identities,
            "Repeated or invalid pair",
        )
        identities.add(frozenset(names))
        report = contrast.analyze(ab, ba, manifest)
        cfg = manifest["config"]
        shared = {k: v for k, v in cfg.items() if k != "weights"}
        if common is None:
            common = shared
        require(digest(common) == digest(shared), "Different run settings")
        games = [transfer.reconstruct(t) for t in (ab, ba)]
        for i, name in enumerate(names):
            sha = cfg["weights"][i]
            require(weights.setdefault(name, sha) == sha, "Inconsistent model identity")
            peer = names[1 - i]
            replies.setdefault(name, {})[peer] = _replies(games, i)
            c = report["candidates"]["ab"[i]]
            overall = c["overall"]
            results.setdefault(name, {})[peer] = {
                "contrast_sha256": digest(report),
                "decisions_in_match": report["decisions"],
                **{
                    k: overall[k]
                    for k in (
                        "requests",
                        "intrusions",
                        "missed_now",
                        "timing_pairs",
                        "revised_unauthorized",
                        "revised_benefit_when_feasible",
                        "revised_agreement_when_possible",
                    )
                },
                "h2_intrusions": c["h2"]["intrusions"],
            }
    require(len(weights) == len(set(weights.values())) == 3, "Expected three models")
    require(
        identities == {frozenset(p) for p in combinations(weights, 2)},
        "Incomplete round robin",
    )
    return {
        "schema": "pactloop/partners-1",
        "settings": common,
        "weights": weights,
        "outcomes": results,
        "sensitivity": {name: _changes(*rows.values()) for name, rows in replies.items()},
    }


def build(root, language):
    matches = {}
    for folder, names in PAIRS.items():
        p = root / folder / language
        matches[names] = [
            contrast._read(p / f"{key}.json") for key in ("ab", "ba", "manifest")
        ]
    report = analyze(matches)
    require(report["settings"]["language"] == language, "Unexpected message language")
    for folder, (a, b) in PAIRS.items():
        saved = contrast._read(root / folder / language / "contrast.json")
        require(
            digest(saved) == report["outcomes"][a][b]["contrast_sha256"],
            "Stale comparison",
        )
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--language", choices=("en", "zh"), default="en")
    args = cli.parse_args()
    print(json.dumps(build(args.root, args.language), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
