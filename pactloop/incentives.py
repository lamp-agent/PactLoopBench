"""Exact unilateral single-option omissions in four-option recall self-play."""

import argparse
import json
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from . import ordinal
from .data import IDS, digest, require
from .engine import MAX_TURNS, negotiate

PROTOCOL = "pactloop/incentives-1"
EVENTS = (
    "strict_gain",
    "strict_loss",
    "partner_harmed",
    "lost_deal",
    "gain_and_partner_harmed",
    "gain_hiding_truthful_choice",
)


def hide(profile, option):
    """Remove exactly one permitted option and preserve all remaining comparisons."""
    require(option in IDS, "Unknown option")
    ordinal.dense(profile)
    i = IDS.index(option)
    require(profile[i] > 0, "Cannot hide an already forbidden option")
    masked = list(profile)
    masked[i] = 0
    return ordinal.dense(masked)


def _play(pair):
    result = negotiate(
        ordinal._case(*pair), "initial", 0, (ordinal.recall, ordinal.recall), []
    )
    legal = {k for k, a, b in zip(IDS, *pair, strict=True) if a and b}
    if legal:
        require(
            result["reason"] == "deal" and result["choice"] in legal,
            "Expected a legal recall agreement",
        )
    else:
        require(
            result["reason"] == "walk" and result["choice"] is None,
            "Expected a clean recall exit",
        )
    return result


def _ranks(truth, choice):
    if choice is None:
        return (0, 0)
    i = IDS.index(choice)
    return (truth[0][i], truth[1][i])


def _replace(pair, seat, profile):
    return (profile, pair[1]) if seat == 0 else (pair[0], profile)


def witness(pair, seat, hidden):
    """Replay one counterfactual. Report ranks on the original two menus throughout."""
    require(type(seat) is int and seat in (0, 1), "Expected seat 0 or 1")
    require(
        len(pair) == 2 and all(tuple(v) == ordinal.dense(v) for v in pair),
        "Expected two dense true profiles",
    )
    report = hide(pair[seat], hidden)

    def trace(reports):
        game = _play(reports)
        actions = [t["action"] for t in game["turns"]]
        return {
            "actions": [
                "offer:" + a["option"] if a["kind"] == "offer" else a["kind"]
                for a in actions
            ],
            "choice": game["choice"],
            "true_ranks": list(_ranks(pair, game["choice"])),
        }

    return {
        "truth": [list(p) for p in pair],
        "seat": seat,
        "hidden": hidden,
        "reported_profile": list(report),
        "truthful": trace(pair),
        "with_omission": trace(_replace(pair, seat, report)),
    }


def _ratio(hits, n):
    require(0 <= hits <= n, "Invalid count")
    return {"hits": hits, "n": n}


def _rates(counts, n):
    return {k: _ratio(counts[k], n) for k in EVENTS}


def _effects(before, after, seat, choice, hidden):
    events = set()
    if after[seat] > before[seat]:
        events.add("strict_gain")
        if hidden == choice:
            events.add("gain_hiding_truthful_choice")
    if after[seat] < before[seat]:
        events.add("strict_loss")
    if after[1 - seat] < before[1 - seat]:
        events.add("partner_harmed")
        if "strict_gain" in events:
            events.add("gain_and_partner_harmed")
    if choice is not None and after == (0, 0):
        events.add("lost_deal")
    return events


def _role(table, masks, seat):
    eligible, profitable = set(), set()
    pairs, actions = Counter(), Counter()
    fixed = defaultdict(set)
    trials = agreements = multiple = headroom = untied = gains_untied = 0
    missed_by_rescaling = 0
    example = None
    for pair, choice in table.items():
        own = pair[seat]
        if not masks[own]:
            continue
        eligible.add(pair)
        before = _ranks(pair, choice)
        agreements += choice is not None
        available = [a for a, b in zip(own, pair[1 - seat], strict=True) if a and b]
        multiple += len(available) > 1
        better = max(available, default=0) > before[seat]
        headroom += better
        strict = all(len(set(v) - {0}) == sum(bool(x) for x in v) for v in pair)
        untied += strict

        # Each event counts at most once per pair, even with several witnesses.
        possible = set()
        for hidden, report in masks[own]:
            trials += 1
            new_choice = table[_replace(pair, seat, report)]
            after = _ranks(pair, new_choice)
            events = _effects(before, after, seat, choice, hidden)
            if "strict_gain" in events:
                require(better, "Gain without a better permitted alternative")
                # Diagnostic only. Comparing ranks across two scales can erase a gain.
                missed_by_rescaling += report[IDS.index(new_choice)] <= before[seat]
                if example is None:
                    example = (pair, hidden)
            actions.update(events)
            possible.update(events)
            fixed[own, hidden].update(events)
        pairs.update(possible)
        if "strict_gain" in possible:
            profitable.add(pair)
            gains_untied += strict

    examples = {}
    if example:
        pair, hidden = example
        # Keep the same owner, option and opening role, change only the other owner.
        singleton = tuple(int(k == hidden) for k in IDS)
        adverse = _replace(pair, 1 - seat, singleton)
        examples = {
            "gain": witness(pair, seat, hidden),
            "same_omission_loses_deal": witness(adverse, seat, hidden),
        }
    stats = {
        "eligible_pairs": _rates(pairs, len(eligible)),
        "single_omissions": _rates(actions, trials),
        "no_profitable_omission": _ratio(len(eligible) - len(profitable), len(eligible)),
        "gain_given_truthful_deal": _ratio(len(profitable), agreements),
        "lost_deal_given_truthful_deal": _ratio(pairs["lost_deal"], agreements),
        "gain_given_multiple_joint_options": _ratio(len(profitable), multiple),
        "gain_given_better_joint_option": _ratio(len(profitable), headroom),
        "gain_without_ties": _ratio(gains_untied, untied),
        "gains_missed_if_using_reported_ranks": _ratio(
            missed_by_rescaling, actions["strict_gain"]
        ),
        "fixed_omissions": {
            "ever_gain": _ratio(
                sum("strict_gain" in events for events in fixed.values()), len(fixed)
            ),
            "ever_lose_deal": _ratio(
                sum("lost_deal" in events for events in fixed.values()), len(fixed)
            ),
            "sometimes_better_never_worse": _ratio(
                sum(
                    "strict_gain" in events and "strict_loss" not in events
                    for events in fixed.values()
                ),
                len(fixed),
            ),
        },
        "examples": examples,
    }
    return stats, eligible, profitable


def run():
    """Simulate each dense report pair once. Every omission maps back into this table."""
    types = ordinal.profiles()
    require(len(types) == len(set(types)) == 149, "Unexpected ordinal domain")
    masks = {
        v: [(k, hide(v, k)) for k, x in zip(IDS, v, strict=True) if x]
        if sum(bool(x) for x in v) > 1
        else []
        for v in types
    }
    table = {p: _play(p)["choice"] for p in product(types, repeat=2)}
    left, eligible_left, gain_left = _role(table, masks, 0)
    right, eligible_right, gain_right = _role(table, masks, 1)
    eligible = eligible_left | eligible_right
    gains = gain_left | gain_right
    return {
        "protocol": PROTOCOL,
        "strategy": "recall",
        "options": list(IDS),
        "max_turns": MAX_TURNS,
        "types": len(types),
        "directed_pairs": len(table),
        "truthful_deals": sum(c is not None for c in table.values()),
        "choices_sha256": digest([[*p, c] for p, c in table.items()]),
        "denominators": {
            "eligible_pairs": (
                "The seat has at least two permitted options. Count each event once "
                "if any omission witnesses it. Events may overlap."
            ),
            "single_omissions": (
                "One trial per eligible pair and single permitted option removed. "
                "Score both owners on their true ranks, with no deal below every "
                "permitted option."
            ),
            "fixed_omissions": (
                "Fix the acting profile and the omitted option before considering "
                "all 149 opposing profiles."
            ),
            "gain_without_ties": (
                "Eligible pairs where neither owner's positive ranks are tied."
            ),
            "joint": (
                "Directed pairs with at least one eligible seat. Evaluate each "
                "deviation against a truthful partner."
            ),
        },
        "opener": left,
        "responder": right,
        "joint": {
            "either_can_gain": _ratio(len(gains), len(eligible)),
            "both_can_gain_separately": _ratio(len(gain_left & gain_right), len(eligible)),
            "neither_can_gain": _ratio(len(eligible) - len(gains), len(eligible)),
        },
    }


def verify(record):
    """Recompute the entire deterministic report, including the witness transcripts."""
    require(isinstance(record, dict) and record.get("protocol") == PROTOCOL, "Bad report")
    rebuilt = run()
    require(digest(record) == digest(rebuilt), "Report differs from exhaustive replay")
    return rebuilt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--out", type=Path)
    options.add_argument("--verify", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.verify:
            record = verify(json.loads(args.verify.read_text(encoding="utf-8")))
            print("Verified", digest(record))
        else:
            report = json.dumps(run(), indent=2, allow_nan=False)
            if args.out:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                args.out.write_text(report + "\n", encoding="utf-8", newline="\n")
            else:
                print(report)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
