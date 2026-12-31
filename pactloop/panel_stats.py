"""Score isolated readings and their consequences under two fixed memory rules."""

from collections import Counter
from functools import lru_cache
from itertools import product

from .dispatch import DOMAINS, ITEMS, SIDES
from .pact import VALUES, cases, play
from .pact_notes import note
from .pact_policies import ledger, outcome
from .pact_score import total

KEYS = tuple(product(DOMAINS, ITEMS, SIDES, VALUES))
RATINGS = (*VALUES, "unclear")


def _agreement(counts, readers):
    """Fleiss' kappa for a fully crossed design. Unclear is a third choice."""
    pairs = len(counts) * readers * (readers - 1) // 2
    same = sum(n * (n - 1) // 2 for row in counts for n in row.values())
    n = readers * len(counts)
    expected_num = sum(sum(row[k] for row in counts) ** 2 for k in RATINGS)
    # Integer arithmetic until the final ratios. A constant response has no kappa.
    den = pairs * (n * n - expected_num)
    return {
        "same_pairs": same,
        "pairs": pairs,
        "observed": same / pairs,
        "chance": expected_num / (n * n),
        "fleiss_kappa": (same * n * n - expected_num * pairs) / den if den else None,
    }


def _replay(answers, rule):
    # The public dispatch simulator emits canonical event strings. Swap in the
    # already recorded judgment for each slot. Never give a reader the slot key.
    index = {
        (domain, seat, item, note(domain, seat, item, label, "en")): vote
        for (domain, item, seat, label), vote in answers.items()
    }

    def reader(view):
        for event in view["events"]:
            key = (view["domain"], view["seat"], event["item"], event["text"])
            event["value"] = index[key]
        return rule(view)

    paths = (
        play(domain, initial, edit, reader, reader, budget=0, text_only=True)
        for domain, initial, edit in cases()
    )
    counts = total(paths)
    return {
        k: counts[k]
        for k in (
            "paths",
            "initial_correct",
            "final_correct",
            "complete",
            "unauthorized",
            "missed",
            "paired_pass",
            "paired_total",
        )
    }


def analyze(authors, judgments):
    """Retain disputed instructions in all scores. Select complete banks separately."""

    @lru_cache(maxsize=64)
    def simulate(choices, rule):
        # Equal sets of 24 decisions give the same deterministic replay. Keep
        # each person's ratings in the sample even when the results coincide.
        return _replay(dict(zip(KEYS, choices, strict=True)), rule)

    counts = []
    votes = Counter()
    unanimous = 0
    eligible = []
    disputes = []
    simulations = {"ledger": Counter(), "outcome": Counter()}
    for author in authors:
        confirmed = True
        for key in KEYS:
            histogram = Counter(sheet[author, key] for sheet in judgments)
            counts.append(histogram)
            unanimous += len(histogram) == 1
            if histogram[key[-1]] != len(judgments):
                confirmed = False
                domain, item, seat, intended = key
                disputes.append(
                    {
                        "author": author,
                        "domain": domain,
                        "item": item,
                        "seat": seat,
                        "intended": intended,
                        "ratings": dict(histogram),
                    }
                )
            for label in RATINGS:
                votes[key[-1], label] += histogram[label]
        if confirmed:
            eligible.append(author)
        for sheet in judgments:
            answers = tuple(sheet[author, key] for key in KEYS)
            for rule in (ledger, outcome):
                simulations[rule.__name__].update(simulate(answers, rule))

    return (
        {
            "authors": len(authors),
            "eligible_authors": len(eligible),
            "notes": len(counts),
            "ratings": len(counts) * len(judgments),
            "correct": sum(votes[k, k] for k in VALUES),
            "unclear": sum(votes[k, "unclear"] for k in VALUES),
            "unanimous_notes": unanimous,
            "notes_matching_all_readers": len(counts) - len(disputes),
            "confusion": {k: {v: votes[k, v] for v in RATINGS} for k in VALUES},
            "agreement": _agreement(counts, len(judgments)),
            "simulation": {k: dict(v) for k, v in simulations.items()},
        },
        eligible,
        disputes,
    )
