"""Audit finite deterministic protocols and disclosure on the four-option domain.

Rows are opener types and columns are responder types, both in profiles() order.
Each cell gives successive offers a-d followed by + (accept) or - (walk).
Both parties know the protocol and their own type. Types are independent uniform
draws. For each observer, posterior histograms count ordered pairs, not buckets.
"""

from collections import Counter
from math import fsum, log2

from . import certificate, engine, ordinal
from .data import IDS, digest, require

PROTOCOL = "pactloop/disclosure-1"
ACCEPT = "+"
WALK = certificate.EXIT


def _domain():
    require(tuple(certificate.OPTIONS) == IDS, "Option labels disagree")
    return certificate.Domain()


def _trace(pair, players):
    result = engine.negotiate(ordinal._case(*pair), "initial", 0, players, [])
    require(result["reason"] in ("deal", "walk"), f"Protocol ended in {result['reason']}")
    turns = result["turns"]
    require(
        1 <= len(turns) <= engine.MAX_TURNS
        and all(
            t["seat"] == i % 2 and t["phase"] == "initial" for i, t in enumerate(turns)
        ),
        "Expected alternating actions with seat zero opening",
    )
    terminal = turns[-1]["action"]["kind"]
    expected = "accept" if result["reason"] == "deal" else "walk"
    require(terminal == expected, "Bad terminal action")
    offers = "".join(t["action"]["option"] for t in turns[:-1])
    trace = offers + (ACCEPT if terminal == "accept" else WALK)
    require(_result(trace) == (result["choice"] or WALK), "Transcript and outcome disagree")
    return trace


def _result(trace):
    return trace[-2] if trace[-1] == ACCEPT else WALK


def _collect(players):
    players = tuple(players)
    require(len(players) == 2 and all(callable(p) for p in players), "Supply two policies")
    types = ordinal.profiles()
    # Do not cache calls. Repeated observations are independent consistency checks.
    return [[_trace((left, right), players) for right in types] for left in types]


def _validate(matrix, domain):
    """Construct the local decision functions and check each observed transition."""
    n = domain.n
    require(
        isinstance(matrix, list)
        and len(matrix) == n
        and all(isinstance(row, list) and len(row) == n for row in matrix),
        "Expected an ordered 149 by 149 transcript matrix",
    )
    decisions = {}
    rows = []
    for i, row in enumerate(matrix):
        choices = []
        for j, trace in enumerate(row):
            require(
                isinstance(trace, str)
                and 1 <= len(trace) <= engine.MAX_TURNS
                and trace[-1] in (ACCEPT, WALK)
                and all(k in IDS for k in trace[:-1]),
                f"Malformed transcript at ({i},{j})",
            )
            pair = domain.pairs[i * n + j]
            for step, action in enumerate(trace):
                seat = step % 2
                key = (seat, (i, j)[seat], trace[:step])
                require(
                    decisions.setdefault(key, action) == action,
                    f"Inconsistent action for seat {seat} at ({i},{j}), turn {step + 1}",
                )
                if action == WALK:
                    continue
                if action == ACCEPT:
                    require(step > 0, "No pending offer to accept")
                    option = trace[step - 1]
                else:
                    option = action
                require(
                    pair[seat][IDS.index(option)] > 0,
                    f"Unauthorized action at ({i},{j}), turn {step + 1}",
                )
            choices.append(_result(trace))
        rows.append("".join(choices))
    # Validate agreement whenever feasible, exit otherwise, and Pareto efficiency.
    upper = domain.upper(rows)
    return rows, decisions, upper


def _histogram(counts):
    return {str(key): counts[key] for key in sorted(counts)}


def _posterior(sizes, prior):
    """Every peer in the same bucket is equally likely for this observer."""
    n = sum(sizes.values())
    total = sum(m * freq for m, freq in sizes.items())
    remaining = fsum(freq * log2(m) for m, freq in sorted(sizes.items())) / n
    return {
        "candidate_histogram": _histogram(sizes),
        "candidate_sum": total,
        "mean_candidates": round(total / n, 12),
        "identified": {"hits": sizes[1], "n": n},
        "entropy_bits": round(remaining, 12),
        "disclosed_bits": round(prior - remaining, 12),
    }


def _information(rows, matrix):
    # Group separately for each known own type. Weight every actual pair equally.
    result_sizes, full_sizes = Counter(), Counter()
    narrowed = 0
    for outcomes, paths in zip(rows, matrix, strict=True):
        outcome_counts, path_counts = Counter(outcomes), Counter(paths)
        for choice, path in zip(outcomes, paths, strict=True):
            before, after = outcome_counts[choice], path_counts[path]
            require(after <= before, "A transcript must refine the outcome")
            result_sizes[before] += 1
            full_sizes[after] += 1
            narrowed += after < before
    prior = log2(len(rows))
    result = _posterior(result_sizes, prior)
    transcript = _posterior(full_sizes, prior)
    n = sum(result_sizes.values())
    return {
        "prior_bits": round(prior, 12),
        "result": result,
        "transcript": transcript,
        "extra_bits": round(result["entropy_bits"] - transcript["entropy_bits"], 12),
        "narrowed": {"hits": narrowed, "n": n},
        "newly_identified": {"hits": full_sizes[1] - result_sizes[1], "n": n},
    }


def table(players):
    """Return the full, validated public action table for independent replay."""
    matrix = _collect(players)
    _validate(matrix, _domain())
    return matrix


def audit_table(matrix):
    """Reconstruct a report from public actions without calling either policy."""
    domain = _domain()
    rows, decisions, upper = _validate(matrix, domain)
    turns = Counter(len(t) for row in matrix for t in row)
    n = domain.n**2
    total = sum(k * v for k, v in turns.items())
    return {
        "protocol": PROTOCOL,
        "types": domain.n,
        "ordered_pairs": n,
        "first": 0,
        "max_turns": engine.MAX_TURNS,
        "deals": n - sum(row.count(WALK) for row in rows),
        "choice_sha256": digest(rows),
        "table_sha256": digest(matrix),
        "decisions_sha256": digest(sorted(decisions.items())),
        "distinct_decisions": [sum(k[0] == seat for k in decisions) for seat in (0, 1)],
        "upper": upper,
        "turns": {
            "histogram": _histogram(turns),
            "sum": total,
            "n": n,
            "mean": round(total / n, 12),
            "max": max(turns),
        },
        "offer_turns": total - n,
        "opener": _information(rows, matrix),
        "responder": _information(
            list(zip(*rows, strict=True)), list(zip(*matrix, strict=True))
        ),
    }


def audit(players):
    """Run both seat-local policies at every ordered pair and check realizability."""
    return audit_table(_collect(players))


def _verify(record, rebuilt):
    require(
        isinstance(record, dict) and digest(record) == digest(rebuilt),
        "Disclosure report differs from replay",
    )
    return rebuilt


def verify(record, players):
    """Re-run trusted callbacks. No code is loaded from the submitted record."""
    return _verify(record, audit(players))


def verify_table(record, matrix):
    """Validate the protocol and all scores from its transcript matrix alone."""
    return _verify(record, audit_table(matrix))
