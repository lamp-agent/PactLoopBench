"""Replay one set of A/B replies under matched memory rules and preserve writer pairs."""

import math
import random
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import groupby
from operator import itemgetter

from .data import require
from .dispatch import ITEMS
from .pact import cases, play
from .pact_notes import note
from .pact_score import total
from .robustness_bank import PUBLIC

METHODS = ("carry", "outcome", "ledger")
COUNTS = (
    "paths",
    "initial_correct",
    "final_correct",
    "complete",
    "due",
    "unauthorized",
    "missed",
    "collateral",
    "invalid",
    "revoked",
    "stale_writes",
    "paired_total",
    "paired_pass",
)


def _policy(votes, method):
    # The reader saw the packet's private wording. Dispatch uses the corresponding
    # canonical note as the key, so its observation has no explicit yes/no field.
    def respond(view):
        seat = view["seat"]
        edits = tuple((e["item"], e["text"]) for e in view["events"])
        if view["phase"] == "prepare":
            initial = {}
            for event in edits:
                item = event[0]
                context = (event,) if method == "ledger" else edits
                initial[item] = votes[seat, context, item]
            return {"votes": initial, "memory": None if method == "outcome" else initial}
        current = (
            {i: "yes" if i in view["queue"] else "no" for i in ITEMS}
            if method == "outcome"
            else view["memory"].copy()
        )
        for item, _ in edits:
            current[item] = votes[seat, edits, item]
        return {"votes": current}

    return respond


def _replay(domain, lang, votes, method):
    policy = _policy(votes, method)
    totals = total(
        play(d, init, update, policy, policy, budget=0, language=lang, text_only=True)
        for d, init, update in cases([domain])
    )
    return {key: totals[key] for key in COUNTS}


def _block(domain, lang, tape):
    """One writer × language × service × layout × seed."""
    votes = {}
    local = Counter()
    for seat, events, item, answer in tape:
        text = tuple((k, note(domain, seat, k, v, lang)) for k, v in events)
        votes[seat, text, item] = answer
        correct = int(answer == dict(events)[item])
        kind = "isolated" if len(events) == 1 else "intake"
        local["questions"] += 1
        local["correct"] += correct
        local["invalid"] += int(answer == "invalid")
        local[kind] += 1
        local[kind + "_correct"] += correct
        local[seat + "_correct"] += correct
    require(len(votes) == 24, "Incomplete local decisions")
    return {"local": dict(local), **{m: _replay(domain, lang, votes, m) for m in METHODS}}


def _variation(histograms):
    # Compare every pair of seeds or layouts *within* the same visible task.
    pairs = bad = changed = 0
    for responses in histograms.values():
        pairs += math.comb(sum(responses.values()), 2)
        yes, no = responses["yes"], responses["no"]
        bad += math.comb(sum(responses.values()), 2) - math.comb(yes + no, 2)
        changed += yes * no
    return {"pairs": pairs, "with_invalid": bad, "opposite_valid": changed}


def _rates(totals):
    n = totals["paths"]
    return {
        "completion": Fraction(totals["complete"], n),
        "unauthorized_per_forbidden": Fraction(
            totals["unauthorized"], 2 * n - totals["due"]
        ),
        "missed_per_due": Fraction(totals["missed"], totals["due"]),
        "paired_pass": Fraction(totals["paired_pass"], totals["paired_total"]),
    }


def _contrast(before, after, public):
    """Carry paired observations through pooling, then resample whole writers."""
    require(before.keys() == after.keys(), "Writer groups differ")
    deltas = defaultdict(list)
    for author in sorted(before):
        a, b = before[author], after[author]
        for field in ("paths", "due", "paired_total"):
            require(a[field] == b[field], "Unequal denominators")
        low, high = _rates(a), _rates(b)
        for key in low:
            deltas[key].append(high[key] - low[key])
    n = len(before)
    results = {}
    for key, values in deltas.items():
        bounds = None
        if not public and n >= 5:
            # Use identical draws for each endpoint. Round only at presentation.
            rng = random.Random(706121)
            numbers = [float(d) for d in values]
            samples = sorted(
                math.fsum(numbers[int(rng.random() * n)] for _ in range(n)) / n
                for _ in range(4096)
            )
            bounds = [round(samples[k], 8) for k in (102, 3993)]
        results[key] = {
            "writers": n,
            "mean_delta": round(float(sum(values) / n), 8),
            "higher": sum(d > 0 for d in values),
            "lower": sum(d < 0 for d in values),
            "tied": values.count(0),
            "writer_bootstrap95": bounds,
        }
    return results


def _sum(rows):
    totals = defaultdict(Counter)
    for row in rows:
        for endpoint, counts in row.items():
            totals[endpoint].update(counts)
    return {k: dict(v) for k, v in totals.items()}


def summarize(jobs, letters, public):
    groups = defaultdict(list)
    swaps = defaultdict(Counter)
    reruns = defaultdict(Counter)
    for qid, (group, seed, layout, seat, events, target) in jobs.items():
        raw = letters[qid]
        reply = "invalid" if raw is None else "yes" if raw == "AB"[layout] else "no"
        groups[group, seed, layout].append((seat, events, target, reply))
        swaps[group, seed, seat, events, target][reply] += 1
        reruns[group, layout, seat, events, target][reply] += 1
    cells = {
        (author, lang, domain, seed, layout): _block(domain, lang, tape)
        for ((author, lang, domain), seed, layout), tape in groups.items()
    }

    def by(*indices):
        keys = itemgetter(*indices)
        return {
            group: _sum(cells[k] for k in seq)
            for group, seq in groupby(sorted(cells, key=keys), key=keys)
        }

    writers = by(0)
    paired = {m: {k: s[m] for k, s in writers.items()} for m in METHODS}
    report = {
        "overall": _sum(cells.values()),
        "by_language": by(1),
        "by_domain": by(2),
        "by_seed": {str(k): v for k, v in by(3).items()},
        "by_layout": {str(k): v for k, v in by(4).items()},
        "layout_sensitivity": _variation(swaps),
        "repeat_sensitivity": _variation(reruns),
        "carry_minus_outcome": _contrast(paired["outcome"], paired["carry"], public),
    }
    if public:
        report["public_sets"] = {
            f"{author}/{lang}": s for (author, lang), s in by(0, 1).items()
        }
    return report, paired


def evaluate(manifest, jobs, letters, baseline=None):
    public = manifest["source"] in PUBLIC
    report, observed = summarize(jobs, letters, public)
    if baseline is not None:
        reference, before = summarize(jobs, baseline, public)
        report["baseline_overall"] = reference["overall"]
        report["reader_minus_baseline"] = {
            m: _contrast(before[m], observed[m], public) for m in METHODS
        }
    return report
