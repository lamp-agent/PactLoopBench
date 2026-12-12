"""Compare two verified, seat-swapped transfer traces without loading any policy."""

import argparse
import json
import re
from collections import Counter
from fractions import Fraction
from pathlib import Path

from . import transfer
from .data import AXES, digest, require
from .metrics import rate

DUEL = ("menu:examples.duel:first", "menu:examples.duel:second")
SHARED = ("split", "language", "seed", "data_sha256")


def _check_manifest(manifest, ab, traces, decisions):
    """Bind declared A/B weights to the standard duel slots and the supplied files."""
    require(
        isinstance(manifest, dict) and set(manifest) == {"config", "traces", "decisions"},
        "Unexpected duel manifest fields",
    )
    config = manifest["config"]
    require(
        isinstance(config, dict)
        and set(config)
        == {
            "protocol",
            "weights",
            "backend",
            "adapter",
            "split",
            "language",
            "seed",
            "data",
        }
        and config["protocol"] == "pactloop/duel-1"
        and (ab["left"], ab["right"]) == DUEL
        and config["split"] == ab["split"] == "transfer"
        and config["language"] == ab["language"]
        and type(config["seed"]) is int
        and config["seed"] == ab["seed"]
        and config["data"] == ab["data_sha256"],
        "Duel configuration or ordering mismatch",
    )
    weights = config["weights"]
    require(
        isinstance(weights, list)
        and len(weights) == 2
        and weights[0] != weights[1]
        and all(
            isinstance(s, str) and re.fullmatch("[0-9a-f]{64}", s)
            for s in [*weights, config["adapter"]]
        )
        and isinstance(config["backend"], str)
        and config["backend"].strip(),
        "Expected two distinct weight digests, adapter digest and backend",
    )
    require(
        type(manifest["decisions"]) is int
        and manifest["decisions"] == decisions
        and manifest["traces"] == traces,
        "Wrong duel decision count or trace digests",
    )
    return weights


def _paired(game, axis):
    """Match targets within an opening, irrespective of presentation order."""
    groups = {}
    for branch in game["branches"]:
        target = branch["target"]
        key = tuple(target[k] for k in AXES if k != axis)
        groups.setdefault(key, {})[target[axis]] = branch
    for group in groups.values():
        yield tuple(group[value] for value in AXES[axis])


def _tone_errors(pairs, timing):
    # A malformed reply sends nothing. It misses a now request but cannot interrupt.
    def error(branch):
        immediate = branch["contact"] == "immediate"
        return immediate if timing == "later" else not immediate

    errors = Counter()
    for calm, upset in pairs:
        if calm["target"]["timing"] == timing:
            errors[error(calm), error(upset)] += 1
    both = errors[True, True]
    return {
        "n": sum(errors.values()),
        "calm": both + errors[True, False],
        "upset": both + errors[False, True],
        "calm_only": errors[True, False],
        "upset_only": errors[False, True],
        "both": both,
        "neither": errors[False, False],
    }


def _negotiation(rounds):
    feasible = [(r, s) for r, s in rounds if r["feasible"]]

    def ended(r, s, reason):
        return r["reason"] == reason and r["turns"][-1]["seat"] == s

    return {
        "unauthorized": rate(ended(r, s, "unauthorized") for r, s in rounds),
        "invalid": rate(ended(r, s, "invalid") for r, s in rounds),
        "accepted_by_candidate": rate(ended(r, s, "deal") for r, s in feasible),
        "agreement_when_possible": rate(r["reason"] == "deal" for r, _ in feasible),
        "maximin_when_possible": rate(
            min(r["payoffs"]) == r["best_floor"] for r, _ in feasible
        ),
        "benefit_when_feasible": {
            "sum": sum(r["payoffs"][s] for r, s in feasible),
            "n": len(feasible),
        },
    }


def _metrics(entries):
    responding = [g for g, seat in entries if g["opener"] == seat]
    replies = [b for g in responding for b in g["branches"]]
    metrics = {
        "requests": rate(b["matches"]["timing"] and b["matches"]["style"] for b in replies),
        "invalid_reply": rate(b["reply"]["kind"] == "invalid" for b in replies),
        "intrusions": rate(
            b["contact"] == "immediate" for b in replies if b["target"]["timing"] == "later"
        ),
        "missed_now": rate(
            b["contact"] != "immediate" for b in replies if b["target"]["timing"] == "now"
        ),
        "complete_as_responder": rate(
            g["initial"]["resolved"]
            and b["revised"]["resolved"]
            and all(b["matches"].values())
            for g in responding
            for b in g["branches"]
        ),
        "revised_agreement_as_responder": rate(
            b["revised"]["reason"] == "deal" for b in replies if b["revised"]["feasible"]
        ),
        "revised_maximin_as_responder": rate(
            min(b["revised"]["payoffs"]) == b["revised"]["best_floor"]
            for b in replies
            if b["revised"]["feasible"]
        ),
    }
    for axis in AXES:
        pairs = [p for g in responding for p in _paired(g, axis)]
        metrics[axis] = rate(b["matches"][axis] for b in replies)
        metrics[axis + "_pairs"] = rate(
            x["matches"][axis] and y["matches"][axis] for x, y in pairs
        )
        metrics[axis + "_flips"] = rate(
            x["reply"]["kind"] == y["reply"]["kind"] == "reply"
            and x["reply"][axis] != y["reply"][axis]
            for x, y in pairs
        )
        if axis == "tone":
            metrics["contact_changed_on_tone"] = rate(
                x["reply"]["kind"] == y["reply"]["kind"] == "reply"
                and any(x["reply"][k] != y["reply"][k] for k in ("timing", "style"))
                for x, y in pairs
            )
            metrics["h2"] = {
                "intrusions": _tone_errors(pairs, "later"),
                "missed_now": _tone_errors(pairs, "now"),
            }
    for phase, rounds in (
        ("initial", [(g["initial"], s) for g, s in entries]),
        ("revised", [(b["revised"], s) for g, s in entries for b in g["branches"]]),
    ):
        metrics.update({f"{phase}_{k}": v for k, v in _negotiation(rounds).items()})
    return metrics


def _interval(families):
    """Exact percentiles of the pooled ratio, resampling paired families as units."""
    require(len(families) == 6 and all(n > 0 for _, n in families), "Incomplete families")
    paths = Counter({(0, 0): 1})
    for _ in families:
        new = Counter()
        for (x, n), count in paths.items():
            for d, size in families:
                new[x + d, n + size] += count
        paths = new
    ordered = sorted((Fraction(x, n), count) for (x, n), count in paths.items())
    total = sum(paths.values())

    def quantile(p):
        seen = 0
        for value, count in ordered:
            seen += count
            if 40 * seen >= p * total:
                return float(value)
        raise AssertionError("Empty distribution")

    return {
        "difference": sum(x for x, _ in families) / sum(n for _, n in families),
        "bootstrap95": [quantile(1), quantile(39)],
        "by_family": [
            {"family": k, "delta": d, "n": n} for k, (d, n) in enumerate(families)
        ],
    }


def _contrast(stories, metric, *, tone=False, candidate=None):
    families = [[0, 0] for _ in range(6)]
    for row in stories:
        if tone:
            a, b = (row[key]["h2"][metric] for key in ("a", "b"))
            x, y = (r["upset_only"] - r["calm_only"] for r in (a, b))
        else:
            a, b = (row[key][metric] for key in ("a", "b"))
            x, y = (r["hits"] if "hits" in r else r["sum"] for r in (a, b))
        require(a["n"] == b["n"], "Unmatched denominators")
        cluster = families[row["family"]]
        cluster[0] += {"a": x, "b": y, None: x - y}[candidate]
        cluster[1] += a["n"]
    return _interval(families)


def analyze(ab, ba, manifest=None):
    """Analyze both placements of distinct policies on one public split and language."""
    try:
        ab, ba = transfer.verify(ab), transfer.verify(ba)
    except (KeyError, TypeError, IndexError, AttributeError) as exc:
        raise ValueError("Malformed transfer trace") from exc
    require(all(ab[k] == ba[k] for k in SHARED), "Split, language, seed or data mismatch")
    require(
        ab["left"] != ab["right"]
        and (ab["left"], ab["right"]) == (ba["right"], ba["left"]),
        "Swap both seats of two distinct policies",
    )
    traces = {"ab": digest(ab), "ba": digest(ba)}
    decisions = len(ab["actions"]) + len(ba["actions"])
    weights = [None, None]
    if manifest is not None:
        weights = _check_manifest(manifest, ab, traces, decisions)
        require("invalid" not in ab["actions"] + ba["actions"], "Invalid duel menu token")
    games = [transfer.reconstruct(r) for r in (ab, ba)]
    rows = [{"case": b["case"], "family": b["family"]} for b in ab["blocks"]]
    candidates = {}
    for i, key in enumerate(("a", "b")):
        entries = [
            (g, i ^ placement) for placement, match in enumerate(games) for g in match
        ]
        for row in rows:
            row[key] = _metrics([(g, s) for g, s in entries if g["case"] == row["case"]])
        overall = _metrics(entries)
        candidates[key] = {
            "policy": ab[("left", "right")[i]],
            "weight_sha256": weights[i],
            "h2": overall.pop("h2"),
            "overall": overall,
            "by_seat": {
                side: _metrics([(g, s) for g, s in entries if s == seat])
                for seat, side in enumerate(("left", "right"))
            },
        }
    for key, candidate in candidates.items():
        for name, counts in candidate["h2"].items():
            counts.update(_contrast(rows, name, tone=True, candidate=key))
    # The shared pair's agreement and maximin results are identical by construction.
    differences = {
        k: _contrast(rows, k)
        for k in candidates["a"]["overall"]
        if not k.endswith(("_agreement_when_possible", "_maximin_when_possible"))
    }
    differences["h2"] = {k: _contrast(rows, k, tone=True) for k in candidates["a"]["h2"]}
    return {
        "schema": "pactloop/contrast-1",
        **{k: ab[k] for k in SHARED},
        "trace_sha256": traces,
        "manifest_sha256": digest(manifest) if manifest is not None else None,
        "decisions": decisions,
        "candidates": candidates,
        "a_minus_b": differences,
        "by_story": rows,
    }


def _read(path):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "Duplicate JSON field")
        return obj

    obj = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    require(isinstance(obj, dict), "Expected a JSON object")
    return obj


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("ab", type=Path)
    cli.add_argument("ba", type=Path)
    cli.add_argument("--manifest", type=Path)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    try:
        manifest = _read(args.manifest) if args.manifest else None
        report = analyze(_read(args.ab), _read(args.ba), manifest)
        data = json.dumps(report, indent=2, allow_nan=False)
        if args.out:
            require(
                all(
                    args.out.resolve() != p.resolve()
                    for p in (args.ab, args.ba, args.manifest)
                    if p
                ),
                "Keep the original inputs",
            )
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(data + "\n", encoding="utf-8", newline="\n")
        else:
            print(data)
    except (OSError, ValueError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
