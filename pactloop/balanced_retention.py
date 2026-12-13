"""Keep equal numbers of valid grants per user and per user-operation pair."""

import argparse
import json
from pathlib import Path

from . import retention
from .contrast import _read
from .data import digest, require

# An explicit finite witness. The exceptions below only break ties between
# contained answer masks of maximal weight, never increase any history's loss.
DICTIONARY = (0, 2, 4, 22, 39, 40, 49, 65, 76, 90, 133, 138, 144, 188, 209, 224)
TIES = {
    6: 4,
    7: 4,
    14: 4,
    127: 90,
    159: 138,
    205: 133,
    206: 138,
    207: 138,
    223: 209,
    229: 224,
    235: 224,
    237: 224,
    246: 224,
    247: 209,
    251: 209,
}


def swap(x):
    """Exchange the two prior check types within each of the four keys."""
    return ((x & 0x55) << 1) | ((x & 0xAA) >> 1)


def table(*, reverse=False):
    """One complete four-bit policy. The joint choice of policy precedes the audit."""
    base = retention.compress(DICTIONARY, safe=True)
    messages = base["messages"]
    for word, preferred in TIES.items():
        original = DICTIONARY[messages[word]]
        require(
            preferred in DICTIONARY
            and (word & preferred) == preferred
            and preferred.bit_count() == original.bit_count(),
            "Unsafe tie",
        )
        messages[word] = DICTIONARY.index(preferred)
    if reverse:
        return {
            "bits": 4,
            "messages": [messages[swap(x)] for x in retention.WORDS],
            "answers": [swap(m) for m in DICTIONARY],
        }
    return base


def summarize(policy):
    result = retention.evaluate(policy)
    require(result["unsafe"] == 0, "Expected no false grant")
    slots = [128 - n for n in result["errors_per_slot"]]
    keys = [slots[i] + slots[i + 1] for i in range(0, 8, 2)]
    return {
        "grants_by_check": slots,
        "grants_by_key": keys,
        "grants_by_person": [sum(keys[:2]), sum(keys[2:])],
        "grants_by_prior_requirement": [sum(slots[::2]), sum(slots[1::2])],
        "report": result,
    }


def run():
    original = summarize(retention.compress(retention.CONSERVATIVE, safe=True))
    direct, reverse = (summarize(table(reverse=x)) for x in (False, True))
    for record in (direct, reverse):
        require(
            record["grants_by_key"] == [149] * 4
            and record["grants_by_prior_requirement"] == [298, 298],
            "Unbalanced code",
        )
    total = [
        x + y
        for x, y in zip(direct["grants_by_check"], reverse["grants_by_check"], strict=True)
    ]
    require(total == [149] * 8, "Unbalanced public mixture")
    return {
        "protocol": "pactloop/balanced-retention-1",
        "original": original,
        "direct": direct,
        "reverse": reverse,
        "two_schedule_totals": total,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument(
        "--record", action="store_true", help="Verify or save both summaries"
    )
    parser.add_argument("--reverse", action="store_true", help="Write the second policy")
    args = parser.parse_args()
    require(not (args.record and args.reverse), "Use one mode at a time")
    record = run() if args.record else table(reverse=args.reverse)
    if args.path.exists():
        require(digest(_read(args.path)) == digest(record), "Different record")
        print("Verified", digest(record))
    else:
        with args.path.open("x", encoding="utf8", newline="\n") as fp:
            fp.write(json.dumps(record, indent=2) + "\n")
        print("Created", digest(record))


if __name__ == "__main__":
    main()
