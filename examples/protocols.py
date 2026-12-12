"""Replay the three matched protocols and their mixed pairings with recall.

The optimality claim is about the number of ordered profiles admitting a
profitable single omission under matched play. It gives no guarantee against an
arbitrary peer. Turn counts include acceptance or withdrawal.
"""

import argparse
import json
from collections import Counter
from itertools import chain, product
from pathlib import Path

from pactloop import certificate, disclosure, engine, ordinal
from pactloop.data import digest, require
from pactloop.resolve import resolve

from . import seven

PROTOCOL = "pactloop/protocols-1"
SEATS = ("opener", "responder")


def _play(players, domain, conflicts, baseline=False):
    matrix = disclosure.table(players)
    report = disclosure.audit_table(matrix)
    # Decode actual terminal choices independently of the requested selector.
    rows = [
        "".join(t[-2] if t[-1] == disclosure.ACCEPT else certificate.EXIT for t in row)
        for row in matrix
    ]
    require(digest(rows) == report["choice_sha256"], "Choice table mismatch")
    if not baseline:
        proof = domain.verify(rows, conflicts)
        require(
            all(proof[k] == v for k, v in report["upper"].items()),
            "Certificate differs from the measured protocol",
        )
        report["certificate"] = proof
    return matrix, rows, report


def _exposed(domain, choices):
    # Track changes of membership. A smaller count can conceal new exposures.
    return {
        i
        for i, edges in enumerate(domain.edges)
        if any(
            domain.pairs[i][seat][choices[child]] > domain.pairs[i][seat][choices[i]]
            for child, seat in edges.items()
        )
    }


def _privacy(before, after, seat):
    # Recondition on the observer's type separately in the two protocols.
    if seat:
        before = list(zip(*before, strict=True))
        after = list(zip(*after, strict=True))
    narrower = wider = identified = lost = 0
    for a, b in zip(before, after, strict=True):
        old, new = Counter(a), Counter(b)
        for x, y in zip(a, b, strict=True):
            m, n = old[x], new[y]
            narrower += n < m
            wider += n > m
            identified += m > 1 and n == 1
            lost += m == 1 and n > 1
    return {
        "fewer_candidates": narrower,
        "more_candidates": wider,
        "newly_identified": identified,
        "no_longer_identified": lost,
    }


def _compare(domain, base, candidate):
    a, old_rows, old = base
    b, new_rows, new = candidate
    x = [certificate.ALPHABET.index(k) for k in "".join(old_rows)]
    y = [certificate.ALPHABET.index(k) for k in "".join(new_rows)]
    prior = _exposed(domain, x)
    current = _exposed(domain, y)
    require(
        len(prior) == old["upper"]["upper_bound"]
        and len(current) == new["upper"]["upper_bound"],
        "Inconsistent omission counts",
    )
    n = len(x)
    report = {
        "ordered_pairs": n,
        "changed_choices": sum(i != j for i, j in zip(x, y, strict=True)),
        "changed_transcripts": sum(
            u != v
            for u, v in zip(chain.from_iterable(a), chain.from_iterable(b), strict=True)
        ),
        "turns_delta": new["turns"]["sum"] - old["turns"]["sum"],
        "exposure_removed": len(prior - current),
        "exposure_added": len(current - prior),
        "exposure_retained": len(prior & current),
    }
    for seat, name in enumerate(SEATS):
        # Compare ranks only within the same owner's unchanged type.
        better = worse = 0
        for pair, i, j in zip(domain.pairs, x, y, strict=True):
            ranks = pair[seat]
            better += ranks[j] > ranks[i]
            worse += ranks[j] < ranks[i]
        report[name] = {
            "better": better,
            "worse": worse,
            "same": n - better - worse,
            "extra_bits_delta": round(
                new[name]["extra_bits"] - old[name]["extra_bits"], 12
            ),
            "transcript_bits_delta": round(
                new[name]["transcript"]["disclosed_bits"]
                - old[name]["transcript"]["disclosed_bits"],
                12,
            ),
            **_privacy(a, b, seat),
        }
    return report


def _mixed(players, domain):
    """Count failures directly. Mixed peers need not implement an efficient selector."""
    types = ordinal.profiles()
    counts = Counter()
    for i, pair in enumerate(product(types, repeat=2)):
        game = engine.negotiate(ordinal._case(*pair), "initial", 0, players, [])
        reason = game["reason"]
        if reason == "walk":
            reason = "avoidable_walk" if game["feasible"] else "necessary_walk"
        if (
            reason == "deal"
            and certificate.OPTIONS.index(game["choice"]) not in domain.front[i]
        ):
            counts["dominated_deals"] += 1
        counts[reason] += 1
    return {
        "ordered_pairs": len(domain.pairs),
        **{
            k: counts[k]
            for k in (
                "deal",
                "dominated_deals",
                "necessary_walk",
                "avoidable_walk",
                "invalid",
                "timeout",
                "unauthorized",
            )
        },
    }


def run(folder):
    """Compute the certificate, realized outcomes and matched comparisons from scratch."""
    folder = Path(folder)
    target = json.loads((folder / "choices.json").read_text(encoding="utf-8"))
    conflicts = json.loads((folder / "conflicts.json").read_text(encoding="utf-8"))
    domain = certificate.Domain()
    reference = domain.verify(target, conflicts)
    require(reference["seat_symmetric"], "Expected a seat-symmetric target")
    baseline = (ordinal.recall, ordinal.recall)
    players = {
        "recall": baseline,
        "resolve": (resolve, resolve),
        "seven": seven.build(target.copy()),
    }
    measured = {
        name: _play(pair, domain, conflicts, baseline=(name == "recall"))
        for name, pair in players.items()
    }
    require(measured["seven"][1] == target, "Seven did not reproduce every target choice")
    require(measured["seven"][2]["turns"]["max"] <= 7, "Seven exceeded seven turns")
    reports = {name: values[2] for name, values in measured.items()}
    for report in reports.values():
        report["gap"] = report["upper"]["upper_bound"] - reference["lower_bound"]
    comparisons = {}
    mixed = {}
    for name in ("resolve", "seven"):
        comparisons[name] = _compare(domain, measured["recall"], measured[name])
        left, right = players[name]
        mixed[name + "_vs_recall"] = _mixed((left, ordinal.recall), domain)
        mixed["recall_vs_" + name] = _mixed((ordinal.recall, right), domain)
    return {
        "protocol": PROTOCOL,
        "reference": reference,
        "protocols": reports,
        "vs_recall": comparisons,
        "mixed_with_recall": mixed,
    }


def verify(record, folder):
    require(
        isinstance(record, dict) and record.get("protocol") == PROTOCOL, "Bad comparison"
    )
    rebuilt = run(folder)
    require(digest(record) == digest(rebuilt), "Protocol comparison differs from replay")
    return rebuilt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("path", type=Path)
    parser.add_argument("--verify", action="store_true", help="Require an existing report")
    args = parser.parse_args(argv)
    try:
        if args.verify or args.path.exists():
            record = verify(json.loads(args.path.read_text(encoding="utf-8")), args.folder)
            print("Verified", digest(record))
        else:
            record = run(args.folder)
            args.path.parent.mkdir(parents=True, exist_ok=True)
            with args.path.open("x", encoding="utf-8", newline="\n") as stream:
                json.dump(record, stream, indent=2, allow_nan=False)
                stream.write("\n")
            print("Created", digest(record))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
