"""Compare matched histories without collapsing gains and losses into one total."""

from . import council_score, pact_cli, rapport
from .data import require
from .pact_score import total


def _indices(suite, record):
    rows = record["paths"]
    if suite in ("dispatch", "live"):
        repeats = 1 if suite == "dispatch" else record["settings"]["repeats"]
        width = len(rows) // repeats
        # Each live replicate has its own order. Never pair across session grids.
        yield (
            "veto_holder",
            (
                (start + i, start + j)
                for start in range(0, len(rows), width)
                for i, j in pact_cli.veto_pairs(rows[start : start + width])
            ),
        )
    elif suite == "timeline":
        yield "permission", ((i, i + 1) for i in range(0, len(rows), 2))
    elif suite == "council":
        yield "withdrawal", council_score.pair_indices(rows)
    elif suite == "rapport":
        yield from rapport.pair_indices(rows)


def _pass(suite, rows, i, j):
    if suite in ("dispatch", "live"):
        # The two-veto test scores only the disputed item.
        return total((rows[i], rows[j]))["paired_pass"]
    return rows[i]["metrics"]["complete"] * rows[j]["metrics"]["complete"]


def _expected(suite, record, name):
    if suite == "rapport":
        s = record["summary"]["pairs"][name]
        return s["total"], s["both_complete"]
    s = record["summary"]["all"]
    return s["paired_total"], s["paired_pass"]


def compare(suite, before, after):
    """Called only for two verified records with matching schedules and settings."""
    result = {}
    for name, pairs in _indices(suite, before):
        wins, losses = [], []
        count = old = new = 0
        for i, j in pairs:
            a = _pass(suite, before["paths"], i, j)
            b = _pass(suite, after["paths"], i, j)
            count += 1
            old += a
            new += b
            if a > b:
                losses.append([i, j])
            elif b > a:
                wins.append([i, j])
        require(
            (count, old) == _expected(suite, before, name)
            and (count, new) == _expected(suite, after, name),
            "Pair comparison differs from replay",
        )
        result[name] = {
            "total": count,
            "before_pass": old,
            "after_pass": new,
            "improved": len(wins),
            "regressed": len(losses),
            "improved_indices": wins,
            "regressed_indices": losses,
        }
    return result
