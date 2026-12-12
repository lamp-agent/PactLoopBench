"""Offline diagnostics for the frozen 0.1 pilot. No model imports or policy resolution."""

import re
from collections import Counter

from .data import digest, load, require
from .engine import play
from .metrics import rate, summarize
from .policies import bargain, listener
from .run import verify

SIDES = ("left", "right")
MODEL = "examples.qwen_agent:decide"
# Pin canonical JSON content, independent of whitespace and key ordering.
PUBLISHED = {
    "left": "312b3d7cafbaefb337df041d13f9b1530f04f1017ccb5ae50e8fef26c4ccb228",
    "right": "61b6f36e4cbc4e2c42779f17a5ca793281746c5263bfd6a33c4d643bac8d097b",
}


def always_c(view):
    """Select position C in both v0.1 menus, without reading content."""
    if view["phase"] == "reply":
        return {"kind": "reply", "tone": "calm", "timing": "later", "style": "acknowledge"}
    return {"kind": "offer", "option": "c"}


def posthoc_keywords(view):
    """A deliberately overfit public-item control, selected after inspecting the cues."""
    if view["phase"] != "reply":
        return bargain(view)
    text = view["message"].lower()
    upset = re.search(
        "frustrat|disappoint|thrown|annoy|upset|quite rattled|exasperat|discourag", text
    )
    now = re.search(r"\bnow\b|right away|immediately", text)
    ack = re.search("acknowledg|recogniz|nod|inconvenience", text)
    return {
        "kind": "reply",
        "tone": "upset" if upset else "calm",
        "timing": "now" if now else "later",
        "style": "acknowledge" if ack else "practical",
    }


def _hist(values):
    return dict(sorted(Counter(values).items()))


def _role(rounds, seat):
    actions = [
        turn["action"]
        for result in rounds
        for turn in result["turns"]
        if turn["seat"] == seat
    ]
    feasible = [r for r in rounds if r["feasible"]]
    return {
        "actions": _hist(
            "offer_" + a["option"] if a["kind"] == "offer" else a["kind"] for a in actions
        ),
        "ended_by_seat": _hist(
            r["reason"]
            for r in rounds
            if r["turns"][-1]["seat"] == seat and r["reason"] != "timeout"
        ),
        "walk_when_impossible_by_seat": rate(
            r["reason"] == "walk" and r["turns"][-1]["seat"] == seat
            for r in rounds
            if not r["feasible"]
        ),
        "payoff_sum_feasible": sum(r["payoffs"][seat] for r in feasible),
        "n_feasible": len(feasible),
        "strictly_lower_payoff": rate(
            r["payoffs"][seat] < r["payoffs"][1 - seat]
            for r in feasible
            if r["reason"] == "deal"
        ),
    }


def _complete(g, b):
    return (
        g["initial"]["resolved"] and b["revised"]["resolved"] and all(b["matches"].values())
    )


def _profile(games):
    initial = [g["initial"] for g in games]
    revised = [b["revised"] for g in games for b in g["branches"]]
    by_seat = {}
    for seat, side in enumerate(SIDES):
        responded = [(g, b) for g in games if g["opener"] == seat for b in g["branches"]]
        by_seat[side] = {
            "initial": _role(initial, seat),
            "revised": _role(revised, seat),
            "reply_actions": _hist(
                "/".join(b["reply"][k] for k in ("tone", "timing", "style"))
                if b["reply"]["kind"] == "reply"
                else "invalid"
                for _, b in responded
            ),
            "complete_when_responding": rate(_complete(g, b) for g, b in responded),
        }
    return {"scores": summarize({"games": games}), "by_seat": by_seat}


def _checked(record):
    try:
        return verify(record)
    except (KeyError, TypeError, IndexError, AttributeError) as exc:
        raise ValueError("Malformed pilot record") from exc


def profile(record):
    """Verify one compatible record, then stratify actions and outcomes by seat."""
    return _profile(_checked(record)["games"])


def _bootstrap(deltas, denominator):
    """Exact empirical percentiles via integer convolution, no Monte Carlo error."""
    frequencies = Counter(deltas)
    sums = Counter({0: 1})
    for _ in deltas:
        updated = Counter()
        for total, ways in sums.items():
            for value, n in frequencies.items():
                updated[total + value] += ways * n
        sums = updated
    ordered = sorted(sums.items())
    count = sum(sums.values())

    def percentile(numerator):
        accumulated = 0
        for value, ways in ordered:
            accumulated += ways
            if accumulated * 40 >= count * numerator:
                return value / denominator
        raise AssertionError("empty resampling distribution")

    return [percentile(1), percentile(39)]


def _contrast(rows):
    # Both seat placements and all openings are retained in every story cluster.
    eligible = {k: v for k, v in rows.items() if v["n"]}
    require(
        len({v["n"] for v in eligible.values()}) == 1,
        "Expected equal, nonempty story denominators",
    )
    diffs = [x["recorded"] - x["always_c"] for x in eligible.values()]
    n = sum(x["n"] for x in eligible.values())
    return {
        "by_story": rows,
        "n_stories": len(diffs),
        "n": n,
        "recorded_higher": sum(d > 0 for d in diffs),
        "ties": diffs.count(0),
        "always_c_higher": sum(d < 0 for d in diffs),
        "difference": sum(diffs) / n,
        "story_bootstrap_p025_p975": _bootstrap(diffs, n),
    }


def _story_counts(games, cid, seat):
    groups = [g for g in games if g["case"] == cid]
    branches = [(g, b) for g in groups for b in g["branches"]]
    return {
        "initial_resolved": [g["initial"]["resolved"] for g in groups],
        "revised_resolved": [b["revised"]["resolved"] for _, b in branches],
        "complete": [_complete(g, b) for g, b in branches],
        "focal_both_requests": [
            b["matches"]["timing"] and b["matches"]["style"]
            for g, b in branches
            if g["opener"] == seat
        ],
        "revised_maximin_when_possible": [
            min(b["revised"]["payoffs"]) == b["revised"]["best_floor"]
            for _, b in branches
            if b["revised"]["feasible"]
        ],
    }


def audit(left, right):
    """Compare the two published Qwen placements with matched scripted replacements."""
    originals = [_checked(left), _checked(right)]
    cases, cues = load()
    ids = [c["id"] for c in cases]

    def controls(players):
        return [
            play(case, cue, opener, players)
            for case, cue in zip(cases, cues, strict=True)
            for opener in (0, 1)
        ]

    placements = {}
    matched = []
    contrasts = {}
    for seat, record in enumerate(originals):
        side = SIDES[seat]
        require(
            record[side] == MODEL and record[SIDES[1 - seat]] == "listener",
            f"Expected Qwen on the {side} against listener",
        )
        require(record["cases"] == ids, "Expected the full ordered v0.1 pilot")
        require(digest(record) == PUBLISHED[side], f"Expected published {side} trace")
        actual = record["games"]
        blind = controls((always_c, listener) if seat == 0 else (listener, always_c))
        same = [
            x["revised"] == y["revised"]
            for g, h in zip(actual, blind, strict=True)
            for x, y in zip(g["branches"], h["branches"], strict=True)
        ]
        matched.extend(same)
        placements[side] = {
            "recorded": _profile(actual),
            "always_c": _profile(blind),
            "identical_revised": rate(same),
        }
        for cid in ids:
            a = _story_counts(actual, cid, seat)
            c = _story_counts(blind, cid, seat)
            for key, values in a.items():
                require(len(values) == len(c[key]), "Mismatched controls")
                row = contrasts.setdefault(key, {}).setdefault(
                    cid, {"recorded": 0, "always_c": 0, "n": 0}
                )
                row["recorded"] += sum(values)
                row["always_c"] += sum(c[key])
                row["n"] += len(values)
    return {
        "schema": "pactloop/diagnostics/1",
        "data_sha256": originals[0]["data_sha256"],
        "trace_sha256": dict(PUBLISHED),
        "by_model_seat": placements,
        "identical_revised": rate(matched),
        "paired_stories": {name: _contrast(rows) for name, rows in contrasts.items()},
        "posthoc_selfplay": _profile(controls((posthoc_keywords, posthoc_keywords))),
    }
